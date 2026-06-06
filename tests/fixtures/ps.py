"""Pet Stock (PS) adapter fixtures."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from shop.config import Retailer, ShippingPolicy
from shop.types import BaseUnit

FIXTURES = Path(__file__).parent / "ps"


@dataclass(frozen=True)
class PsListingCase:
    slug: str
    url: str
    variant_sku: str
    product_handle: str
    price: float
    pack_size: float
    base_unit: BaseUnit
    unit_price: float
    subscription_price: float
    selling_plan_count: int = 9
    in_stock: bool = True


PS_RETAILER = Retailer(
    name="Pet Stock",
    domain="petstock.com.au",
    adapter="petstock",
    postcode="2000",
    shipping=ShippingPolicy(type="free_over", threshold=49.0, fallback_flat=9.95),
)

# From `shop run` 2026-06-06T095822 — all configured PS listings.
PS_LISTING_CASES: tuple[PsListingCase, ...] = (
    PsListingCase(
        "breeders-choice-recycled-paper-cat-litter-variant-132214000002",
        "https://www.petstock.com.au/products/breeders-choice-recycled-paper-cat-litter-variant-132214000002",
        "132214000002",
        "breeders-choice-recycled-paper-cat-litter",
        31.99,
        30.0,
        "L",
        1.07,
        28.79,
    ),
    PsListingCase(
        "hills-prescription-diet-t-d-dental-chicken-dry-cat-food-variant-133211000065",
        "https://www.petstock.com.au/products/hills-prescription-diet-t-d-dental-chicken-dry-cat-food-variant-133211000065",
        "133211000065",
        "hills-prescription-diet-t-d-dental-chicken-dry-cat-food",
        54.99,
        1.5,
        "kg",
        36.66,
        46.74,
    ),
    PsListingCase(
        "hills-prescription-diet-t-d-dental-chicken-dry-cat-food-variant-133211000066",
        "https://www.petstock.com.au/products/hills-prescription-diet-t-d-dental-chicken-dry-cat-food-variant-133211000066",
        "133211000066",
        "hills-prescription-diet-t-d-dental-chicken-dry-cat-food",
        67.00,
        3.0,
        "kg",
        22.33,
        56.95,
    ),
    PsListingCase(
        "royal-canin-indoor-7-adult-gravy-wet-cat-food-variant-100000023153",
        "https://www.petstock.com.au/products/royal-canin-indoor-7-adult-gravy-wet-cat-food-variant-100000023153",
        "100000023153",
        "royal-canin-indoor-7-adult-gravy-wet-cat-food",
        3.73,
        1.0,
        "count",
        3.73,
        3.17,
    ),
    PsListingCase(
        "royal-canin-indoor-7-adult-gravy-wet-cat-food-variant-110000010036",
        "https://www.petstock.com.au/products/royal-canin-indoor-7-adult-gravy-wet-cat-food-variant-110000010036",
        "110000010036",
        "royal-canin-indoor-7-adult-gravy-wet-cat-food",
        41.00,
        12.0,
        "count",
        3.42,
        34.85,
    ),
)


def load_ps_product_json(slug: str) -> dict[str, object]:
    return json.loads((FIXTURES / f"{slug}.json").read_text())


def load_ps_selling_plans(slug: str) -> list[dict[str, object]]:
    data = json.loads((FIXTURES / "pages" / f"{slug}.json").read_text())
    raw = data.get("sellingPlans")
    return list(raw) if isinstance(raw, list) else []


def _shopify_variant_to_next(variant: dict[str, object]) -> dict[str, object]:
    label = variant.get("option1") or variant.get("title") or "Default"
    weight = variant.get("weight")
    dimension = {"weight": weight} if isinstance(weight, (int, float)) else None
    return {
        "id": str(variant.get("id", "")),
        "sku": variant.get("sku"),
        "price": variant.get("price"),
        "quantityAvailable": 100,
        "inStockInNetwork": True,
        "selectedOptions": [{"name": "Size", "value": str(label)}],
        "dimension": dimension,
    }


def ps_product_page_html(slug: str) -> str:
    """HTML with ``__NEXT_DATA__`` built from Shopify JSON + selling-plan fixtures."""
    shop = load_ps_product_json(slug)
    page_extra = json.loads((FIXTURES / "pages" / f"{slug}.json").read_text())
    product = shop["product"]
    next_product = {
        "title": product["title"],
        "handle": product["handle"],
        "variants": [_shopify_variant_to_next(v) for v in product["variants"]],
        "sellingPlans": page_extra.get("sellingPlans", []),
    }
    payload = json.dumps({"props": {"pageProps": {"product": next_product}}})
    return (
        f'<html><script id="__NEXT_DATA__" type="application/json">{payload}</script></html>'
    )


def ps_page_html(slug: str) -> str:
    """Alias for :func:`ps_product_page_html`."""
    return ps_product_page_html(slug)
