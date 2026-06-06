"""Pet Shop Direct — Neto/Maropost storefront via embedded variations JS."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

from shop.adapters.base import HttpAdapter
from shop.adapters.registry import register
from shop.config import Retailer
from shop.discovery_urls import discovery_seed_url
from shop.models import CatalogEntry, Fetch
from shop.offers import default_offers
from shop.types import RetailerId

_ID = 0
_CODE = 1
_STOCK = 2
_STAT = 3
_ATTR = 4
_PRICE = 8

_VARIATIONS_START = re.compile(r"variations\s*=\s*\[")
_VARIES_BY = re.compile(r"varies_by\s*=\s*(\[[^\]]+\])")
_CHECKED_SKU = re.compile(
    r'<input[^>]+type="radio"[^>]+checked[^>]+data-original="([^"]+)"',
    re.IGNORECASE,
)
_HIDDEN_TITLE = re.compile(r'name="product_title"[^>]+value="([^"]*)"', re.IGNORECASE)
_HIDDEN_PRICE = re.compile(r'name="product_price"[^>]+value="([^"]*)"', re.IGNORECASE)


def _extract_variations(html: str) -> list[list[Any]] | None:
    match = _VARIATIONS_START.search(html)
    if not match:
        return None
    start = match.end() - 1
    depth = 0
    for index in range(start, min(start + 8000, len(html))):
        char = html[index]
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return json.loads(html[start : index + 1])
    return None


def _variation_price(row: list[Any]) -> float:
    raw = row[_PRICE] if len(row) > _PRICE else None
    if isinstance(raw, list) and raw:
        return round(float(raw[0]), 2)
    msg = "No price in Neto variation row"
    raise ValueError(msg)


def _in_stock(status: str) -> bool:
    return status != "out_of_stock"


def _match_by_query(
    variations: list[list[Any]],
    varies_by: list[str],
    query: dict[str, list[str]],
) -> list[Any] | None:
    if not varies_by:
        return None
    selected = [query.get(name, [None])[0] for name in varies_by]
    if not all(selected):
        return None
    for row in variations:
        attrs = row[_ATTR] if len(row) > _ATTR else {}
        if not isinstance(attrs, dict):
            continue
        if all(attrs.get(name, "").strip() == value.strip() for name, value in zip(varies_by, selected, strict=True)):
            return row
    return None


def _match_by_sku(variations: list[list[Any]], sku: str) -> list[Any] | None:
    for row in variations:
        if str(row[_CODE]) == sku:
            return row
    return None


def _pack_text(title: str, attrs: dict[str, str]) -> str:
    if not attrs:
        return title
    suffix = " ".join(attrs.values())
    if suffix.lower() in title.lower():
        return title
    return f"{title} {suffix}"


@register("petshopdirect")
class PetshopdirectAdapter(HttpAdapter):
    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        super().__init__(retailer_id, config)
        self.base_url = f"https://www.{config.domain}"

    def _product_url(self, slug: str) -> str:
        slug = slug.strip("/")
        return f"{self.base_url}/shop/item/{slug}/"

    def _parse_page(self, html: str, url: str) -> Fetch:
        variations = _extract_variations(html)
        checked_sku = _CHECKED_SKU.search(html)
        hidden_title = _HIDDEN_TITLE.search(html)
        hidden_price = _HIDDEN_PRICE.search(html)

        row: list[Any] | None = None
        title = hidden_title.group(1).strip() if hidden_title else url

        if variations:
            if checked_sku:
                row = _match_by_sku(variations, checked_sku.group(1))
            if row is None:
                varies_match = _VARIES_BY.search(html)
                varies_by = json.loads(varies_match.group(1)) if varies_match else []
                query = parse_qs(urlparse(url).query)
                row = _match_by_query(variations, varies_by, query)
            if row is None and len(variations) == 1:
                row = variations[0]

        if row is not None:
            attrs = row[_ATTR] if len(row) > _ATTR and isinstance(row[_ATTR], dict) else {}
            price = _variation_price(row)
            status = str(row[_STAT]) if len(row) > _STAT else "available"
            sku = str(row[_CODE])
            pack_text = _pack_text(title, attrs)
            in_stock = _in_stock(status)
        elif hidden_price:
            price = round(float(hidden_price.group(1)), 2)
            sku = checked_sku.group(1) if checked_sku else None
            pack_text = title
            in_stock = True
        else:
            msg = f"No product data on Pet Shop Direct page: {url}"
            raise ValueError(msg)

        return Fetch(
            retailer=self.retailer_id,
            url=url,
            sku=sku,
            title=title,
            price=price,
            in_stock=in_stock,
            pack_text=pack_text,
            offers=default_offers(price),
            source="petshopdirect-neto-variations",
        )

    def fetch(self, url_or_sku: str) -> Fetch:
        if url_or_sku.startswith("http"):
            url = url_or_sku.split("#")[0]
        else:
            url = self._product_url(url_or_sku)

        resp = self._get(url)
        return self._parse_page(resp.text, url)

    def iter_variants(self, url: str) -> Iterator[CatalogEntry]:
        seed = discovery_seed_url(url, self.retailer_id)
        resp = self._get(seed)
        html = resp.text
        variations = _extract_variations(html)
        if not variations:
            return
        varies_match = _VARIES_BY.search(html)
        varies_by = json.loads(varies_match.group(1)) if varies_match else []
        hidden_title = _HIDDEN_TITLE.search(html)
        title = hidden_title.group(1).strip() if hidden_title else seed
        base = str(resp.url).split("?")[0].split("#")[0]
        if not base.endswith("/"):
            base = f"{base}/"

        for row in variations:
            attrs = row[_ATTR] if len(row) > _ATTR and isinstance(row[_ATTR], dict) else {}
            if varies_by:
                query_params = {
                    name: attrs[name]
                    for name in varies_by
                    if name in attrs and attrs[name]
                }
                if len(query_params) != len(varies_by):
                    continue
                variant_url = f"{base}?{urlencode(query_params)}"
            else:
                variant_url = base
            sku = str(row[_CODE])
            pack = _pack_text(title, attrs)
            yield CatalogEntry(
                handle=sku,
                title=pack,
                url=variant_url,
                price=_variation_price(row),
                in_stock=_in_stock(str(row[_STAT]) if len(row) > _STAT else "available"),
            )

    def search(self, query: str) -> list[Fetch]:
        return []
