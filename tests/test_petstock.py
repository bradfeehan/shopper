from dataclasses import dataclass

import pytest

from adapter_fixtures import (
    PS_LISTING_CASES,
    PS_RETAILER,
    PsListingCase,
    load_ps_product_json,
    load_ps_selling_plans,
    ps_page_html,
)
from shop.adapters.petstock import PetstockAdapter, normalize_handle
from shop.offers import BuyOnceOffer, SubscriptionOffer
from shop.unit import Pack, Unit


@pytest.fixture
def adapter(monkeypatch: pytest.MonkeyPatch) -> PetstockAdapter:
    """Product .json fixtures omit `available`; avoid live /products.json catalog crawl."""
    instance = PetstockAdapter("PS", PS_RETAILER)
    monkeypatch.setattr(instance, "_availability_from_catalog", lambda _handle: True)
    return instance


def test_normalize_handle_strips_variant_suffix():
    assert normalize_handle("breeders-choice-recycled-paper-cat-litter-variant-132214000002") == (
        "breeders-choice-recycled-paper-cat-litter",
        "132214000002",
    )
    assert normalize_handle("plain-product-handle") == ("plain-product-handle", None)


def test_catalog_base_url_uses_public_site(adapter: PetstockAdapter):
    assert adapter.catalog_base_url == "https://www.petstock.com.au"
    assert adapter.base_url == "https://petstockv2.myshopify.com"


@dataclass
class _FakeResponse:
    text: str


@pytest.mark.parametrize("case", PS_LISTING_CASES, ids=lambda c: c.slug)
def test_selling_plans_from_page(
    adapter: PetstockAdapter, case: PsListingCase, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        adapter,
        "_get",
        lambda _url: _FakeResponse(text=ps_page_html(case.slug)),
    )

    plans = adapter._selling_plans_from_page(case.url)

    assert len(plans) == case.selling_plan_count
    assert str(plans[0].get("name", "")).startswith("Delivery every")


@pytest.mark.parametrize("case", PS_LISTING_CASES, ids=lambda c: c.slug)
def test_parse_product_matches_live_run(adapter: PetstockAdapter, case: PsListingCase) -> None:
    data = load_ps_product_json(case.slug)
    selling_plans = load_ps_selling_plans(case.slug)
    fetch = adapter._parse_product(
        data,
        case.url,
        case.product_handle,
        variant_sku=case.variant_sku,
        selling_plans=selling_plans,
    )

    assert fetch.price == case.price
    assert fetch.sku == case.variant_sku
    assert fetch.in_stock is case.in_stock
    assert fetch.source == "petstock-shopify-json"

    base = Unit.from_id(case.base_unit)
    pack = Pack.parse(fetch.pack_text or fetch.title, base)
    assert pack.size == pytest.approx(case.pack_size)
    assert pack.unit_price_at(fetch.price) == pytest.approx(case.unit_price, abs=0.01)

    assert isinstance(fetch.offers[0], BuyOnceOffer)
    assert fetch.offers[0].price == case.price
    subs = [o for o in fetch.offers if isinstance(o, SubscriptionOffer)]
    assert len(subs) == case.selling_plan_count
    assert subs[0].price == case.subscription_price
    assert subs[0].cadence_weeks == 2
    assert len(fetch.offers) == 1 + case.selling_plan_count
