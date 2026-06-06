"""Petbarn adapter fixtures — captured from live fetch 2026-06-06."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from shop.config import Retailer, ShippingPolicy
from shop.types import BaseUnit

FIXTURES = Path(__file__).parent / "pb"


@dataclass(frozen=True)
class PbListingCase:
    slug: str
    url: str
    variant_sku: str
    price: float
    pack_size: float
    base_unit: BaseUnit
    unit_price: float
    in_stock: bool = True


PB_RETAILER = Retailer(
    name="Petbarn",
    domain="petbarn.com.au",
    adapter="petbarn",
    postcode="2000",
    shipping=ShippingPolicy(
        type="tiered",
        tiers=[
            {"max": 49.99, "amount": 9.95},
            {"max": None, "amount": 0.0},
        ],
    ),
)

PB_LISTING_CASES: tuple[PbListingCase, ...] = (
    PbListingCase(
        "breeders-choice-cat-litter-30l",
        "https://www.petbarn.com.au/p/breeders-choice-cat-litter/117874",
        "117874",
        38.49,
        30.0,
        "L",
        1.28,
    ),
    PbListingCase(
        "breeders-choice-cat-litter-10l",
        "https://www.petbarn.com.au/p/breeders-choice-cat-litter/146851",
        "146851",
        15.49,
        10.0,
        "L",
        1.55,
    ),
    PbListingCase(
        "hills-prescription-diet-t-d-dental-care-adult-cat-food-1-5kg",
        "https://www.petbarn.com.au/p/hill-s-prescription-diet-t-d-dental-care-adult-cat-food/133451",
        "133451",
        55.99,
        1.5,
        "kg",
        37.33,
    ),
    PbListingCase(
        "hills-prescription-diet-t-d-dental-care-adult-cat-food-3kg",
        "https://www.petbarn.com.au/p/hill-s-prescription-diet-t-d-dental-care-adult-cat-food/133452",
        "133452",
        91.99,
        3.0,
        "kg",
        30.66,
    ),
    PbListingCase(
        "royal-canin-indoor-7-adult-cat-pouch-85gx12",
        "https://www.petbarn.com.au/p/royal-canin-indoor-7-adult-cat-pouch-85gx12",
        "139423",
        44.99,
        12.0,
        "count",
        3.75,
    ),
)


def pb_product_html(slug: str) -> str:
    """Saved product page HTML for offline parser tests."""
    return (FIXTURES / f"{slug}.html").read_text()
