"""Petbarn — Next.js storefront via ProductGroup JSON-LD on product pages."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlparse

from shop.adapters.base import HttpAdapter
from shop.adapters.registry import register
from shop.adapters.variant_catalog import catalog_entry_from_variant
from shop.config import Retailer
from shop.models import CatalogEntry, Fetch
from shop.offers import default_offers
from shop.types import RetailerId

_LD_JSON = re.compile(
    r'<script type="application/ld\+json">(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)


def _sku_from_url(url: str) -> str | None:
    path = urlparse(url).path.rstrip("/")
    if not path.startswith("/p/"):
        return None
    tail = path.rsplit("/", 1)[-1]
    return tail if tail.isdigit() else None


def _product_json_ld(html: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    group: dict[str, Any] | None = None
    product: dict[str, Any] | None = None
    for match in _LD_JSON.finditer(html):
        data = json.loads(match.group(1))
        if data.get("@type") == "ProductGroup":
            group = data
        elif data.get("@type") == "Product":
            product = data
    return group, product


def _buy_once_price(offer: dict[str, Any]) -> float:
    price = offer.get("price")
    if price is not None:
        return round(float(price), 2)
    for spec in offer.get("priceSpecification") or []:
        if not isinstance(spec, dict) or spec.get("validForMemberTier"):
            continue
        spec_price = spec.get("price")
        if spec_price is not None:
            return round(float(spec_price), 2)
    msg = "No buy-once price in Product JSON-LD"
    raise ValueError(msg)


def _in_stock(offer: dict[str, Any]) -> bool:
    availability = offer.get("availability")
    if isinstance(availability, str):
        return "InStock" in availability
    return True


def _select_variant(
    group: dict[str, Any],
    *,
    sku_hint: str | None,
) -> dict[str, Any]:
    variants = group.get("hasVariant") or []
    if not variants:
        msg = "ProductGroup has no variants"
        raise ValueError(msg)
    if sku_hint:
        for variant in variants:
            if str(variant.get("sku")) == sku_hint:
                return variant
    return variants[0]


def _variant_from_page(
    html: str,
    *,
    sku_hint: str | None,
) -> tuple[dict[str, Any], str]:
    group, product = _product_json_ld(html)
    if product is not None and group is None:
        title = str(product.get("name") or "")
        return product, title
    if group is None:
        msg = "No Product or ProductGroup JSON-LD found in page"
        raise ValueError(msg)
    title = str(group.get("name") or "")
    return _select_variant(group, sku_hint=sku_hint), title


@register("petbarn")
class PetbarnAdapter(HttpAdapter):
    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        super().__init__(retailer_id, config)
        self.base_url = f"https://www.{config.domain}"

    def _product_url(self, path: str) -> str:
        slug = path.strip("/")
        if slug.startswith("p/"):
            return f"{self.base_url}/{slug}"
        return f"{self.base_url}/p/{slug}"

    def _parse_page(self, html: str, url: str) -> Fetch:
        sku_hint = _sku_from_url(url)
        variant, title = _variant_from_page(html, sku_hint=sku_hint)
        offer = variant.get("offers")
        if not isinstance(offer, dict):
            msg = f"No offer data for Petbarn product: {url}"
            raise ValueError(msg)

        price = _buy_once_price(offer)
        sku = variant.get("sku")
        variant_name = str(variant.get("name") or title)
        pack_text = variant_name if variant_name != title else title

        return Fetch(
            retailer=self.retailer_id,
            url=url,
            sku=str(sku) if sku is not None else None,
            title=title,
            price=price,
            in_stock=_in_stock(offer),
            pack_text=pack_text,
            offers=default_offers(price),
            source="petbarn-json-ld",
        )

    def fetch(self, url_or_sku: str) -> Fetch:
        if url_or_sku.startswith("http"):
            url = url_or_sku.split("?")[0].rstrip("/")
            if "/p/" not in url:
                path = urlparse(url).path.strip("/")
                url = self._product_url(path)
        else:
            url = self._product_url(url_or_sku)

        resp = self._get(url)
        final_url = str(resp.url).split("?")[0].rstrip("/")
        return self._parse_page(resp.text, final_url)

    def iter_variants(self, url: str) -> Iterator[CatalogEntry]:
        if url.startswith("http"):
            fetch_url = url.split("?")[0].rstrip("/")
            if "/p/" not in fetch_url:
                path = urlparse(fetch_url).path.strip("/")
                fetch_url = self._product_url(path)
        else:
            fetch_url = self._product_url(url)

        resp = self._get(fetch_url)
        group, product = _product_json_ld(resp.text)
        if group is not None:
            group_name = str(group.get("name") or "")
            for variant in group.get("hasVariant") or []:
                if entry := catalog_entry_from_variant(variant, group_name=group_name):
                    yield entry
            return
        if product is not None:
            if entry := catalog_entry_from_variant(product):
                yield entry

    def search(self, query: str) -> list[Fetch]:
        return []
