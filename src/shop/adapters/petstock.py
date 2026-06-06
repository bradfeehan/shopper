"""Pet Stock — headless Shopify storefront via petstockv2.myshopify.com JSON API."""

from __future__ import annotations

import json
import re
from typing import Any

from shop.adapters.registry import register
from shop.adapters.shopify import ShopifyAdapter, _handle_from_url, _to_aud
from shop.config import Retailer
from shop.models import Fetch
from shop.offers import BuyOnceOffer, Offer, SellingPlan, SubscriptionOffer
from shop.types import RetailerId

_PUBLIC_BASE = "https://www.petstock.com.au"


def normalize_handle(handle: str) -> tuple[str, str | None]:
    """Strip Pet Stock variant suffix for Shopify product JSON lookup."""
    if "-variant-" in handle:
        base, sku = handle.rsplit("-variant-", 1)
        return base, sku
    return handle, None


@register("petstock")
class PetstockAdapter(ShopifyAdapter):
    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        super().__init__(retailer_id, config)

    @property
    def catalog_base_url(self) -> str:
        return _PUBLIC_BASE

    def fetch(self, url_or_sku: str) -> Fetch:
        if url_or_sku.startswith("http"):
            url = url_or_sku
            raw_handle = _handle_from_url(url)
        else:
            raw_handle = url_or_sku
            url = f"{_PUBLIC_BASE}/products/{raw_handle}"

        handle, variant_sku = normalize_handle(raw_handle)
        resp = self._get(self._product_json_url(handle))
        selling_plans = self._selling_plans_from_page(url)
        return self._parse_product(
            resp.json(),
            url,
            handle,
            variant_sku=variant_sku,
            selling_plans=selling_plans,
        )

    def _selling_plans_from_page(self, url: str) -> list[SellingPlan]:
        resp = self._get(url)
        match = re.search(
            r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',
            resp.text,
            re.DOTALL,
        )
        if not match:
            return []
        data = json.loads(match.group(1))
        product = data["props"]["pageProps"]["product"]
        raw = product.get("sellingPlans")
        return list(raw) if isinstance(raw, list) else []

    def _parse_product(
        self,
        data: dict[str, Any],
        url: str,
        handle: str,
        *,
        variant_sku: str | None = None,
        selling_plans: list[SellingPlan] | None = None,
    ) -> Fetch:
        product = data["product"]
        variants: list[dict[str, Any]] = product["variants"]
        variant = variants[0]
        if variant_sku:
            for candidate in variants:
                if candidate.get("sku") == variant_sku:
                    variant = candidate
                    break

        price = _to_aud(variant["price"])
        compare = variant.get("compare_at_price")
        on_special = bool(compare and float(compare) > float(variant["price"]))
        was_price = _to_aud(compare) if on_special and compare else None
        grams = variant.get("grams") or product.get("grams")
        title = product["title"]
        variant_label = variant.get("title") or variant.get("option1")
        if variant_label and variant_label != "Default Title":
            pack_text = f"{title} {variant_label}"
        else:
            pack_text = title
        available = variant.get("available")
        if available is None:
            available = self._availability_from_catalog(handle)
        in_stock = bool(available) if available is not None else True

        offer_list: list[Offer] = [BuyOnceOffer.from_price(price)]
        offer_list.extend(
            SubscriptionOffer.from_selling_plans(price, selling_plans or [])
        )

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
            offers=tuple(offer_list),
            source="petstock-shopify-json",
        )
