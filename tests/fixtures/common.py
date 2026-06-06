"""Shared test fixture types for retailer adapter listing cases."""

from __future__ import annotations

from dataclasses import dataclass

from shop.types import BaseUnit


@dataclass(frozen=True)
class ListingCase:
    """Generic listing assertion case — extend with retailer-specific fields as needed."""

    slug: str
    url: str
    price: float
    pack_size: float
    base_unit: BaseUnit
    unit_price: float
    in_stock: bool = True
    on_special: bool = False
    # Optional subscription fields (Pet Circle, Pet Stock, etc.)
    subscription_price: float | None = None
    subscription_weeks: int | None = None
    selling_plan_count: int | None = None
    # Optional variant identifiers
    variant_sku: str | None = None
    variant_mpn: str | None = None
    product_handle: str | None = None
    product_sku: str | None = None
