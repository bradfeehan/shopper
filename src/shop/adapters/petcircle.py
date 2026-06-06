"""Pet Circle — commercetools Next.js storefront via JSON-LD + embedded RSC data."""

from __future__ import annotations

import codecs
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import Any, cast
from urllib.parse import quote_plus, urlparse

from shop.adapters.base import HttpAdapter
from shop.adapters.registry import register
from shop.config import Retailer
from shop.discovery_urls import discovery_seed_url
from shop.http import create_http_client
from shop.models import CatalogEntry, Fetch
from shop.offers import BuyOnceOffer, IntroOffer, Offer, SubscriptionOffer
from shop.types import RetailerId

_BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

_LD_JSON_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)
_RSC_CHUNK_RE = re.compile(r'self\.__next_f\.push\(\[1,"((?:\\.|[^"\\])*)"\]\)')
_SEARCH_URL_RE = re.compile(
    r"https://www\.petcircle\.com\.au/product/[a-z0-9-]+(?:/[a-z0-9]+)?",
    re.IGNORECASE,
)
_SKU_KEY_RE = re.compile(r"^[A-Z0-9]+$")


@dataclass(frozen=True)
class _ParsedUrl:
    url: str
    slug: str
    sku: str | None


@dataclass(frozen=True)
class _RscVariant:
    price: float | None = None
    was_price: float | None = None
    ad_price: float | None = None
    ad_incentive_price: float | None = None
    ad_incentive_condition: str | None = None
    cadence_weeks: int | None = None
    weight_kg: float | None = None
    pack_size: str | None = None
    ad_eligible: bool = False


def _decode_rsc(html: str) -> str:
    chunks = _RSC_CHUNK_RE.findall(html)
    decoded: list[str] = []
    for chunk in chunks:
        try:
            decoded.append(codecs.decode(chunk, "unicode_escape"))
        except UnicodeDecodeError:
            decoded.append(chunk)
    return "".join(decoded)


def _product_group(html: str) -> dict[str, Any]:
    for match in _LD_JSON_RE.finditer(html):
        data = cast(dict[str, Any], json.loads(match.group(1)))
        if data.get("@type") == "ProductGroup":
            return data
    msg = "No ProductGroup JSON-LD found in page"
    raise ValueError(msg)


def _cent_amount(block: str, field: str) -> float | None:
    match = re.search(rf'"{field}":\{{"value":\{{"centAmount":(\d+)', block)
    if match:
        return round(int(match.group(1)) / 100, 2)
    match = re.search(rf'"{field}":(\d+)', block)
    return round(int(match.group(1)) / 100, 2) if match else None


def _field_int(block: str, field: str) -> int | None:
    match = re.search(rf'"{field}":(\d+)', block)
    return int(match.group(1)) if match else None


def _ad_incentive_condition(block: str) -> str | None:
    match = re.search(r'"summary":"([^"]+)"', block)
    return match.group(1) if match else None


def _parse_rsc_block(block: str) -> _RscVariant:
    weeks = _field_int(block, "auto-delivery-frequency")
    if weeks is None:
        after = block[block.find('"sku":') + 6 :]
        weeks = _field_int(after[:800], "auto-delivery-frequency")
    return _RscVariant(
        price=_cent_amount(block, "currentPrice"),
        was_price=_cent_amount(block, "wasPrice"),
        ad_price=_cent_amount(block, "adPrice"),
        ad_incentive_price=_cent_amount(block, "adIncentivePrice"),
        ad_incentive_condition=_ad_incentive_condition(block),
        cadence_weeks=weeks,
        weight_kg=_field_float(block, "weight"),
        pack_size=_display_value(block),
        ad_eligible='"auto-delivery-eligible":true' in block,
    )


def _rsc_variants(html: str) -> dict[str, _RscVariant]:
    decoded = _decode_rsc(html)
    variants: dict[str, _RscVariant] = {}

    for part in re.split(r'(?=\{"adIncentiveOfferBadge":|\{"key":"[A-Z0-9]+")', decoded):
        key_match = re.search(r'"key":"([^"]+)"', part)
        if not key_match:
            continue
        key = key_match.group(1).upper()
        if not _SKU_KEY_RE.match(key):
            continue
        variants[key] = _parse_rsc_block(part)

    for match in re.finditer(r'"sku":"([^"]+)"', decoded):
        sku = match.group(1).upper()
        if not _SKU_KEY_RE.match(sku) or sku in variants:
            continue
        block = decoded[max(0, match.start() - 1200) : match.start() + 2500]
        if _cent_amount(block, "currentPrice") is None:
            continue
        variants[sku] = _parse_rsc_block(block)

    for part in re.split(r'(?=\{"adIncentiveOfferBadge":|\{"key":"[A-Z0-9]+")', decoded):
        if '"adIncentiveOfferBadge"' not in part or re.search(r'"key":"[A-Z0-9]+"', part):
            continue
        pack = _display_value(part)
        if not pack:
            continue
        condition = _ad_incentive_condition(part)
        incentive = _cent_amount(part, "adIncentivePrice")
        for key, variant in list(variants.items()):
            if variant.pack_size != pack:
                continue
            variants[key] = replace(
                variant,
                ad_incentive_price=incentive or variant.ad_incentive_price,
                ad_incentive_condition=condition or variant.ad_incentive_condition,
            )

    return variants


def _field_float(block: str, field: str) -> float | None:
    match = re.search(rf'"{field}":([\d.]+)', block)
    return float(match.group(1)) if match else None


def _display_value(block: str) -> str | None:
    match = re.search(r'"displayValue":"([^"]+)"', block)
    return match.group(1) if match else None


def _parse_url(url_or_sku: str, base_url: str) -> _ParsedUrl:
    if url_or_sku.startswith("http"):
        parsed = urlparse(url_or_sku)
        parts = parsed.path.strip("/").split("/")
        if len(parts) < 2 or parts[0] != "product":
            msg = f"Not a Pet Circle product URL: {url_or_sku}"
            raise ValueError(msg)
        slug = parts[1]
        sku = parts[2].split("?")[0].upper() if len(parts) > 2 else None
        return _ParsedUrl(url=url_or_sku, slug=slug, sku=sku)

    msg = f"Pet Circle fetch requires a full product URL, not {url_or_sku!r}"
    raise ValueError(msg)


def _variant_from_jsonld(
    product_group: dict[str, Any],
    sku: str | None,
) -> dict[str, Any]:
    variants_raw = product_group.get("hasVariant", [])
    variants = variants_raw if isinstance(variants_raw, list) else []
    if not variants:
        msg = "ProductGroup has no variants"
        raise ValueError(msg)
    if sku:
        target = sku.upper()
        for variant in variants:
            if not isinstance(variant, dict):
                continue
            if str(variant.get("sku", "")).upper() == target:
                return variant
        msg = f"Variant {sku!r} not found in ProductGroup"
        raise ValueError(msg)
    first = variants[0]
    if not isinstance(first, dict):
        msg = "ProductGroup variant is not an object"
        raise ValueError(msg)
    return first


def _in_stock(availability: object) -> bool:
    if isinstance(availability, str):
        return "InStock" in availability
    return True


def _title(product_group: dict[str, Any], variant: dict[str, Any]) -> str:
    brand = product_group.get("brand", {})
    brand_name = brand.get("name") if isinstance(brand, dict) else None
    name = variant.get("name") or product_group.get("name") or "Product"
    if brand_name and brand_name.lower() not in str(name).lower():
        return f"{brand_name} {name}"
    return str(name)


def _offers(
    price: float,
    rsc: _RscVariant | None,
) -> tuple[Offer, ...]:
    offer_list: list[Offer] = [BuyOnceOffer.from_price(price)]
    if rsc is None:
        return tuple(offer_list)

    weeks = rsc.cadence_weeks
    if weeks is None:
        return tuple(offer_list)

    sub_prices: set[float] = set()
    ad_price = rsc.ad_price
    if ad_price is not None and ad_price < price:
        offer_list.append(
            SubscriptionOffer(
                price=ad_price,
                cadence_weeks=weeks,
                name=f"Auto Delivery every {weeks} weeks",
            )
        )
        sub_prices.add(ad_price)

    incentive = rsc.ad_incentive_price
    if incentive is not None and incentive < price:
        offer_list.append(
            IntroOffer(
                price=incentive,
                cadence_weeks=weeks,
                condition=rsc.ad_incentive_condition or "New Auto Delivery customer",
            )
        )
    return tuple(offer_list)


@register("petcircle")
class PetcircleAdapter(HttpAdapter):
    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        super().__init__(retailer_id, config)
        self._client.close()
        self._client = create_http_client(
            headers={
                "User-Agent": _BROWSER_UA,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }
        )
        self.base_url = f"https://www.{config.domain}"

    def _product_page_url(self, slug: str, sku: str | None = None) -> str:
        if sku:
            return f"{self.base_url}/product/{slug}/{sku.lower()}"
        return f"{self.base_url}/product/{slug}"

    def _parse_product(self, html: str, parsed: _ParsedUrl) -> Fetch:
        product_group = _product_group(html)
        variant = _variant_from_jsonld(product_group, parsed.sku)
        offers_data = variant.get("offers", {})
        price = round(float(offers_data.get("price", 0)), 2)
        sku = str(variant.get("sku", "")).upper()
        size = variant.get("size")
        title = _title(product_group, variant)
        pack_text = f"{title} {size}" if size else title
        in_stock = _in_stock(offers_data.get("availability"))

        rsc = _rsc_variants(html).get(sku)
        if rsc and rsc.price is not None:
            price = rsc.price
        was_price = rsc.was_price if rsc else None
        on_special = bool(was_price and was_price > price)
        was = was_price if on_special else None

        weight_grams: int | None = None
        if rsc and rsc.weight_kg is not None:
            weight_grams = int(rsc.weight_kg * 1000)

        url = offers_data.get("url") or parsed.url
        if isinstance(url, str) and not url.startswith("http"):
            url = f"{self.base_url}{url}"

        return Fetch(
            retailer=self.retailer_id,
            url=str(url),
            sku=sku,
            title=title,
            price=price,
            in_stock=in_stock,
            on_special=on_special,
            was_price=was,
            weight_grams=weight_grams,
            pack_text=pack_text,
            offers=_offers(price, rsc),
            source="petcircle-jsonld-rsc",
        )

    def fetch(self, url_or_sku: str) -> Fetch:
        parsed = _parse_url(url_or_sku, self.base_url)
        resp = self._get(parsed.url)
        return self._parse_product(resp.text, parsed)

    def iter_variants(self, url: str) -> Iterator[CatalogEntry]:
        seed = discovery_seed_url(url, self.retailer_id)
        resp = self._get(seed)
        product_group = _product_group(resp.text)
        variants_raw = product_group.get("hasVariant", [])
        variants = variants_raw if isinstance(variants_raw, list) else []
        for variant in variants:
            if not isinstance(variant, dict):
                continue
            offer = variant.get("offers")
            if not isinstance(offer, dict):
                continue
            entry_url = offer.get("url") or variant.get("url")
            if not isinstance(entry_url, str) or not entry_url:
                continue
            price = offer.get("price")
            if price is None:
                continue
            title = _title(product_group, variant)
            size = variant.get("size")
            if size and str(size).lower() not in title.lower():
                title = f"{title} {size}"
            sku = str(variant.get("sku") or "")
            yield CatalogEntry(
                handle=sku or entry_url.rsplit("/", 1)[-1],
                title=title,
                url=entry_url.split("?")[0].split("#")[0],
                price=round(float(price), 2),
                in_stock=_in_stock(offer.get("availability")),
            )

    def search(self, query: str) -> list[Fetch]:
        url = f"{self.base_url}/search?searchTerm={quote_plus(query)}"
        resp = self._get(url)
        decoded = _decode_rsc(resp.text)
        seen: set[str] = set()
        results: list[Fetch] = []
        for match in _SEARCH_URL_RE.finditer(decoded):
            product_url = match.group(0)
            key = product_url.lower()
            if key in seen:
                continue
            seen.add(key)
            try:
                results.append(self.fetch(product_url))
            except Exception:
                continue
            if len(results) >= 10:
                break
        return results
