"""Pet Shop Direct (SD) adapter fixtures."""

from __future__ import annotations

from dataclasses import dataclass

from shop.config import Retailer, ShippingPolicy
from shop.types import BaseUnit

SD_RETAILER = Retailer(
    name="Pet Shop Direct",
    domain="petshopdirect.com.au",
    adapter="petshopdirect",
    postcode="2000",
    shipping=ShippingPolicy(type="flat", amount=9.95),
)


@dataclass(frozen=True)
class SdListingCase:
    slug: str
    url: str
    variant_sku: str
    price: float
    pack_size: float
    base_unit: BaseUnit
    unit_price: float
    in_stock: bool = True


# From live fetch 2026-06-06 — configured SD listings (Hills t/d not stocked online).
SD_LISTING_CASES: tuple[SdListingCase, ...] = (
    SdListingCase(
        "breeders-choice-cat-litter-30-litre",
        "https://www.petshopdirect.com.au/shop/item/breeders-choice-cat-litter-30-litre/kitty-litter",
        "B17010",
        33.95,
        30.0,
        "L",
        1.13,
    ),
    SdListingCase(
        "royal-canin-indoor-7-in-gravy-pouch-85g",
        "https://www.petshopdirect.com.au/shop/item/royal-canin-indoor-7-in-gravy-pouch-85g/royal-canin-cat-food",
        "RC13984",
        3.20,
        1.0,
        "count",
        3.20,
    ),
    SdListingCase(
        "royal-canin-indoor-7-in-gravy-box-12-x-85g",
        "https://www.petshopdirect.com.au/shop/item/royal-canin-indoor-7-in-gravy-box-12-x-85g/royal-canin-cat-food",
        "RC13977",
        31.95,
        12.0,
        "count",
        2.66,
    ),
)
