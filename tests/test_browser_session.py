"""Shared browser session refcount and relaunch."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

import shop.browser_session as session


@pytest.fixture(autouse=True)
def _reset_session() -> None:
    if session._SESSION is not None:
        session.detach()
    yield
    while session._SESSION is not None and session._SESSION.users > 0:
        session.detach()


def test_attach_shares_one_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    loop = MagicMock()
    loop.run.return_value = MagicMock(name="browser")
    monkeypatch.setattr(session, "AsyncLoop", lambda: loop)

    loop1, browser1 = session.attach(
        headless=True,
        browser_args=[],
        user_data_dir="/tmp/profile",
        lang="en-AU",
    )
    loop2, browser2 = session.attach(
        headless=True,
        browser_args=[],
        user_data_dir="/tmp/profile",
        lang="en-AU",
    )

    assert loop1 is loop2
    assert browser1 is browser2
    assert session._SESSION is not None
    assert session._SESSION.users == 2
    assert loop.run.call_count == 1

    session.detach()
    session.detach()
    assert session._SESSION is None


def test_invalidate_relaunches_on_get_or_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    browsers = [MagicMock(name="browser-1"), MagicMock(name="browser-2")]
    calls = 0

    def run_side_effect(_coro: object, timeout: float = 120) -> object:
        nonlocal calls
        calls += 1
        if calls == 1:
            return browsers[0]
        if calls == 2:
            return None
        return browsers[1]

    loop = MagicMock()
    loop.run.side_effect = run_side_effect
    monkeypatch.setattr(session, "AsyncLoop", lambda: loop)

    session.attach(
        headless=True,
        browser_args=[],
        user_data_dir="/tmp/profile",
        lang="en-AU",
    )
    session.invalidate()

    _, browser = session.get_or_launch(
        headless=True,
        browser_args=[],
        user_data_dir="/tmp/profile",
        lang="en-AU",
    )

    assert browser is browsers[1]
    assert calls == 3
