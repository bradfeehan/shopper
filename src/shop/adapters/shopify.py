"""Generic Shopify adapter — hits /products.json and /products/<handle>.json."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlparse

from shop.adapters.base import HttpAdapter
from shop.adapters.registry import register
from shop.config import Retailer
from shop.models import CatalogEntry, Fetch
from shop.offers import default_offers
from shop.types import RetailerId


def _handle_from_url(url: str) -> str:
    path = urlparse(url).path.rstrip("/")
    if "/products/" not in path:
        msg = f"Not a Shopify product URL: {url}"
        raise ValueError(msg)
    return path.split("/products/")[-1]


def _to_aud(value: str | int | float) -> float:
    """Shopify storefront JSON returns prices in dollars (not cents)."""
    return round(float(value), 2)


@register("shopify")
class ShopifyAdapter(HttpAdapter):
    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        super().__init__(retailer_id, config)
        self.base_url = f"https://{config.domain}"
        self._catalog: list[CatalogEntry] | None = None
        self._availability: dict[str, bool] | None = None

    def _product_json_url(self, handle: str) -> str:
        return f"{self.base_url}/products/{handle}.json"

    @property
    def catalog_base_url(self) -> str:
        return self.base_url

    def _load_catalog(self) -> list[CatalogEntry]:
        if self._catalog is not None:
            return self._catalog
        entries: list[CatalogEntry] = []
        page = 1
        while page <= 40:
            resp = self._get(f"{self.base_url}/products.json?limit=250&page={page}")
            products = resp.json().get("products", [])
            if not products:
                break
            for product in products:
                variant = product["variants"][0]
                handle = product["handle"]
                entries.append(
                    CatalogEntry(
                        handle=handle,
                        title=product["title"],
                        url=f"{self.catalog_base_url}/products/{handle}",
                        price=_to_aud(variant["price"]),
                        in_stock=bool(variant.get("available", False)),
                    )
                )
            if len(products) < 250:
                break
            page += 1
        self._catalog = entries
        self._availability = {e.handle: e.in_stock for e in entries}
        return entries

    def _availability_from_catalog(self, handle: str) -> bool | None:
        """Single-product .json omits `available`; reuse cached catalog."""
        if self._availability is None:
            self._load_catalog()
        if self._availability is None:
            return None
        return self._availability.get(handle)

    def _parse_product(self, data: dict[str, Any], url: str, handle: str) -> Fetch:
        product = data["product"]
        variant = product["variants"][0]
        price = _to_aud(variant["price"])
        compare = variant.get("compare_at_price")
        on_special = bool(compare and float(compare) > float(variant["price"]))
        was_price = _to_aud(compare) if on_special and compare else None
        grams = variant.get("grams") or product.get("grams")
        title = product["title"]
        pack_text = title
        available = variant.get("available")
        if available is None:
            available = self._availability_from_catalog(handle)
        in_stock = bool(available) if available is not None else True

        return Fetch(
            retailer=self.retailer_id,
            url=url,
            sku=variant.get("sku") or str(variant.get("id", "")),
            title=title,
            price=price,
            in_stock=in_stock,
            on_special=on_special,
            was_price=was_price,
            weight_grams=int(grams) if grams else None,
            pack_text=pack_text,
            offers=default_offers(price),
            source="shopify-products-json",
        )

    def fetch(self, url_or_sku: str) -> Fetch:
        if url_or_sku.startswith("http"):
            url = url_or_sku
            handle = _handle_from_url(url)
        else:
            handle = url_or_sku
            url = f"{self.base_url}/products/{handle}"

        resp = self._get(self._product_json_url(handle))
        return self._parse_product(resp.json(), url, handle)

    def iter_catalog(self) -> Iterator[CatalogEntry]:
        """Walk /products.json — cached per adapter instance (one shop run / discover)."""
        yield from self._load_catalog()

    def search(self, query: str) -> list[Fetch]:
        resp = self._get(f"{self.base_url}/search/suggest.json?q={query}&resources[type]=product")
        data = resp.json()
        products = data.get("resources", {}).get("results", {}).get("products", [])
        results: list[Fetch] = []
        for item in products[:10]:
            handle = item.get("handle") or re.sub(r"^.*/", "", item.get("url", ""))
            if not handle:
                continue
            try:
                results.append(self.fetch(handle))
            except Exception:
                continue
        return results
