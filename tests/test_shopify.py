import pytest

from adapter_fixtures import (
    HB_LISTING_CASES,
    HB_RETAILER,
    HbListingCase,
    load_hb_product_json,
)
from shop.adapters.shopify import ShopifyAdapter
from shop.offers import BuyOnceOffer
from shop.unit import Pack, Unit


@pytest.fixture
def adapter(monkeypatch: pytest.MonkeyPatch) -> ShopifyAdapter:
    """Product .json fixtures omit `available`; avoid live /products.json catalog crawl."""
    instance = ShopifyAdapter("HB", HB_RETAILER)
    monkeypatch.setattr(instance, "_availability_from_catalog", lambda _handle: True)
    return instance


@pytest.mark.parametrize("case", HB_LISTING_CASES, ids=lambda c: c.slug)
def test_parse_product_matches_live_run(adapter: ShopifyAdapter, case: HbListingCase) -> None:
    data = load_hb_product_json(case.slug)
    fetch = adapter._parse_product(data, case.url, case.slug)

    assert fetch.price == case.price
    assert fetch.in_stock is case.in_stock
    assert fetch.source == "shopify-products-json"
    assert len(fetch.offers) == 1
    assert isinstance(fetch.offers[0], BuyOnceOffer)
    assert fetch.offers[0].price == case.price

    base = Unit.from_id(case.base_unit)
    pack = Pack.parse(fetch.pack_text or fetch.title, base)
    assert pack.size == pytest.approx(case.pack_size)
    assert pack.unit_price_at(fetch.price) == pytest.approx(case.unit_price, abs=0.01)
