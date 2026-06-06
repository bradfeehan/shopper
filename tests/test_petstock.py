import pytest

from adapter_fixtures import (
    PS_LISTING_CASES,
    PS_RETAILER,
    PsListingCase,
    ps_product_page_html,
)
from shop.adapters.petstock import (
    PetstockAdapter,
    _product_from_html,
    normalize_handle,
)
from shop.offers import BuyOnceOffer, SubscriptionOffer
from shop.unit import Pack, Unit


@pytest.fixture
def adapter() -> PetstockAdapter:
    return PetstockAdapter("PS", PS_RETAILER)


def test_normalize_handle_strips_variant_suffix():
    assert normalize_handle("breeders-choice-recycled-paper-cat-litter-variant-132214000002") == (
        "breeders-choice-recycled-paper-cat-litter",
        "132214000002",
    )
    assert normalize_handle("plain-product-handle") == ("plain-product-handle", None)


def test_catalog_base_url_uses_public_site(adapter: PetstockAdapter):
    assert adapter.catalog_base_url == "https://www.petstock.com.au"


@pytest.mark.parametrize("case", PS_LISTING_CASES, ids=lambda c: c.slug)
def test_product_from_html_fixture(adapter: PetstockAdapter, case: PsListingCase) -> None:
    product = _product_from_html(ps_product_page_html(case.slug), url=case.url)
    assert product["title"]
    assert len(product["variants"]) >= 1
    assert len(product.get("sellingPlans") or []) == case.selling_plan_count


@pytest.mark.parametrize("case", PS_LISTING_CASES, ids=lambda c: c.slug)
def test_parse_product_matches_live_run(adapter: PetstockAdapter, case: PsListingCase) -> None:
    product = _product_from_html(ps_product_page_html(case.slug), url=case.url)
    fetch = adapter._parse_product(
        product,
        case.url,
        variant_sku=case.variant_sku,
    )

    assert fetch.price == case.price
    assert fetch.sku == case.variant_sku
    assert fetch.in_stock is case.in_stock
    assert fetch.source == "petstock-next-data"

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
