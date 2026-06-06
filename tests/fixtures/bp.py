"""Budget Pet Products adapter fixtures — browser-captured JSON-LD (2026-06-06)."""

from __future__ import annotations

import json
from dataclasses import dataclass

from shop.config import Retailer, ShippingPolicy
from shop.types import BaseUnit

# Captured product JSON-LD strings (Cloudflare blocks live httpx recording).
_PRODUCT_LD_JSON: dict[str, str] = {
    "breeders-choice-biodegradable-recycled-paper-litter-for-cats-30l12kg-7783": (
        '{"@context":"https://schema.org","@type":"Product","name":"Breeders Choice '
        'Biodegradable Recycled Paper Litter For Cats 30L/12kg","description":"Breeders '
        'Choice Biodegradable Recycled Paper Litter For Cats 30L/12kg","image":'
        '"https://cdnpublic.budgetpetproducts.com.au/products_pictures/2023/08/28/thumb/'
        'a9fa39a2-264a-4cd4-97a8-11bf9987cb1b.jpg","@id":"https://www.budgetpetproducts.com.au/'
        'product/breeders-choice-biodegradable-recycled-paper-litter-for-cats-30l12kg/7783",'
        '"url":"https://www.budgetpetproducts.com.au/product/breeders-choice-biodegradable-'
        'recycled-paper-litter-for-cats-30l12kg/7783","sku":7783,"productID":7783,"offers":'
        '[{"@type":"Offer","price":34.26,"priceCurrency":"AUD","availability":'
        '"https://schema.org/InStock","itemCondition":"https://schema.org/NewCondition",'
        '"url":"https://www.budgetpetproducts.com.au/product/breeders-choice-biodegradable-'
        'recycled-paper-litter-for-cats-30l12kg/7783","seller":{"@type":"Organization",'
        '"name":"Budget Pet Products"},"priceValidUntil":"2027-01-04"},{"@type":"Offer",'
        '"price":32.55,"priceCurrency":"AUD","availability":"https://schema.org/InStock",'
        '"itemCondition":"https://schema.org/NewCondition","url":"https://www.'
        'budgetpetproducts.com.au/product/breeders-choice-biodegradable-recycled-paper-'
        'litter-for-cats-30l12kg/7783","seller":{"@type":"Organization","name":"Budget Pet '
        'Products"},"description":"4.99% Off with Auto Delivery subscription. Cancel '
        'anytime.","priceValidUntil":"2027-01-04"}],"brand":"Breeders Choice"}'
    ),
    (
        "breeders-choice-plus-natural-probiotics-biodegradable-recycled-paper-"
        "litter-for-cats-10l3kg-21130"
    ): (
        '{"@context":"https://schema.org","@type":"Product","name":"Breeders Choice Plus '
        'Natural Probiotics Biodegradable Recycled Paper Litter For Cats 10L/3kg",'
        '"description":"Breeders Choice Plus Natural Probiotics Biodegradable Recycled '
        'Paper Litter For Cats 10L/3kg","image":"https://cdnpublic.budgetpetproducts.com.au/'
        'products_pictures/2023/08/28/thumb/c28553c1-31e3-495b-adac-5895ce728620.jpg",'
        '"@id":"https://www.budgetpetproducts.com.au/product/breeders-choice-plus-natural-'
        'probiotics-biodegradable-recycled-paper-litter-for-cats-10l3kg/21130","url":'
        '"https://www.budgetpetproducts.com.au/product/breeders-choice-plus-natural-'
        'probiotics-biodegradable-recycled-paper-litter-for-cats-10l3kg/21130","sku":21130,'
        '"productID":21130,"offers":[{"@type":"Offer","price":18.75,"priceCurrency":"AUD",'
        '"availability":"https://schema.org/InStock","itemCondition":"https://schema.org/'
        'NewCondition","url":"https://www.budgetpetproducts.com.au/product/breeders-choice-'
        'plus-natural-probiotics-biodegradable-recycled-paper-litter-for-cats-10l3kg/21130",'
        '"seller":{"@type":"Organization","name":"Budget Pet Products"},"priceValidUntil":'
        '"2026-07-06"},{"@type":"Offer","price":17.81,"priceCurrency":"AUD","availability":'
        '"https://schema.org/InStock","itemCondition":"https://schema.org/NewCondition",'
        '"url":"https://www.budgetpetproducts.com.au/product/breeders-choice-plus-natural-'
        'probiotics-biodegradable-recycled-paper-litter-for-cats-10l3kg/21130","seller":'
        '{"@type":"Organization","name":"Budget Pet Products"},"description":"5.01% Off with '
        'Auto Delivery subscription. Cancel anytime.","priceValidUntil":"2026-07-06"}],'
        '"brand":"Breeders Choice"}'
    ),
    (
        "breeders-choice-plus-natural-probiotics-biodegradable-recycled-paper-"
        "litter-for-cats-20l6kg-21571"
    ): (
        '{"@context":"https://schema.org","@type":"Product","name":"Breeders Choice Plus '
        'Natural Probiotics Biodegradable Recycled Paper Litter For Cats 20L/6kg",'
        '"description":"Breeders Choice Plus Natural Probiotics Biodegradable Recycled '
        'Paper Litter For Cats 20L/6kg","image":"https://cdnpublic.budgetpetproducts.com.au/'
        'products_pictures/2023/08/29/thumb/c8b22f38-df94-4c53-ab91-7e7eedc48fa3.jpg",'
        '"@id":"https://www.budgetpetproducts.com.au/product/breeders-choice-plus-natural-'
        'probiotics-biodegradable-recycled-paper-litter-for-cats-20l6kg/21571","url":'
        '"https://www.budgetpetproducts.com.au/product/breeders-choice-plus-natural-'
        'probiotics-biodegradable-recycled-paper-litter-for-cats-20l6kg/21571","sku":21571,'
        '"productID":21571,"offers":[{"@type":"Offer","price":36.78,"priceCurrency":"AUD",'
        '"availability":"https://schema.org/InStock","itemCondition":"https://schema.org/'
        'NewCondition","url":"https://www.budgetpetproducts.com.au/product/breeders-choice-'
        'plus-natural-probiotics-biodegradable-recycled-paper-litter-for-cats-20l6kg/21571",'
        '"seller":{"@type":"Organization","name":"Budget Pet Products"},"priceValidUntil":'
        '"2026-07-06"},{"@type":"Offer","price":34.94,"priceCurrency":"AUD","availability":'
        '"https://schema.org/InStock","itemCondition":"https://schema.org/NewCondition",'
        '"url":"https://www.budgetpetproducts.com.au/product/breeders-choice-plus-natural-'
        'probiotics-biodegradable-recycled-paper-litter-for-cats-20l6kg/21571","seller":'
        '{"@type":"Organization","name":"Budget Pet Products"},"description":"5% Off with '
        'Auto Delivery subscription. Cancel anytime.","priceValidUntil":"2026-07-06"}],'
        '"brand":"Breeders Choice"}'
    ),
    "hills-prescription-diet-feline-td-dental-care-chicken-dry-cat-food-15kg-7658": (
        '{"@context":"https://schema.org","@type":"Product","name":"Hills Prescription Diet '
        'Feline td Dental Care Chicken Dry Cat Food 1.5kg","description":"Hills Prescription '
        'Diet Feline td Dental Care Chicken Dry Cat Food 1.5kg","image":"https://cdnpublic.'
        'budgetpetproducts.com.au/products_pictures/2023/08/28/thumb/c1c60fd4-70b5-405d-93b8-'
        '3521f5965494.jpg","@id":"https://www.budgetpetproducts.com.au/product/hills-'
        'prescription-diet-feline-td-dental-care-chicken-dry-cat-food-15kg/7658","url":'
        '"https://www.budgetpetproducts.com.au/product/hills-prescription-diet-feline-td-'
        'dental-care-chicken-dry-cat-food-15kg/7658","sku":7658,"productID":7658,"offers":'
        '[{"@type":"Offer","price":56.53,"priceCurrency":"AUD","availability":'
        '"https://schema.org/InStock","itemCondition":"https://schema.org/NewCondition",'
        '"url":"https://www.budgetpetproducts.com.au/product/hills-prescription-diet-feline-'
        'td-dental-care-chicken-dry-cat-food-15kg/7658","seller":{"@type":"Organization",'
        '"name":"Budget Pet Products"},"priceValidUntil":"2026-07-06"},{"@type":"Offer",'
        '"price":53.7,"priceCurrency":"AUD","availability":"https://schema.org/InStock",'
        '"itemCondition":"https://schema.org/NewCondition","url":"https://www.'
        'budgetpetproducts.com.au/product/hills-prescription-diet-feline-td-dental-care-'
        'chicken-dry-cat-food-15kg/7658","seller":{"@type":"Organization","name":"Budget Pet '
        'Products"},"description":"5.01% Off with Auto Delivery subscription. Cancel '
        'anytime.","priceValidUntil":"2026-07-06"}],"brand":"Hills Prescription Diet"}'
    ),
    "hills-prescription-diet-feline-td-dental-care-chicken-dry-cat-food-3kg-7657": (
        '{"@context":"https://schema.org","@type":"Product","name":"Hills Prescription Diet '
        'Feline td Dental Care Chicken Dry Cat Food 3kg","description":"Hills Prescription '
        'Diet Feline td Dental Care Chicken Dry Cat Food 3kg","image":"https://cdnpublic.'
        'budgetpetproducts.com.au/products_pictures/2023/08/28/thumb/13b80fc1-be74-4cf1-872d-'
        'b7af7622399d.jpg","@id":"https://www.budgetpetproducts.com.au/product/hills-'
        'prescription-diet-feline-td-dental-care-chicken-dry-cat-food-3kg/7657","url":'
        '"https://www.budgetpetproducts.com.au/product/hills-prescription-diet-feline-td-'
        'dental-care-chicken-dry-cat-food-3kg/7657","sku":7657,"productID":7657,"offers":'
        '[{"@type":"Offer","price":77.1,"priceCurrency":"AUD","availability":'
        '"https://schema.org/InStock","itemCondition":"https://schema.org/NewCondition",'
        '"url":"https://www.budgetpetproducts.com.au/product/hills-prescription-diet-feline-'
        'td-dental-care-chicken-dry-cat-food-3kg/7657","seller":{"@type":"Organization",'
        '"name":"Budget Pet Products"},"priceValidUntil":"2026-07-06"},{"@type":"Offer",'
        '"price":73.25,"priceCurrency":"AUD","availability":"https://schema.org/InStock",'
        '"itemCondition":"https://schema.org/NewCondition","url":"https://www.'
        'budgetpetproducts.com.au/product/hills-prescription-diet-feline-td-dental-care-'
        'chicken-dry-cat-food-3kg/7657","seller":{"@type":"Organization","name":"Budget Pet '
        'Products"},"description":"4.99% Off with Auto Delivery subscription. Cancel '
        'anytime.","priceValidUntil":"2026-07-06"}],"brand":"Hills Prescription Diet"}'
    ),
    "royal-canin-indoor-sterilised-mature-senior-7-in-gravy-pouches-wet-cat-food-85g-x-12-17191": (
        '{"@context":"https://schema.org","@type":"Product","name":"Royal Canin Indoor '
        'Sterilised Mature Senior 7+ In Gravy Pouches Wet Cat Food 85g x 12","description":'
        '"Royal Canin Indoor Sterilised Mature Senior 7+ In Gravy Pouches Wet Cat Food 85g x '
        '12","image":"https://cdnpublic.budgetpetproducts.com.au/products_pictures/2023/08/25/'
        'thumb/06252806-2179-49fd-9856-d4ece3fabb48.jpg","@id":"https://www.'
        'budgetpetproducts.com.au/product/royal-canin-indoor-sterilised-mature-senior-7-in-'
        'gravy-pouches-wet-cat-food-85g-x-12/17191","url":"https://www.budgetpetproducts.com.'
        'au/product/royal-canin-indoor-sterilised-mature-senior-7-in-gravy-pouches-wet-cat-'
        'food-85g-x-12/17191","sku":17191,"productID":17191,"offers":[{"@type":"Offer",'
        '"price":39.67,"priceCurrency":"AUD","availability":"https://schema.org/InStock",'
        '"itemCondition":"https://schema.org/NewCondition","url":"https://www.'
        'budgetpetproducts.com.au/product/royal-canin-indoor-sterilised-mature-senior-7-in-'
        'gravy-pouches-wet-cat-food-85g-x-12/17191","seller":{"@type":"Organization",'
        '"name":"Budget Pet Products"},"priceValidUntil":"2026-07-06"},{"@type":"Offer",'
        '"price":37.69,"priceCurrency":"AUD","availability":"https://schema.org/InStock",'
        '"itemCondition":"https://schema.org/NewCondition","url":"https://www.'
        'budgetpetproducts.com.au/product/royal-canin-indoor-sterilised-mature-senior-7-in-'
        'gravy-pouches-wet-cat-food-85g-x-12/17191","seller":{"@type":"Organization",'
        '"name":"Budget Pet Products"},"description":"4.99% Off with Auto Delivery '
        'subscription. Cancel anytime.","priceValidUntil":"2026-07-06"}],"brand":"Royal Canin"}'
    ),
}


@dataclass(frozen=True)
class BpListingCase:
    slug: str
    url: str
    product_sku: str
    price: float
    pack_size: float
    base_unit: BaseUnit
    unit_price: float
    in_stock: bool = True


BP_RETAILER = Retailer(
    name="Budget Pet Products",
    domain="budgetpetproducts.com.au",
    adapter="budgetpetproducts",
    postcode="2000",
    shipping=ShippingPolicy(type="flat", amount=9.95),
)

BP_LISTING_CASES: tuple[BpListingCase, ...] = (
    BpListingCase(
        "breeders-choice-biodegradable-recycled-paper-litter-for-cats-30l12kg-7783",
        "https://www.budgetpetproducts.com.au/product/breeders-choice-biodegradable-recycled-paper-litter-for-cats-30l12kg/7783",
        "7783",
        34.26,
        30.0,
        "L",
        1.14,
    ),
    BpListingCase(
        "breeders-choice-plus-natural-probiotics-biodegradable-recycled-paper-litter-for-cats-10l3kg-21130",
        "https://www.budgetpetproducts.com.au/product/breeders-choice-plus-natural-probiotics-biodegradable-recycled-paper-litter-for-cats-10l3kg/21130",
        "21130",
        18.75,
        10.0,
        "L",
        1.88,
    ),
    BpListingCase(
        "breeders-choice-plus-natural-probiotics-biodegradable-recycled-paper-litter-for-cats-20l6kg-21571",
        "https://www.budgetpetproducts.com.au/product/breeders-choice-plus-natural-probiotics-biodegradable-recycled-paper-litter-for-cats-20l6kg/21571",
        "21571",
        36.78,
        20.0,
        "L",
        1.84,
    ),
    BpListingCase(
        "hills-prescription-diet-feline-td-dental-care-chicken-dry-cat-food-15kg-7658",
        "https://www.budgetpetproducts.com.au/product/hills-prescription-diet-feline-td-dental-care-chicken-dry-cat-food-15kg/7658",
        "7658",
        56.53,
        1.5,
        "kg",
        37.69,
    ),
    BpListingCase(
        "hills-prescription-diet-feline-td-dental-care-chicken-dry-cat-food-3kg-7657",
        "https://www.budgetpetproducts.com.au/product/hills-prescription-diet-feline-td-dental-care-chicken-dry-cat-food-3kg/7657",
        "7657",
        77.10,
        3.0,
        "kg",
        25.70,
    ),
    BpListingCase(
        "royal-canin-indoor-sterilised-mature-senior-7-in-gravy-pouches-wet-cat-food-85g-x-12-17191",
        "https://www.budgetpetproducts.com.au/product/royal-canin-indoor-sterilised-mature-senior-7-in-gravy-pouches-wet-cat-food-85g-x-12/17191",
        "17191",
        39.67,
        12.0,
        "count",
        3.31,
    ),
)


def load_bp_product_ld(slug: str) -> dict[str, object]:
    raw = _PRODUCT_LD_JSON[slug]
    data = json.loads(raw)
    if not isinstance(data, dict):
        msg = f"Expected JSON object for BP fixture {slug!r}"
        raise TypeError(msg)
    return data


def bp_page_html(slug: str) -> str:
    """Minimal HTML wrapper around captured product JSON-LD."""
    ld = _PRODUCT_LD_JSON[slug]
    return (
        "<!DOCTYPE html><html><head>"
        f'<script type="application/ld+json">{ld}</script>'
        "</head><body></body></html>"
    )


def bp_search_html(*urls: str) -> str:
    """Synthetic Neto search-results page linking to product URLs."""
    links = "\n".join(f'<a href="{url}">product</a>' for url in urls)
    return f"<html><body>{links}</body></html>"
