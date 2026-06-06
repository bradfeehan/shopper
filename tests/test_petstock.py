import json
from pathlib import Path

from shop.adapters.petstock import PetstockAdapter, normalize_handle
from shop.config import Retailer, ShippingPolicy
from shop.offers import BuyOnceOffer, SubscriptionOffer
from shop.unit import LITRE, Pack


def test_normalize_handle_strips_variant_suffix():
    assert normalize_handle("breeders-choice-recycled-paper-cat-litter-variant-132214000002") == (
        "breeders-choice-recycled-paper-cat-litter",
        "132214000002",
    )
    assert normalize_handle("plain-product-handle") == ("plain-product-handle", None)


def test_parse_product_selects_variant_by_sku():
    fixture = Path(__file__).parent / "fixtures" / "petstock_breeders_choice.json"
    data = json.loads(fixture.read_text())
    config = Retailer(
        name="Pet Stock",
        domain="petstockv2.myshopify.com",
        adapter="petstock",
        postcode="2000",
        shipping=ShippingPolicy(type="free_over", threshold=49.0, fallback_flat=9.95),
    )
    adapter = PetstockAdapter("PS", config)
    url = (
        "https://www.petstock.com.au/products/"
        "breeders-choice-recycled-paper-cat-litter-variant-132214000002"
    )
    selling_plans = [
        {
            "id": "gid://shopify/SellingPlan/1414660232",
            "name": "Delivery every 4 Weeks",
            "adjustmentPercentage": 10,
        },
        {
            "id": "gid://shopify/SellingPlan/1414824072",
            "name": "Delivery every 12 Weeks",
            "adjustmentPercentage": 10,
        },
    ]
    fetch = adapter._parse_product(
        data,
        url,
        "breeders-choice-recycled-paper-cat-litter",
        variant_sku="132214000002",
        selling_plans=selling_plans,
    )

    assert fetch.price == 31.99
    assert fetch.sku == "132214000002"
    assert fetch.title == "Breeder's Choice Recycled Paper Cat Litter"
    assert fetch.pack_text == "Breeder's Choice Recycled Paper Cat Litter 30L"
    assert fetch.in_stock is True
    assert fetch.source == "petstock-shopify-json"

    pack = Pack.parse(fetch.pack_text, LITRE)
    assert pack.size == 30.0
    assert pack.unit is LITRE

    assert len(fetch.offers) == 3
    assert isinstance(fetch.offers[0], BuyOnceOffer)
    assert fetch.offers[0].price == 31.99
    subs = [o for o in fetch.offers if isinstance(o, SubscriptionOffer)]
    assert len(subs) == 2
    assert subs[0].price == 28.79
    assert subs[0].cadence_weeks == 4


def test_catalog_base_url_uses_public_site():
    config = Retailer(
        name="Pet Stock",
        domain="petstockv2.myshopify.com",
        adapter="petstock",
        postcode="2000",
        shipping=ShippingPolicy(type="flat", amount=9.95),
    )
    adapter = PetstockAdapter("PS", config)
    assert adapter.catalog_base_url == "https://www.petstock.com.au"
    assert adapter.base_url == "https://petstockv2.myshopify.com"
