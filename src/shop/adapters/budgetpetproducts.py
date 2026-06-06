"""Budget Pet Products — Neto/Maropost storefront via JSON-LD product pages."""

from __future__ import annotations

import json
import re
from typing import Any, cast
from urllib.parse import quote_plus

from shop.adapters.base import BrowserAdapter
from shop.adapters.registry import register
from shop.config import Retailer
from shop.models import Fetch
from shop.offers import default_offers
from shop.types import RetailerId

_LD_JSON = re.compile(
    r'<script type="application/ld\+json">(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)
_SEARCH_PRODUCT_RE = re.compile(
    r'href="(?:https?://(?:www\.)?budgetpetproducts\.com\.au)?(/product/[^"?#]+/\d+)"',
    re.IGNORECASE,
)


def _product_json_ld(html: str) -> dict[str, Any]:
    for match in _LD_JSON.finditer(html):
        data = cast(dict[str, Any], json.loads(match.group(1)))
        if data.get("@type") == "Product":
            return data
    msg = "No Product JSON-LD found in page"
    raise ValueError(msg)


def _normalize_offers(raw: object) -> list[dict[str, Any]]:
    if isinstance(raw, dict):
        return [raw]
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    return []


def _buy_once_price(offers: list[dict[str, Any]]) -> float:
    once = [o for o in offers if not o.get("description")]
    if once:
        return round(float(once[0]["price"]), 2)
    if offers:
        return round(float(offers[0]["price"]), 2)
    msg = "No price in Product JSON-LD"
    raise ValueError(msg)


def _in_stock(offers: list[dict[str, Any]]) -> bool:
    for offer in offers:
        availability = offer.get("availability")
        if isinstance(availability, str):
            return "InStock" in availability
    return True


def product_urls_from_search(html: str, base_url: str) -> list[str]:
    seen: set[str] = set()
    urls: list[str] = []
    for match in _SEARCH_PRODUCT_RE.finditer(html):
        url = f"{base_url}{match.group(1)}"
        if url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


@register("budgetpetproducts")
class BudgetPetProductsAdapter(BrowserAdapter):
    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        super().__init__(retailer_id, config)
        self.base_url = f"https://www.{config.domain}"

    def _parse_product(self, product: dict[str, Any], url: str) -> Fetch:
        offers = _normalize_offers(product.get("offers"))
        price = _buy_once_price(offers)
        sku = product.get("sku") or product.get("productID")
        title = str(product["name"])
        in_stock = _in_stock(offers)

        return Fetch(
            retailer=self.retailer_id,
            url=url,
            sku=str(sku) if sku is not None else None,
            title=title,
            price=price,
            in_stock=in_stock,
            pack_text=title,
            offers=default_offers(price),
            source="budgetpetproducts-json-ld",
        )

    def fetch(self, url_or_sku: str) -> Fetch:
        if url_or_sku.startswith("http"):
            url = url_or_sku
        else:
            url = f"{self.base_url}/product/{url_or_sku}"

        html = self.fetch_html(url)
        product = _product_json_ld(html)
        return self._parse_product(product, url)

    def search(self, query: str) -> list[Fetch]:
        search_url = f"{self.base_url}/search?keyword={quote_plus(query)}"
        html = self.fetch_html(search_url)
        results: list[Fetch] = []
        for url in product_urls_from_search(html, self.base_url):
            try:
                results.append(self.fetch(url))
            except Exception:
                continue
            if len(results) >= 10:
                break
        return results
