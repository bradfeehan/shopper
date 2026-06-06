import re
from datetime import UTC, datetime

from shop.display import DisplayRow
from shop.models import Observation
from shop.offers import BuyOnceOffer, SubscriptionOffer


def _obs(**kwargs) -> Observation:
    defaults = {
        "ref": "l_HB_test",
        "retailer": "HB",
        "url": "https://example.com",
        "title": "Test",
        "canonical_id": "test",
        "category": "litter",
        "price": 31.99,
        "in_stock": True,
        "pack_size": 30,
        "pack_unit": "L",
        "unit_price": 1.07,
        "observed_at": datetime.now(UTC),
        "source": "test",
    }
    defaults.update(kwargs)
    return Observation(**defaults)


def _rows(*observations: Observation) -> list[DisplayRow]:
    return [DisplayRow(obs, rank=i) for i, obs in enumerate(observations, 1)]


def test_skip_placeholder_weight():
    assert DisplayRow(_obs(weight_grams=999000)).weight == ""
    assert DisplayRow(_obs(weight_grams=2030)).weight == "2.03kg"


def test_subscription_retailer_label_and_deal_price():
    obs = _obs(
        ref="l_PS_litter",
        retailer="PS",
        price=31.99,
        pack_size=30,
        pack_unit="L",
        unit_price=31.99 / 30,
        offers=(
            BuyOnceOffer(price=31.99),
            SubscriptionOffer(price=28.79, cadence_weeks=2),
            SubscriptionOffer(price=28.79, cadence_weeks=16),
        ),
    )
    row = DisplayRow(
        observation=obs,
        rank=1,
        marker=" *",
        offer_kind="subscription",
        price=28.79,
        unit_price=28.79 / 30,
        cadence_weeks=(2, 16),
    )
    line = row.format()

    assert "PS sub 2-16wk" in line
    assert "$28.79" in line
    assert "$31.99" not in line


def test_aligned_decimal_columns():
    rows = _rows(
        _obs(price=2.55, unit_price=2.55, pack_size=1, pack_unit="count", ref="l_a"),
        _obs(price=27.99, unit_price=2.33, pack_size=12, pack_unit="count", ref="l_b"),
        _obs(price=93.99, unit_price=31.33, pack_size=3, pack_unit="kg", ref="l_c"),
    )
    widths = DisplayRow.Widths.for_rows(rows)
    lines = [row.format(widths) for row in rows]

    # pack price: first $NN.NN after the pack column
    price_dots = []
    for line in lines:
        m = re.search(r"\$\d+\.\d{2}", line)
        if m:
            price_dots.append(m.start() + m.group().index("."))
    assert len(set(price_dots)) == 1
