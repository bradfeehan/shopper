"""Habitat Pets (HB) adapter fixtures."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from shop.config import Retailer, ShippingPolicy
from shop.types import BaseUnit

FIXTURES = Path(__file__).parent / "hb"


@dataclass(frozen=True)
class HbListingCase:
    slug: str
    url: str
    price: float
    pack_size: float
    base_unit: BaseUnit
    unit_price: float
    in_stock: bool = True


HB_RETAILER = Retailer(
    name="Habitat Pets",
    domain="habitatpets.com.au",
    adapter="shopify",
    postcode="2000",
    shipping=ShippingPolicy(type="free_over", threshold=99.0, fallback_flat=9.95),
)

# From `shop run` 2026-06-06T095822 — all configured HB listings.
HB_LISTING_CASES: tuple[HbListingCase, ...] = (
    HbListingCase(
        "breeders-choice-30ltr",
        "https://habitatpets.com.au/products/breeders-choice-30ltr",
        31.99,
        30.0,
        "L",
        1.07,
    ),
    HbListingCase(
        "breeders-choice-plus-probiotic-cat-litter-24l",
        "https://habitatpets.com.au/products/breeders-choice-plus-probiotic-cat-litter-24l",
        35.99,
        24.0,
        "L",
        1.50,
    ),
    HbListingCase(
        "breeders-choice-plus-probiotic-litter-10l",
        "https://habitatpets.com.au/products/breeders-choice-plus-probiotic-litter-10l",
        17.99,
        10.0,
        "L",
        1.80,
    ),
    HbListingCase(
        "hills-prescription-diet-cat-t-d-dental-care-dry-food-1-5kg",
        "https://habitatpets.com.au/products/hills-prescription-diet-cat-t-d-dental-care-dry-food-1-5kg",
        57.99,
        1.5,
        "kg",
        38.66,
    ),
    HbListingCase(
        "hills-prescription-diet-cat-t-d-dental-care-dry-food-3kg",
        "https://habitatpets.com.au/products/hills-prescription-diet-cat-t-d-dental-care-dry-food-3kg",
        93.99,
        3.0,
        "kg",
        31.33,
    ),
    HbListingCase(
        "royal-canin-cat-indoor-7-with-gravy-wet-food-pouch-85g",
        "https://habitatpets.com.au/products/royal-canin-cat-indoor-7-with-gravy-wet-food-pouch-85g",
        2.55,
        1.0,
        "count",
        2.55,
    ),
    HbListingCase(
        "royal-canin-cat-indoor-7-with-gravy-wet-food-pouches-85g-x-12",
        "https://habitatpets.com.au/products/royal-canin-cat-indoor-7-with-gravy-wet-food-pouches-85g-x-12",
        27.99,
        12.0,
        "count",
        2.33,
    ),
)


def load_hb_product_json(slug: str) -> dict[str, object]:
    return json.loads((FIXTURES / f"{slug}.json").read_text())
