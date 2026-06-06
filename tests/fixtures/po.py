"""Peto (PO) adapter fixtures — BigCommerce storefront."""

from __future__ import annotations

from dataclasses import dataclass

from shop.config import Retailer, ShippingPolicy
from shop.types import BaseUnit

PO_RETAILER = Retailer(
    name="Peto",
    domain="peto.com.au",
    adapter="bigcommerce",
    postcode="2000",
    shipping=ShippingPolicy(type="flat", amount=9.95),
)


@dataclass(frozen=True)
class PoListingCase:
    slug: str
    url: str
    price: float
    pack_size: float
    base_unit: BaseUnit
    unit_price: float
    on_special: bool = False
    in_stock: bool = True


# From live fetch 2026-06-06 — configured PO listings.
PO_LISTING_CASES: tuple[PoListingCase, ...] = (
    PoListingCase(
        "breeders-choice-cat-litter-30l",
        "https://peto.com.au/breeders-choice-cat-litter/",
        29.99,
        30.0,
        "L",
        1.00,
        on_special=True,
    ),
    PoListingCase(
        "hills-prescription-diet-t-d-dental-care-dry-cat-food-3kg",
        "https://peto.com.au/hills-prescription-diet-t-d-dental-care-dry-cat-food/",
        84.99,
        3.0,
        "kg",
        28.33,
    ),
    PoListingCase(
        "royal-canin-adult-indoor-7-in-gravy-wet-cat-food-pouches-12x85g",
        "https://peto.com.au/royal-canin-adult-indoor-7-in-gravy-wet-cat-food-pouches/",
        45.25,
        12.0,
        "count",
        3.77,
    ),
)
