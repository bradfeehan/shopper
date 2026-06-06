"""My Pet Warehouse (MW) adapter fixtures — PetO BigCommerce storefront."""

from __future__ import annotations

from dataclasses import dataclass

from shop.config import Retailer, ShippingPolicy
from shop.types import BaseUnit

MW_RETAILER = Retailer(
    name="My Pet Warehouse",
    domain="mypetwarehouse.com.au",
    adapter="mypetwarehouse",
    postcode="2000",
    shipping=ShippingPolicy(type="flat", amount=9.95),
)


@dataclass(frozen=True)
class MwListingCase:
    slug: str
    url: str
    variant_mpn: str
    price: float
    pack_size: float
    base_unit: BaseUnit
    unit_price: float
    in_stock: bool = True


# From live PetO storefront (MW redirects) 2026-06-06 — configured MW listings.
MW_LISTING_CASES: tuple[MwListingCase, ...] = (
    MwListingCase(
        "breeders-choice-cat-litter-30l",
        "https://www.mypetwarehouse.com.au/breeders-choice-cat-litter/?mpn=132214000002",
        "132214000002",
        29.99,
        30.0,
        "L",
        1.00,
    ),
    MwListingCase(
        "breeders-choice-plus-probiotic-cat-litter-10l",
        "https://www.mypetwarehouse.com.au/breeders-choice-plus-probiotic-cat-litter/",
        "100000081067",
        18.99,
        10.0,
        "L",
        1.90,
    ),
    MwListingCase(
        "hills-prescription-diet-t-d-dental-care-dry-cat-food-1-5kg",
        "https://www.mypetwarehouse.com.au/hills-prescription-diet-t-d-dental-care-dry-cat-food/?mpn=133211000065",
        "133211000065",
        54.99,
        1.5,
        "kg",
        36.66,
    ),
    MwListingCase(
        "hills-prescription-diet-t-d-dental-care-dry-cat-food-3kg",
        "https://www.mypetwarehouse.com.au/hills-prescription-diet-t-d-dental-care-dry-cat-food/?mpn=133211000066",
        "133211000066",
        84.99,
        3.0,
        "kg",
        28.33,
    ),
    MwListingCase(
        "royal-canin-adult-indoor-7-in-gravy-wet-cat-food-pouches-12x85g",
        "https://www.mypetwarehouse.com.au/royal-canin-adult-indoor-7-in-gravy-wet-cat-food-pouches/",
        "100000023153",
        45.25,
        12.0,
        "count",
        3.77,
    ),
)
