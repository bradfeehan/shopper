"""Adapter protocol and HTTP/Browser base classes."""

from __future__ import annotations

import contextlib
import logging
import os
import re
from typing import Any, Literal, Protocol, runtime_checkable

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from shop.browser_session import attach, detach, get_or_launch, invalidate_on_error
from shop.config import Retailer, project_root
from shop.http import create_http_client
from shop.http_errors import request_error_summary
from shop.models import Fetch
from shop.parsers.embeds import (
    is_active_cloudflare_challenge,
    is_blank_page,
    is_page_ready,
    page_title,
)
from shop.types import RetailerId

logger = logging.getLogger(__name__)

_HEADED_ENV = "SHOP_BROWSER_HEADED"
_HEADLESS_ENV = "SHOP_BROWSER_HEADLESS"

_PageWaitUntil = Literal["commit", "domcontentloaded", "load", "networkidle"]


def _env_truthy(name: str) -> bool:
    return os.environ.get(name, "").lower() in ("1", "true", "yes")


def browser_visible() -> bool:
    """True when ``SHOP_BROWSER_HEADED=1`` — show Chrome on screen (debug)."""
    return _env_truthy(_HEADED_ENV)


def browser_launch_args() -> tuple[bool, list[str]]:
    """Return ``(headless, browser_args)`` for nodriver.

    Default is **minimized headed** (real Chrome, not headless). Cloudflare blocks
    ``--headless=new`` while headed works. Set ``SHOP_BROWSER_HEADLESS=1`` to force
    headless anyway, or ``SHOP_BROWSER_HEADED=1`` / ``--headed`` for a visible window.
    """
    args = ["--disable-blink-features=AutomationControlled"]
    if _env_truthy(_HEADLESS_ENV):
        return True, args
    if not browser_visible():
        args.append("--start-minimized")
    return False, args

_BROWSER_PROFILE_DIR = project_root() / "data" / "browser-profile"

_PAGE_LOAD_TIMEOUT_S = 30.0
_CF_POLL_INTERVAL_S = 0.5
_WAIT_LOG_INTERVAL_S = 5.0

_BLOCK_URL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"googletagmanager\.com"),
    re.compile(r"google-analytics\.com"),
    re.compile(r"googleadservices\.com"),
    re.compile(r"doubleclick\.net"),
    re.compile(r"facebook\.net"),
    re.compile(r"connect\.facebook\.net"),
    re.compile(r"hotjar\.com"),
    re.compile(r"clarity\.ms"),
    re.compile(r"segment\.io"),
    re.compile(r"segment\.com"),
    re.compile(r"optimizely\.com"),
    re.compile(r"newrelic\.com"),
    re.compile(r"nr-data\.net"),
    re.compile(r"sentry\.io"),
    re.compile(r"bugsnag\.com"),
    re.compile(r"taboola\.com"),
    re.compile(r"outbrain\.com"),
    re.compile(r"criteo\.com"),
    re.compile(r"adservice\.google"),
)


@runtime_checkable
class RetailerAdapter(Protocol):
    retailer_id: RetailerId

    def fetch(self, url_or_sku: str) -> Fetch: ...

    def search(self, query: str) -> list[Fetch]: ...


class HttpAdapter:
    """Base for HTTP-only adapters."""

    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        self.retailer_id = retailer_id
        self.config = config
        self._client = create_http_client()

    def _get(self, url: str) -> httpx.Response:
        try:
            return self._get_with_retry(url)
        except Exception as exc:
            logger.exception(
                "HTTP GET failed for %s (%s): %s",
                url,
                self.retailer_id,
                request_error_summary(exc),
            )
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    def _get_with_retry(self, url: str) -> httpx.Response:
        logger.debug("HTTP GET %s (%s)", url, self.retailer_id)
        resp = self._client.get(url)
        logger.debug("HTTP %s %s -> %d", resp.request.method, url, resp.status_code)
        resp.raise_for_status()
        return resp

    def close(self) -> None:
        logger.debug("closing HTTP client for %s", self.retailer_id)
        self._client.close()


class BrowserAdapter:
    """nodriver base for Cloudflare-protected retailers.

    Subclasses implement ``fetch`` / ``search`` by calling ``fetch_html`` and parsing
    the returned markup. Uses a persistent Chromium profile under ``data/browser-profile/``
    so Cloudflare clearance cookies survive across runs.
    """

    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        self.retailer_id = retailer_id
        self.config = config
        self._session_attached = False
        self._block_url_patterns: tuple[re.Pattern[str], ...] = _BLOCK_URL_PATTERNS

    @property
    def browser_profile_dir(self) -> str:
        return str(_BROWSER_PROFILE_DIR)

    def _should_block_url(self, url: str) -> bool:
        return any(pattern.search(url) for pattern in self._block_url_patterns)

    def _launch_options(self) -> tuple[bool, list[str]]:
        _BROWSER_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        headless, browser_args = browser_launch_args()
        return headless, browser_args

    async def _prepare_browser(self, browser: Any) -> None:
        await self._hide_browser_window(browser)
        await self._on_browser_ready(browser)

    def _session(self) -> tuple[Any, Any]:
        """Return ``(loop, browser)`` using one shared Chrome for all adapters."""
        headless, browser_args = self._launch_options()
        kwargs = {
            "headless": headless,
            "browser_args": browser_args,
            "user_data_dir": self.browser_profile_dir,
            "lang": "en-AU",
            "on_ready": self._prepare_browser,
        }
        if not self._session_attached:
            logger.info(
                "attaching shared browser for %s (headless=%s, visible=%s)",
                self.retailer_id,
                headless,
                browser_visible() if not headless else False,
            )
            loop, browser = attach(**kwargs)
            self._session_attached = True
            return loop, browser
        return get_or_launch(**kwargs)

    async def _hide_browser_window(self, browser: Any) -> None:
        """Keep headed Chrome out of the way on multi-monitor setups."""
        if browser_visible() or _env_truthy(_HEADLESS_ENV):
            return
        try:
            tab = browser.main_tab
            await tab.minimize()
        except Exception:
            logger.debug("could not minimize browser window", exc_info=True)

    async def _on_browser_ready(self, browser: Any) -> None:
        """Hook for subclasses to add per-retailer setup after browser launch."""

    async def _sync_tab(self, tab: Any) -> None:
        """Let nodriver catch up with in-flight navigation and DOM updates."""
        wait = getattr(tab, "wait", None)
        if wait is None:
            return
        result = wait()
        if hasattr(result, "__await__"):
            await result

    async def _wait_for_product_markup(self, tab: Any, *, timeout: float) -> None:
        wait_for = getattr(tab, "wait_for", None)
        if wait_for is None:
            return
        with contextlib.suppress(TimeoutError):
            await wait_for('script[type="application/ld+json"]', timeout=timeout)

    async def _resolve_page_html(self, tab: Any, url: str) -> str:
        """Poll until the page has real content, handling Cloudflare if needed."""
        verify_cf_attempted = False
        elapsed = 0.0
        last_log = -_WAIT_LOG_INTERVAL_S
        html = ""

        while elapsed < _PAGE_LOAD_TIMEOUT_S:
            await self._sync_tab(tab)
            await self._wait_for_product_markup(
                tab,
                timeout=min(_CF_POLL_INTERVAL_S * 4, _PAGE_LOAD_TIMEOUT_S - elapsed),
            )
            html = await tab.get_content()
            if is_page_ready(html):
                if elapsed > 0:
                    logger.info(
                        "page ready at %s after %.1fs (%d bytes)",
                        url,
                        elapsed,
                        len(html),
                    )
                return html

            if elapsed - last_log >= _WAIT_LOG_INTERVAL_S:
                logger.info(
                    "waiting for page at %s (%.0fs, %d bytes, title=%r)",
                    url,
                    elapsed,
                    len(html),
                    page_title(html),
                )
                last_log = elapsed

            if is_active_cloudflare_challenge(html) and not verify_cf_attempted:
                logger.info("cloudflare challenge at %s — running verify_cf", url)
                verify_cf_attempted = True
                try:
                    await tab.verify_cf()
                except Exception:
                    logger.debug("verify_cf failed for %s", url, exc_info=True)
            elif is_blank_page(html):
                logger.debug("blank page at %s (%.1fs, %d bytes)", url, elapsed, len(html))

            await tab.sleep(_CF_POLL_INTERVAL_S)
            elapsed += _CF_POLL_INTERVAL_S

        logger.warning(
            "page not ready at %s after %.0fs (%d bytes, title=%r)",
            url,
            _PAGE_LOAD_TIMEOUT_S,
            len(html),
            page_title(html),
        )
        return html

    async def _fetch_html_async(self, url: str, *, browser: Any) -> str:
        logger.debug("browser fetch %s (%s)", url, self.retailer_id)
        # Reuse the main tab — new_tab=True opens extra blank windows.
        tab = await browser.get(url, new_tab=False)
        return await self._resolve_page_html(tab, url)

    def fetch_html(
        self,
        url: str,
        *,
        wait_until: _PageWaitUntil = "domcontentloaded",
    ) -> str:
        """Load ``url`` in headless Chrome via nodriver and return page HTML."""
        del wait_until  # nodriver waits for DOM events internally
        try:
            return self._fetch_html_with_retry(url)
        except Exception as exc:
            logger.exception(
                "browser fetch failed for %s (%s): %s",
                url,
                self.retailer_id,
                request_error_summary(exc),
            )
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    def _fetch_html_with_retry(self, url: str) -> str:
        loop, browser = self._session()
        try:
            return loop.run(self._fetch_html_async(url, browser=browser))
        except Exception as exc:
            invalidate_on_error(exc)
            raise

    def fetch(self, url_or_sku: str) -> Fetch:
        raise NotImplementedError(f"Browser adapter for {self.retailer_id} not yet implemented")

    def search(self, query: str) -> list[Fetch]:
        raise NotImplementedError(f"Browser adapter for {self.retailer_id} not yet implemented")

    def close(self) -> None:
        if self._session_attached:
            logger.debug("detaching shared browser for %s", self.retailer_id)
            detach()
            self._session_attached = False
