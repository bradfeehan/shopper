"""Pet Stock — Next.js storefront via browser + ``__NEXT_DATA__`` (no Shopify JSON API)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from shop.adapters.base import BrowserAdapter
from shop.adapters.registry import register
from shop.adapters.shopify import _handle_from_url, _to_aud
from shop.config import Retailer
from shop.errors import PageParseError
from shop.models import CatalogEntry, Fetch
from shop.offers import BuyOnceOffer, Offer, SellingPlan, SubscriptionOffer
from shop.parsers.embeds import extract_next_data
from shop.types import RetailerId

_PUBLIC_BASE = "https://www.petstock.com.au"


def normalize_handle(handle: str) -> tuple[str, str | None]:
    """Strip Pet Stock variant suffix for base product page lookup."""
    if "-variant-" in handle:
        base, sku = handle.rsplit("-variant-", 1)
        return base, sku
    return handle, None


def _variant_label(variant: dict[str, Any]) -> str | None:
    options = variant.get("selectedOptions")
    if isinstance(options, list) and options:
        first = options[0]
        if isinstance(first, dict):
            value = first.get("value")
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def _variant_in_stock(variant: dict[str, Any]) -> bool:
    if variant.get("inStockInNetwork") is False:
        return False
    qty = variant.get("quantityAvailable")
    if isinstance(qty, (int, float)):
        return qty > 0
    return True


def _weight_grams(variant: dict[str, Any]) -> int | None:
    dimension = variant.get("dimension")
    if not isinstance(dimension, dict):
        return None
    weight = dimension.get("weight")
    if isinstance(weight, (int, float)) and weight > 0:
        return int(weight * 1000)
    return None


def _product_from_html(html: str, *, url: str) -> dict[str, Any]:
    data = extract_next_data(html)
    if not data:
        msg = f"No __NEXT_DATA__ on Pet Stock page {url}"
        raise PageParseError(msg, html=html)
    product = data.get("props", {}).get("pageProps", {}).get("product")
    if not isinstance(product, dict):
        msg = f"No product in __NEXT_DATA__ on {url}"
        raise PageParseError(msg, html=html)
    return product


@register("petstock")
class PetstockAdapter(BrowserAdapter):
    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        super().__init__(retailer_id, config)

    @property
    def catalog_base_url(self) -> str:
        return _PUBLIC_BASE

    def _load_product_page(self, url: str) -> dict[str, Any]:
        return _product_from_html(self.fetch_html(url), url=url)

    def _select_variant(
        self,
        product: dict[str, Any],
        *,
        variant_sku: str | None,
    ) -> dict[str, Any]:
        variants: list[dict[str, Any]] = product.get("variants") or []
        if not variants:
            msg = "No variants in Pet Stock product page"
            raise PageParseError(msg)
        if variant_sku:
            for candidate in variants:
                if candidate.get("sku") == variant_sku:
                    return candidate
        return variants[0]

    def _parse_product(
        self,
        product: dict[str, Any],
        url: str,
        *,
        variant_sku: str | None = None,
    ) -> Fetch:
        variant = self._select_variant(product, variant_sku=variant_sku)
        price = _to_aud(variant["price"])
        title = str(product["title"])
        variant_label = _variant_label(variant)
        if variant_label:
            pack_text = f"{title} {variant_label}"
        else:
            pack_text = title

        selling_plans_raw = product.get("sellingPlans")
        selling_plans: list[SellingPlan] = (
            list(selling_plans_raw) if isinstance(selling_plans_raw, list) else []
        )

        offer_list: list[Offer] = [BuyOnceOffer.from_price(price)]
        offer_list.extend(
            SubscriptionOffer.from_selling_plans(price, selling_plans)
        )

        return Fetch(
            retailer=self.retailer_id,
            url=url,
            sku=str(variant.get("sku") or variant.get("id") or ""),
            title=title,
            price=price,
            in_stock=_variant_in_stock(variant),
            on_special=False,
            was_price=None,
            weight_grams=_weight_grams(variant),
            pack_text=pack_text,
            offers=tuple(offer_list),
            source="petstock-next-data",
        )

    def fetch(self, url_or_sku: str) -> Fetch:
        if url_or_sku.startswith("http"):
            url = url_or_sku
            raw_handle = _handle_from_url(url)
        else:
            raw_handle = url_or_sku
            url = f"{_PUBLIC_BASE}/products/{raw_handle}"

        _, variant_sku = normalize_handle(raw_handle)
        product = self._load_product_page(url)
        return self._parse_product(product, url, variant_sku=variant_sku)

    def iter_variants(self, url: str) -> Iterator[CatalogEntry]:
        handle = _handle_from_url(url) if url.startswith("http") else url
        base, _ = normalize_handle(handle)
        page_url = f"{_PUBLIC_BASE}/products/{base}"
        product = self._load_product_page(page_url)
        title = str(product["title"])
        variants: list[dict[str, Any]] = product.get("variants") or []
        for variant in variants:
            sku = str(variant.get("sku") or variant.get("id") or "")
            if len(variants) > 1:
                variant_handle = f"{base}-variant-{sku}"
            else:
                variant_handle = base
            variant_url = f"{_PUBLIC_BASE}/products/{variant_handle}"
            variant_label = _variant_label(variant)
            if variant_label:
                entry_title = f"{title} {variant_label}"
            else:
                entry_title = title
            yield CatalogEntry(
                handle=variant_handle,
                title=entry_title,
                url=variant_url,
                price=_to_aud(variant["price"]),
                in_stock=_variant_in_stock(variant),
            )
