"""Shared nodriver browser — one Chrome per profile for all BrowserAdapter instances."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Any

from shop.browser_async import AsyncLoop
from shop.nodriver_compat import import_nodriver

logger = logging.getLogger(__name__)


@dataclass
class _Session:
    loop: AsyncLoop
    browser: Any | None = None
    users: int = 0


_SESSION: _Session | None = None
_LOCK = threading.Lock()


def _is_connection_failure(exc: BaseException) -> bool:
    root = exc
    while root.__cause__ is not None:
        root = root.__cause__
    message = str(root).lower()
    return "failed to connect to browser" in message


async def _launch_browser(
    *,
    headless: bool,
    browser_args: list[str],
    user_data_dir: str,
    lang: str,
) -> Any:
    uc = import_nodriver()
    browser = await uc.start(
        headless=headless,
        user_data_dir=user_data_dir,
        lang=lang,
        browser_args=browser_args,
    )
    return browser


async def _teardown_browser(browser: Any) -> None:
    stop = getattr(browser, "stop", None)
    if callable(stop):
        stop()
        return
    aclose = getattr(browser, "aclose", None)
    if callable(aclose):
        await aclose()


def attach(
    *,
    headless: bool,
    browser_args: list[str],
    user_data_dir: str,
    lang: str,
    on_ready: Any | None = None,
) -> tuple[AsyncLoop, Any]:
    """Register an adapter user and return the shared loop + browser."""
    global _SESSION
    with _LOCK:
        if _SESSION is None:
            loop = AsyncLoop()
            _SESSION = _Session(loop=loop)
        _SESSION.users += 1
        if _SESSION.browser is None:
            logger.info("starting shared browser (users=%d)", _SESSION.users)
            try:
                browser = _SESSION.loop.run(
                    _launch_browser(
                        headless=headless,
                        browser_args=browser_args,
                        user_data_dir=user_data_dir,
                        lang=lang,
                    )
                )
            except Exception:
                _SESSION.users -= 1
                if _SESSION.users == 0:
                    _SESSION.loop.close()
                    _SESSION = None
                raise
            if on_ready is not None:
                _SESSION.loop.run(on_ready(browser))
            _SESSION.browser = browser
        return _SESSION.loop, _SESSION.browser


def get_or_launch(
    *,
    headless: bool,
    browser_args: list[str],
    user_data_dir: str,
    lang: str,
    on_ready: Any | None = None,
) -> tuple[AsyncLoop, Any]:
    """Return the live browser, relaunching after invalidation if needed."""
    global _SESSION
    with _LOCK:
        if _SESSION is None:
            raise RuntimeError("browser session not attached")
        if _SESSION.browser is None:
            logger.info("relaunching shared browser after invalidation")
            browser = _SESSION.loop.run(
                _launch_browser(
                    headless=headless,
                    browser_args=browser_args,
                    user_data_dir=user_data_dir,
                    lang=lang,
                )
            )
            if on_ready is not None:
                _SESSION.loop.run(on_ready(browser))
            _SESSION.browser = browser
        return _SESSION.loop, _SESSION.browser


def detach() -> None:
    """Unregister an adapter user; close Chrome when the last user detaches."""
    global _SESSION
    with _LOCK:
        if _SESSION is None:
            return
        _SESSION.users -= 1
        if _SESSION.users > 0:
            return
        session = _SESSION
        _SESSION = None
    logger.debug("closing shared browser")
    if session.browser is not None:
        try:
            session.loop.run(_teardown_browser(session.browser), timeout=30)
        except Exception:
            logger.exception("error closing shared browser")
    session.loop.close()


def invalidate() -> None:
    """Kill the browser process after a connect failure; keep session for relaunch."""
    global _SESSION
    with _LOCK:
        if _SESSION is None or _SESSION.browser is None:
            return
        browser = _SESSION.browser
        loop = _SESSION.loop
        _SESSION.browser = None
    logger.info("invalidating shared browser after connection failure")
    try:
        loop.run(_teardown_browser(browser), timeout=15)
    except Exception:
        logger.debug("shared browser teardown failed", exc_info=True)


def invalidate_on_error(exc: BaseException) -> None:
    if _is_connection_failure(exc):
        invalidate()
