"""BrowserAdapter smoke tests — no live browser launch."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from shop.adapters.base import (
    _BLOCK_URL_PATTERNS,
    _CF_POLL_INTERVAL_S,
    BrowserAdapter,
    RetailerAdapter,
    browser_launch_args,
)
from shop.config import Retailer, ShippingPolicy


def _retailer() -> Retailer:
    return Retailer(
        name="Test",
        domain="example.com",
        adapter="test",
        postcode="2000",
        shipping=ShippingPolicy(type="flat", amount=9.95),
    )


class _StubBrowserAdapter(BrowserAdapter):
    pass


def test_browser_adapter_import_and_init() -> None:
    adapter = _StubBrowserAdapter("PC", _retailer())
    assert adapter.retailer_id == "PC"
    assert adapter.config.domain == "example.com"
    assert adapter.browser_profile_dir.endswith("data/browser-profile")
    adapter.close()


def test_browser_adapter_satisfies_protocol() -> None:
    adapter = _StubBrowserAdapter("MW", _retailer())
    assert isinstance(adapter, RetailerAdapter)
    adapter.close()


def test_fetch_and_search_raise_not_implemented() -> None:
    adapter = _StubBrowserAdapter("BP", _retailer())
    with pytest.raises(NotImplementedError, match="BP"):
        adapter.fetch("https://example.com/product")
    with pytest.raises(NotImplementedError, match="BP"):
        adapter.search("cat food")
    adapter.close()


def test_should_block_tracker_urls() -> None:
    adapter = _StubBrowserAdapter("SD", _retailer())
    assert adapter._should_block_url("https://www.googletagmanager.com/gtag/js") is True
    assert adapter._should_block_url("https://www.example.com/product/1") is False
    adapter.close()


def test_browser_launch_args_default_is_minimized_headed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SHOP_BROWSER_HEADED", raising=False)
    monkeypatch.delenv("SHOP_BROWSER_HEADLESS", raising=False)
    headless, args = browser_launch_args()
    assert headless is False
    assert "--start-minimized" in args
    assert "--window-position" not in " ".join(args)


def test_browser_launch_args_headed_shows_on_screen(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHOP_BROWSER_HEADED", "1")
    headless, args = browser_launch_args()
    assert headless is False
    assert "--start-minimized" not in args


def test_browser_launch_args_can_force_headless(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHOP_BROWSER_HEADLESS", "1")
    headless, args = browser_launch_args()
    assert headless is True
    assert "--start-minimized" not in args


def test_block_patterns_cover_common_trackers() -> None:
    joined = "|".join(p.pattern for p in _BLOCK_URL_PATTERNS)
    assert "googletagmanager" in joined
    assert "doubleclick" in joined


async def _fake_fetch_html(_self: BrowserAdapter, _url: str) -> str:
    return "<html>ok</html>"


def test_fetch_html_uses_nodriver_runner(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _StubBrowserAdapter("PC", _retailer())
    bound_fetch = _fake_fetch_html.__get__(adapter, BrowserAdapter)
    monkeypatch.setattr(adapter, "_fetch_html_async", bound_fetch)

    html = adapter.fetch_html("https://example.com/p")
    assert html == "<html>ok</html>"
    adapter.close()


async def test_resolve_page_html_returns_ready_page() -> None:
    adapter = _StubBrowserAdapter("BP", _retailer())
    tab = AsyncMock()
    tab.wait = AsyncMock()
    tab.wait_for = AsyncMock()
    tab.get_content.return_value = (
        '<html><head><script type="application/ld+json">'
        '{"@type":"Product","name":"Cat food"}</script></head><body>loaded</body></html>'
    )

    html = await adapter._resolve_page_html(tab, "https://example.com/p")

    assert "Product" in html
    tab.verify_cf.assert_not_called()
    adapter.close()


async def test_resolve_page_html_polls_past_blank_skeleton() -> None:
    adapter = _StubBrowserAdapter("BP", _retailer())
    tab = AsyncMock()
    tab.wait = AsyncMock()
    tab.wait_for = AsyncMock()
    tab.get_content.side_effect = [
        "<html><head></head><body></body></html>",
        "<html><head></head><body></body></html>",
        '<html><head><script type="application/ld+json">'
        '{"@type":"Product","name":"Product"}</script></head><body>loaded</body></html>',
    ]
    tab.sleep = AsyncMock()

    html = await adapter._resolve_page_html(tab, "https://example.com/p")

    assert "Product" in html
    tab.verify_cf.assert_not_called()
    assert tab.sleep.await_count == 2
    adapter.close()


async def test_resolve_page_html_polls_until_cloudflare_cleared() -> None:
    adapter = _StubBrowserAdapter("BP", _retailer())
    tab = AsyncMock()
    tab.wait = AsyncMock()
    tab.wait_for = AsyncMock()
    tab.get_content.side_effect = [
        "<html><title>Just a moment...</title></html>",
        "<html><title>Just a moment...</title></html>",
        '<html><head><script type="application/ld+json">'
        '{"@type":"Product","name":"Royal Canin"}</script></head>'
        "<body>wet cat food product page</body></html>",
    ]
    tab.sleep = AsyncMock()

    html = await adapter._resolve_page_html(tab, "https://example.com/p")

    assert "Royal Canin" in html
    tab.verify_cf.assert_awaited_once()
    assert tab.sleep.await_count == 2
    tab.sleep.assert_awaited_with(_CF_POLL_INTERVAL_S)
    adapter.close()


def test_close_tears_down_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _StubBrowserAdapter("PC", _retailer())
    browser = MagicMock()
    adapter._browser = browser
    closed: list[bool] = []

    monkeypatch.setattr(adapter._async, "run", lambda coro, timeout=120: None)
    monkeypatch.setattr(adapter._async, "close", lambda: closed.append(True))

    adapter.close()

    assert adapter._browser is None
    assert closed == [True]
