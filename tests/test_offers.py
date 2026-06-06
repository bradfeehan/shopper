import json

import pytest
from pydantic import TypeAdapter

from shop.offers import BuyOnceOffer, Offer, SubscriptionOffer, default_offers


def test_discriminated_union_round_trip():
    adapter = TypeAdapter(Offer)
    buy = adapter.validate_python({"kind": "buy_once", "price": 31.99})
    sub = adapter.validate_python(
        {
            "kind": "subscription",
            "price": 28.79,
            "cadence_weeks": 4,
            "plan_id": "gid://shopify/SellingPlan/1",
            "name": "Delivery every 4 Weeks",
        }
    )
    assert isinstance(buy, BuyOnceOffer)
    assert isinstance(sub, SubscriptionOffer)
    assert sub.cadence_weeks == 4
    assert json.loads(adapter.dump_json(buy)) == {"kind": "buy_once", "price": 31.99}


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Delivery every 4 Weeks", 4),
        ("Delivery every 12 Weeks", 12),
        ("not a plan", None),
    ],
)
def test_cadence_weeks_from_name(name: str, expected: int | None) -> None:
    assert SubscriptionOffer.cadence_weeks_from_name(name) == expected


def test_subscription_offers_from_selling_plans():
    plans = [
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
    subs = SubscriptionOffer.from_selling_plans(31.99, plans)
    assert len(subs) == 2
    assert all(isinstance(o, SubscriptionOffer) for o in subs)
    assert subs[0].price == 28.79
    assert subs[0].cadence_weeks == 4
    assert subs[1].cadence_weeks == 12


def test_default_offers_is_buy_once_only():
    offers = default_offers(10.0)
    assert len(offers) == 1
    assert offers[0] == BuyOnceOffer.from_price(10.0)
