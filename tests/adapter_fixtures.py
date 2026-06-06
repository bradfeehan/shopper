"""Shared retailer adapter fixtures — re-exports from per-retailer modules."""

from __future__ import annotations

from fixtures.common import ListingCase
from fixtures.hb import (
    HB_LISTING_CASES,
    HB_RETAILER,
    HbListingCase,
    load_hb_product_json,
)
from fixtures.po import PO_LISTING_CASES, PO_RETAILER, PoListingCase
from fixtures.ps import (
    PS_LISTING_CASES,
    PS_RETAILER,
    PsListingCase,
    load_ps_product_json,
    load_ps_selling_plans,
    ps_page_html,
)

__all__ = [
    "HB_LISTING_CASES",
    "HB_RETAILER",
    "HbListingCase",
    "ListingCase",
    "PO_LISTING_CASES",
    "PO_RETAILER",
    "PoListingCase",
    "PS_LISTING_CASES",
    "PS_RETAILER",
    "PsListingCase",
    "load_hb_product_json",
    "load_ps_product_json",
    "load_ps_selling_plans",
    "ps_page_html",
]
