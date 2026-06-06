"""BrowserAdapter smoke tests — no live browser launch."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from shop.adapters.base import _BLOCK_URL_PATTERNS, BrowserAdapter, RetailerAdapter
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


def test_should_block_images_and_trackers() -> None:
    adapter = _StubBrowserAdapter("SD", _retailer())
    image_route = MagicMock()
    image_route.request.resource_type = "image"
    image_route.request.url = "https://cdn.example.com/photo.jpg"
    assert adapter._should_block(image_route) is True

    tracker_route = MagicMock()
    tracker_route.request.resource_type = "script"
    tracker_route.request.url = "https://www.googletagmanager.com/gtag/js"
    assert adapter._should_block(tracker_route) is True

    doc_route = MagicMock()
    doc_route.request.resource_type = "document"
    doc_route.request.url = "https://www.example.com/product/1"
    assert adapter._should_block(doc_route) is False
    adapter.close()


def test_block_patterns_cover_common_trackers() -> None:
    joined = "|".join(p.pattern for p in _BLOCK_URL_PATTERNS)
    assert "googletagmanager" in joined
    assert "doubleclick" in joined


def test_fetch_html_uses_playwright_context(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _StubBrowserAdapter("PC", _retailer())
    page = MagicMock()
    page.content.return_value = "<html>ok</html>"
    context = MagicMock()
    context.new_page.return_value = page

    monkeypatch.setattr(adapter, "_ensure_context", lambda: context)

    html = adapter.fetch_html("https://example.com/p")
    assert html == "<html>ok</html>"
    page.goto.assert_called_once_with(
        "https://example.com/p",
        wait_until="domcontentloaded",
        timeout=30_000,
    )
    page.close.assert_called_once()
    adapter.close()


def test_close_tears_down_playwright(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _StubBrowserAdapter("PC", _retailer())
    context = MagicMock()
    playwright = MagicMock()
    adapter._context = context
    adapter._playwright = playwright

    adapter.close()

    context.close.assert_called_once()
    playwright.stop.assert_called_once()
    assert adapter._context is None
    assert adapter._playwright is None


def test_handle_route_aborts_blocked_requests() -> None:
    adapter = _StubBrowserAdapter("PC", _retailer())
    blocked = MagicMock()
    blocked.request.resource_type = "font"
    blocked.request.url = "https://fonts.example.com/font.woff2"
    adapter._handle_route(blocked)
    blocked.abort.assert_called_once()
    blocked.continue_.assert_not_called()

    allowed = MagicMock()
    allowed.request.resource_type = "document"
    allowed.request.url = "https://www.example.com/"
    adapter._handle_route(allowed)
    allowed.continue_.assert_called_once()
    adapter.close()
