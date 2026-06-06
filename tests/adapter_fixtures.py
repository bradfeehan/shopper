"""Shared retailer adapter fixtures — re-exports from per-retailer modules."""

from __future__ import annotations

from fixtures.bp import (
    BP_LISTING_CASES,
    BP_RETAILER,
    BpListingCase,
    bp_page_html,
    bp_search_html,
    load_bp_product_ld,
)
from fixtures.common import ListingCase
from fixtures.hb import (
    HB_LISTING_CASES,
    HB_RETAILER,
    HbListingCase,
    load_hb_product_json,
)
from fixtures.mw import MW_LISTING_CASES, MW_RETAILER, MwListingCase
from fixtures.pb import PB_LISTING_CASES, PB_RETAILER, PbListingCase, pb_product_html
from fixtures.pc import PC_LISTING_CASES, PC_RETAILER, PcListingCase
from fixtures.po import PO_LISTING_CASES, PO_RETAILER, PoListingCase
from fixtures.ps import (
    PS_LISTING_CASES,
    PS_RETAILER,
    PsListingCase,
    load_ps_product_json,
    load_ps_selling_plans,
    ps_page_html,
)
from fixtures.sd import SD_LISTING_CASES, SD_RETAILER, SdListingCase

__all__ = [
    "BP_LISTING_CASES",
    "BP_RETAILER",
    "BpListingCase",
    "HB_LISTING_CASES",
    "HB_RETAILER",
    "HbListingCase",
    "ListingCase",
    "MW_LISTING_CASES",
    "MW_RETAILER",
    "MwListingCase",
    "PB_LISTING_CASES",
    "PB_RETAILER",
    "PbListingCase",
    "PC_LISTING_CASES",
    "PC_RETAILER",
    "PcListingCase",
    "PO_LISTING_CASES",
    "PO_RETAILER",
    "PoListingCase",
    "PS_LISTING_CASES",
    "PS_RETAILER",
    "PsListingCase",
    "SD_LISTING_CASES",
    "SD_RETAILER",
    "SdListingCase",
    "bp_page_html",
    "bp_search_html",
    "load_bp_product_ld",
    "load_hb_product_json",
    "load_ps_product_json",
    "load_ps_selling_plans",
    "pb_product_html",
    "ps_page_html",
]
