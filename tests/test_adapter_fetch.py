"""End-to-end adapter fetch tests — HTTP replayed from VCR cassettes."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from adapter_fixtures import (
    HB_LISTING_CASES,
    HB_RETAILER,
    MW_LISTING_CASES,
    MW_RETAILER,
    PC_LISTING_CASES,
    PC_RETAILER,
    PO_LISTING_CASES,
    PO_RETAILER,
    PS_LISTING_CASES,
    PS_RETAILER,
    SD_LISTING_CASES,
    SD_RETAILER,
    HbListingCase,
    MwListingCase,
    PcListingCase,
    PoListingCase,
    PsListingCase,
    SdListingCase,
)
from fixtures.pb import PB_LISTING_CASES, PB_RETAILER, PbListingCase
from shop.adapters.bigcommerce import BigCommerceAdapter
from shop.adapters.mypetwarehouse import MypetwarehouseAdapter
from shop.adapters.petbarn import PetbarnAdapter
from shop.adapters.petcircle import PetcircleAdapter
from shop.adapters.petshopdirect import PetshopdirectAdapter
from shop.adapters.petstock import PetstockAdapter
from shop.adapters.shopify import ShopifyAdapter
from shop.offers import BuyOnceOffer, SubscriptionOffer
from shop.unit import Pack, Unit


@pytest.fixture
def hb_adapter(monkeypatch: pytest.MonkeyPatch) -> Iterator[ShopifyAdapter]:
    adapter = ShopifyAdapter("HB", HB_RETAILER)
    monkeypatch.setattr(adapter, "_availability_from_catalog", lambda _handle: True)
    yield adapter
    adapter.close()


@pytest.fixture
def po_adapter() -> Iterator[BigCommerceAdapter]:
    adapter = BigCommerceAdapter("PO", PO_RETAILER)
    yield adapter
    adapter.close()


@pytest.fixture
def ps_adapter(monkeypatch: pytest.MonkeyPatch) -> Iterator[PetstockAdapter]:
    adapter = PetstockAdapter("PS", PS_RETAILER)
    monkeypatch.setattr(adapter, "_availability_from_catalog", lambda _handle: True)
    yield adapter
    adapter.close()


@pytest.fixture
def pc_adapter() -> Iterator[PetcircleAdapter]:
    adapter = PetcircleAdapter("PC", PC_RETAILER)
    yield adapter
    adapter.close()


@pytest.fixture
def mw_adapter() -> Iterator[MypetwarehouseAdapter]:
    adapter = MypetwarehouseAdapter("MW", MW_RETAILER)
    yield adapter
    adapter.close()


@pytest.fixture
def pb_adapter() -> Iterator[PetbarnAdapter]:
    adapter = PetbarnAdapter("PB", PB_RETAILER)
    yield adapter
    adapter.close()


@pytest.fixture
def sd_adapter() -> Iterator[PetshopdirectAdapter]:
    adapter = PetshopdirectAdapter("SD", SD_RETAILER)
    yield adapter
    adapter.close()


@pytest.mark.vcr
@pytest.mark.parametrize("case", HB_LISTING_CASES, ids=lambda c: c.slug)
def test_hb_fetch_listing(hb_adapter: ShopifyAdapter, case: HbListingCase) -> None:
    fetch = hb_adapter.fetch(case.url)

    assert fetch.price == case.price
    assert fetch.in_stock is case.in_stock
    assert fetch.source == "shopify-products-json"
    assert len(fetch.offers) == 1
    assert isinstance(fetch.offers[0], BuyOnceOffer)

    base = Unit.from_id(case.base_unit)
    pack = Pack.parse(fetch.pack_text or fetch.title, base)
    assert pack.size == pytest.approx(case.pack_size)
    assert pack.unit_price_at(fetch.price) == pytest.approx(case.unit_price, abs=0.01)


@pytest.mark.vcr
@pytest.mark.parametrize("case", PO_LISTING_CASES, ids=lambda c: c.slug)
def test_po_fetch_listing(po_adapter: BigCommerceAdapter, case: PoListingCase) -> None:
    fetch = po_adapter.fetch(case.url)

    assert fetch.price == case.price
    assert fetch.in_stock is case.in_stock
    assert fetch.on_special is case.on_special
    assert fetch.source == "bigcommerce-bcdata"
    assert len(fetch.offers) == 1
    assert isinstance(fetch.offers[0], BuyOnceOffer)

    base = Unit.from_id(case.base_unit)
    pack = Pack.parse(fetch.pack_text or fetch.title, base)
    assert pack.size == pytest.approx(case.pack_size)
    assert pack.unit_price_at(fetch.price) == pytest.approx(case.unit_price, abs=0.01)


@pytest.mark.vcr
@pytest.mark.parametrize("case", PS_LISTING_CASES, ids=lambda c: c.slug)
def test_ps_fetch_listing(ps_adapter: PetstockAdapter, case: PsListingCase) -> None:
    fetch = ps_adapter.fetch(case.url)

    assert fetch.price == case.price
    assert fetch.sku == case.variant_sku
    assert fetch.in_stock is case.in_stock
    assert fetch.source == "petstock-shopify-json"

    base = Unit.from_id(case.base_unit)
    pack = Pack.parse(fetch.pack_text or fetch.title, base)
    assert pack.size == pytest.approx(case.pack_size)
    assert pack.unit_price_at(fetch.price) == pytest.approx(case.unit_price, abs=0.01)

    assert isinstance(fetch.offers[0], BuyOnceOffer)
    subs = [o for o in fetch.offers if isinstance(o, SubscriptionOffer)]
    assert len(subs) == case.selling_plan_count
    assert subs[0].price == case.subscription_price
    assert len(fetch.offers) == 1 + case.selling_plan_count


@pytest.mark.vcr
@pytest.mark.parametrize("case", PC_LISTING_CASES, ids=lambda c: c.slug)
def test_pc_fetch_listing(pc_adapter: PetcircleAdapter, case: PcListingCase) -> None:
    fetch = pc_adapter.fetch(case.url)

    assert fetch.price == case.price
    assert fetch.sku == case.variant_sku
    assert fetch.in_stock is case.in_stock
    assert fetch.source == "petcircle-jsonld-rsc"

    base = Unit.from_id(case.base_unit)
    pack = Pack.parse(fetch.pack_text or fetch.title, base)
    assert pack.size == pytest.approx(case.pack_size)
    assert pack.unit_price_at(fetch.price) == pytest.approx(case.unit_price, abs=0.01)

    assert isinstance(fetch.offers[0], BuyOnceOffer)
    subs = [o for o in fetch.offers if isinstance(o, SubscriptionOffer)]
    assert len(subs) == 1
    assert subs[0].price == case.subscription_price
    assert subs[0].cadence_weeks == case.subscription_weeks
    assert len(fetch.offers) == 2


@pytest.mark.vcr
@pytest.mark.parametrize("case", MW_LISTING_CASES, ids=lambda c: c.slug)
def test_mw_fetch_listing(mw_adapter: MypetwarehouseAdapter, case: MwListingCase) -> None:
    fetch = mw_adapter.fetch(case.url)

    assert fetch.price == case.price
    assert fetch.in_stock is case.in_stock
    assert fetch.source == "mypetwarehouse-peto-graphql"
    assert len(fetch.offers) == 1
    assert isinstance(fetch.offers[0], BuyOnceOffer)

    base = Unit.from_id(case.base_unit)
    pack = Pack.parse(fetch.pack_text or fetch.title, base)
    assert pack.size == pytest.approx(case.pack_size)
    assert pack.unit_price_at(fetch.price) == pytest.approx(case.unit_price, abs=0.01)


@pytest.mark.vcr
@pytest.mark.parametrize("case", SD_LISTING_CASES, ids=lambda c: c.slug)
def test_sd_fetch_listing(sd_adapter: PetshopdirectAdapter, case: SdListingCase) -> None:
    fetch = sd_adapter.fetch(case.url)

    assert fetch.price == case.price
    assert fetch.sku == case.variant_sku
    assert fetch.in_stock is case.in_stock
    assert fetch.source == "petshopdirect-neto-variations"
    assert len(fetch.offers) == 1
    assert isinstance(fetch.offers[0], BuyOnceOffer)

    base = Unit.from_id(case.base_unit)
    pack = Pack.parse(fetch.pack_text or fetch.title, base)
    assert pack.size == pytest.approx(case.pack_size)
    assert pack.unit_price_at(fetch.price) == pytest.approx(case.unit_price, abs=0.01)


@pytest.mark.vcr
@pytest.mark.parametrize("case", PB_LISTING_CASES, ids=lambda c: c.slug)
def test_pb_fetch_listing(pb_adapter: PetbarnAdapter, case: PbListingCase) -> None:
    fetch = pb_adapter.fetch(case.url)

    assert fetch.price == case.price
    assert fetch.sku == case.variant_sku
    assert fetch.in_stock is case.in_stock
    assert fetch.source == "petbarn-json-ld"
    assert len(fetch.offers) == 1
    assert isinstance(fetch.offers[0], BuyOnceOffer)

    base = Unit.from_id(case.base_unit)
    pack = Pack.parse(fetch.pack_text or fetch.title, base)
    assert pack.size == pytest.approx(case.pack_size)
    assert pack.unit_price_at(fetch.price) == pytest.approx(case.unit_price, abs=0.01)
