from datetime import UTC, datetime

from shop.models import Fetch, Listing, Observation


def test_from_listing_and_fetch():
    listing = Listing(
        ref="l_HB_test",
        retailer="HB",
        url="https://example.com/3kg",
        canonical_id="dry-test",
        category="dry",
    )
    fetch = Fetch(
        retailer="HB",
        url="https://example.com/3kg",
        sku="SKU-1",
        title="Royal Canin Indoor 3kg",
        price=6.0,
        currency="AUD",
        in_stock=True,
        on_special=True,
        was_price=7.5,
        weight_grams=3000,
        pack_text="3kg",
        source="test-adapter",
    )

    obs = Observation.from_listing_and_fetch(listing, fetch, 3.0, "kg", 2.0)

    assert obs.ref == listing.ref
    assert obs.retailer == fetch.retailer
    assert obs.url == fetch.url
    assert obs.sku == fetch.sku
    assert obs.title == fetch.title
    assert obs.canonical_id == listing.canonical_id
    assert obs.category == listing.category
    assert obs.price == fetch.price
    assert obs.currency == fetch.currency
    assert obs.in_stock is fetch.in_stock
    assert obs.on_special is fetch.on_special
    assert obs.was_price == fetch.was_price
    assert obs.pack_size == 3.0
    assert obs.pack_unit == "kg"
    assert obs.unit_price == 2.0
    assert obs.weight_grams == fetch.weight_grams
    assert obs.source == fetch.source
    assert obs.observed_at.tzinfo is UTC
    assert isinstance(obs.observed_at, datetime)
