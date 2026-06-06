"""Pet Circle (PC) adapter fixtures."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from shop.config import Retailer, ShippingPolicy
from shop.types import BaseUnit

_CASSETTES = Path(__file__).parent.parent / "cassettes" / "test_adapter_fetch"

PC_RETAILER = Retailer(
    name="Pet Circle",
    domain="petcircle.com.au",
    adapter="petcircle",
    postcode="2000",
    shipping=ShippingPolicy(type="free_over", threshold=49.0, fallback_flat=7.95),
)


@dataclass(frozen=True)
class PcListingCase:
    slug: str
    url: str
    variant_sku: str
    price: float
    pack_size: float
    base_unit: BaseUnit
    unit_price: float
    subscription_price: float
    subscription_weeks: int
    intro_price: float | None = None
    in_stock: bool = True


# From live Pet Circle storefront 2026-06-06 — configured PC listings.
PC_LISTING_CASES: tuple[PcListingCase, ...] = (
    PcListingCase(
        "breeders-choice-cat-litter-30l",
        "https://www.petcircle.com.au/product/breeders-choice-cat-litter/fib0751",
        "FIB0751",
        33.49,
        30.0,
        "L",
        1.12,
        28.47,
        4,
        intro_price=26.79,
    ),
    PcListingCase(
        "hills-prescription-diet-td-dental-care-dry-cat-food-1-5kg",
        "https://www.petcircle.com.au/product/hills-prescription-diet-td-dental-care-dry-cat-food/10363hg",
        "10363HG",
        48.99,
        1.5,
        "kg",
        32.66,
        46.54,
        7,
        intro_price=39.19,
    ),
    PcListingCase(
        "royal-canin-adult-instinctive-7-plus-gravy-wet-cat-food-pouches-12x85g",
        "https://www.petcircle.com.au/product/royal-canin-adult-instinctive-7-plus-gravy-wet-cat-food-pouches/rcyd664",
        "RCYD664",
        39.99,
        12.0,
        "count",
        3.33,
        37.99,
        3,
    ),
)


@lru_cache(maxsize=None)
def pc_page_html(slug: str) -> str:
    """Product page HTML replayed from VCR cassettes (browser adapter, no live Chrome in tests)."""
    cassette = _CASSETTES / f"test_pc_fetch_listing[{slug}].yaml"
    data = yaml.safe_load(cassette.read_text())
    body = data["interactions"][0]["response"]["body"]
    html = body.get("string")
    if not isinstance(html, str):
        msg = f"No HTML body in cassette for {slug}"
        raise ValueError(msg)
    return html
