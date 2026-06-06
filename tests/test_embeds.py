import pytest

from shop.adapters.budgetpetproducts import _product_json_ld
from shop.errors import PageParseError
from shop.parsers.embeds import (
    extract_json_ld,
    format_json_ld_failure,
    is_active_cloudflare_challenge,
    is_blank_page,
    is_cloudflare_challenge,
    is_page_ready,
)


def test_extract_json_ld_finds_product_in_graph() -> None:
    html = """
    <script type="application/ld+json">
    {"@context":"https://schema.org","@graph":[
      {"@type":"WebSite","name":"Example"},
      {"@type":"Product","name":"Cat Litter","sku":"1"}
    ]}
    </script>
    """
    product = extract_json_ld(html, "Product")
    assert product is not None
    assert product["name"] == "Cat Litter"


def test_is_cloudflare_challenge_detects_challenge_page() -> None:
    html = "<html><title>Just a moment...</title><body>challenge-platform</body></html>"
    assert is_active_cloudflare_challenge(html) is True
    assert is_cloudflare_challenge(html) is True
    assert is_cloudflare_challenge("<html><title>Cat food</title></html>") is False


def test_is_active_cloudflare_ignores_loaded_page_with_cdn_strings() -> None:
    html = (
        "<html><head><script type=\"application/ld+json\">"
        '{"@type":"Product","name":"Cat food"}</script></head>'
        "<body>challenge-platform script from cdn</body></html>"
    )
    assert is_active_cloudflare_challenge(html) is False
    assert is_page_ready(html) is True


def test_is_blank_page_detects_empty_shell() -> None:
    assert is_blank_page("<html><head></head><body></body></html>") is True
    assert is_blank_page("<html><title>Cat food</title><body>x</body></html>") is False


def test_is_page_ready_requires_content_and_no_challenge() -> None:
    ready = (
        '<html><head><script type="application/ld+json">'
        '{"@type":"Product","name":"Cat food"}</script></head><body>x</body></html>'
    )
    assert is_page_ready(ready) is True
    assert is_page_ready("<html><head></head><body></body></html>") is False
    assert is_page_ready("<html><title>Just a moment...</title></html>") is False


def test_format_json_ld_failure_cloudflare_page() -> None:
    html = (
        "<!DOCTYPE html><html><head><title>Just a moment...</title></head>"
        "<body>Checking your browser before accessing budgetpetproducts.com.au</body></html>"
    )
    detail = format_json_ld_failure(
        html,
        url="https://www.budgetpetproducts.com.au/product/example/1",
    )
    assert "No Product JSON-LD at" in detail
    assert "Just a moment" in detail
    assert "cloudflare:" in detail
    assert "ld_json_blocks=0" in detail
    assert "bot challenge" in detail


def test_product_json_ld_raises_page_parse_error_with_html() -> None:
    html = "<html><head><title>Oops</title></head><body>empty</body></html>"
    url = "https://www.budgetpetproducts.com.au/product/example/99"
    with pytest.raises(PageParseError) as exc_info:
        _product_json_ld(html, url=url)
    err = exc_info.value
    assert url in str(err)
    assert "html_bytes=" in str(err)
    assert err.html == html
