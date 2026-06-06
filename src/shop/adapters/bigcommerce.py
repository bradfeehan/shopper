"""Generic BigCommerce Stencil adapter — product pages embed BCData JSON."""

from __future__ import annotations

import html
import json
import re
from typing import Any
from urllib.parse import quote_plus

from shop.adapters.base import HttpAdapter
from shop.adapters.registry import register
from shop.config import Retailer
from shop.models import Fetch
from shop.offers import default_offers
from shop.types import RetailerId

_BCDATA_RE = re.compile(r"var BCData = (\{.*?\});\s*\n", re.DOTALL)
_STORE_HASH_RE = re.compile(
    r'(?:storeHash|store_hash|data-store-hash)\s*[=:]\s*["\']([a-z0-9]+)["\']',
    re.IGNORECASE,
)
_TITLE_RE = re.compile(r'class="productView-title"[^>]*>([^<]+)')
_VARIANT_OPTION_RE = re.compile(
    r"&quot;state&quot;:&quot;variant_option&quot;.*?&quot;values&quot;:\[(.*?)\]",
    re.DOTALL,
)
_VARIANT_LABEL_RE = re.compile(
    r"&quot;label&quot;:&quot;([^&]+)&quot;,&quot;selected&quot;:(true|false)",
)
_CHECKED_INPUT_RE = re.compile(
    r'<input[^>]+checked[^>]+data-product-attribute-value="(\d+)"',
)
_SEARCH_LINK_RE = re.compile(r'card-title[^>]*>\s*<a[^>]+href="([^"]+)"')


def _to_aud(value: int | float) -> float:
    return round(float(value), 2)


def _selected_variant_label(page_html: str) -> str | None:
    for block in _VARIANT_OPTION_RE.findall(page_html):
        for label, selected in _VARIANT_LABEL_RE.findall(block):
            if selected == "true":
                return str(html.unescape(label))
    for val_id in _CHECKED_INPUT_RE.findall(page_html):
        label_m = re.search(
            rf'data-product-attribute-value="{val_id}".*?form-option-variant">([^<]+)',
            page_html,
            re.DOTALL,
        )
        if label_m:
            return label_m.group(1).strip()
    return None


@register("bigcommerce")
class BigCommerceAdapter(HttpAdapter):
    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        super().__init__(retailer_id, config)
        self.base_url = f"https://{config.domain}"

    def _product_page_url(self, path: str) -> str:
        slug = path.strip("/")
        return f"{self.base_url}/{slug}/"

    def _store_hash(self) -> str | None:
        """Discover BigCommerce store hash from homepage scripts (for Storefront API)."""
        resp = self._get(self.base_url)
        match = _STORE_HASH_RE.search(resp.text)
        return match.group(1) if match else None

    def _parse_page(self, page_html: str, url: str) -> Fetch:
        bc_match = _BCDATA_RE.search(page_html)
        if not bc_match:
            msg = f"No BCData on BigCommerce product page: {url}"
            raise ValueError(msg)

        attrs: dict[str, Any] = json.loads(bc_match.group(1))["product_attributes"]
        title_match = _TITLE_RE.search(page_html)
        title = html.unescape(title_match.group(1).strip()) if title_match else url
        variant_label = _selected_variant_label(page_html)
        pack_text = f"{title} {variant_label}" if variant_label else title

        price_data = attrs["price"]
        price = _to_aud(price_data["with_tax"]["value"])
        sale = price_data.get("sale_price_with_tax")
        nonsale = price_data.get("non_sale_price_with_tax")
        on_special = bool(
            sale and nonsale and float(sale["value"]) < float(nonsale["value"])
        )
        was_price = _to_aud(nonsale["value"]) if on_special and nonsale else None

        sku = attrs.get("sku") or attrs.get("mpn")
        in_stock = bool(attrs.get("instock", True))

        return Fetch(
            retailer=self.retailer_id,
            url=url,
            sku=str(sku) if sku else None,
            title=title,
            price=price,
            in_stock=in_stock,
            on_special=on_special,
            was_price=was_price,
            pack_text=pack_text,
            offers=default_offers(price),
            source="bigcommerce-bcdata",
        )

    def fetch(self, url_or_sku: str) -> Fetch:
        if url_or_sku.startswith("http"):
            url = url_or_sku.split("?")[0]
            if not url.endswith("/"):
                url = f"{url}/"
        else:
            url = self._product_page_url(url_or_sku)

        resp = self._get(url)
        return self._parse_page(resp.text, url)

    def search(self, query: str) -> list[Fetch]:
        search_url = (
            f"{self.base_url}/search.php"
            f"?search_query={quote_plus(query)}&section=product"
        )
        resp = self._get(search_url)
        results: list[Fetch] = []
        seen: set[str] = set()
        for href in _SEARCH_LINK_RE.findall(resp.text):
            product_url = html.unescape(href.split("?")[0])
            if not product_url.startswith("http"):
                product_url = f"{self.base_url}{product_url}"
            if product_url in seen:
                continue
            seen.add(product_url)
            try:
                results.append(self.fetch(product_url))
            except Exception:
                continue
            if len(results) >= 10:
                break
        return results
