"""Pet Circle RSC price parsing."""

from __future__ import annotations

from shop.adapters.petcircle import _offers, _parse_rsc_block, _RscVariant
from shop.offers import IntroOffer


def test_parse_rsc_block_ad_incentive_price_flat() -> None:
    block = (
        '{"adIncentiveOfferBadge":{"badgeLabel":"Auto Delivery Offer",'
        '"summary":"Up to 20% off first 3 orders, max $50/order*"},'
        '"adIncentivePrice":10159,"adPrice":12064,'
        '"currentPrice":{"value":{"centAmount":12699}},'
        '"wasPrice":{"value":{"centAmount":12699}},'
        '"auto-delivery-frequency":8,"weight":6.0,'
        '"displayValue":"2 x 3kg","auto-delivery-eligible":true}'
    )
    variant = _parse_rsc_block(block)
    assert variant.ad_incentive_price == 101.59
    assert variant.ad_price == 120.64
    assert variant.price == 126.99
    assert variant.ad_incentive_condition == "Up to 20% off first 3 orders, max $50/order*"


def test_offers_include_ad_incentive_intro() -> None:
    condition = "Up to 20% off first 3 orders, max $50/order*"
    rsc = _RscVariant(
        price=126.99,
        ad_price=120.64,
        ad_incentive_price=101.59,
        ad_incentive_condition=condition,
        cadence_weeks=8,
    )
    offers = _offers(126.99, rsc)
    assert len(offers) == 3
    assert offers[0].price == 126.99
    assert offers[1].price == 120.64
    assert isinstance(offers[2], IntroOffer)
    assert offers[2].price == 101.59
    assert offers[2].condition == condition
