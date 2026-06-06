import re
from datetime import UTC, datetime

import pytest

from shop.display import (
    DisplayRow,
    deal_row_style,
    intro_footnotes,
    pack_qty_meter,
    pack_qty_tier,
    price_bar_fill_count,
    stock_visual,
    unit_price_bar,
    unit_price_bounds,
)
from shop.models import Observation
from shop.offers import BuyOnceOffer, SubscriptionOffer
from shop.unit import COUNT, KG, LITRE, Pack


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


def test_offer_label_blank_for_once() -> None:
    row = DisplayRow(_obs(), offer_kind="once")
    assert row.offer_label == ""


def test_intro_offer_label_is_short() -> None:
    condition = "Up to 20% off first 3 orders, max $50/order*"
    row = DisplayRow(
        observation=_obs(retailer="PC"),
        rank=1,
        best=True,
        offer_kind="intro",
        price=101.59,
        unit_price=16.93,
        cadence_weeks=(8, 8),
        offer_condition=condition,
    )
    assert row.offer_label == "intro"
    assert "intro" in row.format()
    assert condition not in row.format()


def test_deal_row_style() -> None:
    once = DisplayRow(_obs(), offer_kind="once", best=True)
    sub = DisplayRow(_obs(), offer_kind="subscription", best=True)
    intro = DisplayRow(
        _obs(),
        offer_kind="intro",
        best=True,
        offer_condition="first 3 orders",
    )
    assert deal_row_style(once) == "bold"
    assert deal_row_style(sub) == "bold"
    assert deal_row_style(intro) == "dim"


def test_intro_footnotes() -> None:
    condition = "Up to 20% off first 3 orders, max $50/order*"
    row = DisplayRow(
        observation=_obs(retailer="PC"),
        offer_kind="intro",
        offer_condition=condition,
    )
    assert intro_footnotes([row]) == (f"PC intro: {condition}",)


def test_subscription_offer_label_and_deal_price():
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
        best=True,
        offer_kind="subscription",
        price=28.79,
        unit_price=28.79 / 30,
        cadence_weeks=(2, 16),
    )
    line = row.format()

    assert "PS" in line
    assert "sub 2-16wk" in line
    assert "$28.79" in line
    assert "$31.99" not in line


@pytest.mark.parametrize(
    ("size", "unit", "expected"),
    [
        (10, "L", 1),
        (15, "L", 2),
        (24, "L", 3),
        (30, "L", 4),
        (5, "L", 1),
        (11, "L", 2),
        (20, "L", 3),
        (50, "L", 4),
        (1.5, "kg", 1),
        (3, "kg", 2),
        (4, "kg", 3),
        (10, "kg", 4),
        (0.5, "kg", 1),
        (2, "kg", 2),
        (7, "kg", 4),
        (1, "count", 0),
        (12, "count", 1),
        (24, "count", 2),
        (36, "count", 3),
        (48, "count", 4),
        (6, "count", 1),
        (60, "count", 4),
    ],
)
def test_pack_qty_tier(size: float, unit: str, expected: int) -> None:
    assert pack_qty_tier(size, unit) == expected  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("pack", "expected"),
    [
        (Pack(10, LITRE), "📦"),
        (Pack(30, LITRE), "📦📦📦📦"),
        (Pack(1.5, KG), "📦"),
        (Pack(10, KG), "📦📦📦📦"),
        (Pack(1, COUNT), ""),
        (Pack(12, COUNT), "📦"),
        (Pack(48, COUNT), "📦📦📦📦"),
        (None, ""),
    ],
)
def test_pack_qty_meter(pack: Pack | None, expected: str) -> None:
    assert pack_qty_meter(pack) == expected


@pytest.mark.parametrize(
    ("in_stock", "expected"),
    [(True, "[green]✓[/]"), (False, "[red]✗[/]")],
)
def test_stock_visual(in_stock: bool, expected: str) -> None:
    assert stock_visual(in_stock) == expected


@pytest.mark.parametrize(
    ("price", "min_price", "max_price", "width", "expected"),
    [
        (27.99, 27.99, 31.95, 8, 0),
        (31.95, 27.99, 31.95, 8, 8),
        (29.97, 27.99, 31.95, 8, 4),
        (2.55, 2.55, 27.99, 8, 0),
        (27.99, 2.55, 27.99, 8, 8),
        (50.0, 50.0, 50.0, 8, 8),
        (15.0, 10.0, 20.0, 4, 2),
    ],
)
def test_price_bar_fill_count(
    price: float,
    min_price: float,
    max_price: float,
    width: int,
    expected: int,
) -> None:
    assert (
        price_bar_fill_count(price, min_price, max_price, width=width) == expected
    )


def test_summary_bar_uses_full_section_range() -> None:
    """Top-N summary bars must match full-table scale, not rescale to the subset."""
    full = [
        DisplayRow(_obs(unit_price=18.98, pack_size=3, pack_unit="kg"), rank=1),
        DisplayRow(_obs(unit_price=22.33, pack_size=3, pack_unit="kg"), rank=2),
        DisplayRow(_obs(unit_price=25.70, pack_size=3, pack_unit="kg"), rank=3),
        DisplayRow(_obs(unit_price=38.66, pack_size=1.5, pack_unit="kg"), rank=13),
    ]
    top3 = full[:3]
    section_range = unit_price_bounds(full)
    assert section_range is not None
    top3_only_range = unit_price_bounds(top3)
    assert top3_only_range is not None

    full_fill = price_bar_fill_count(25.70, *section_range, width=8)
    top3_fill = price_bar_fill_count(25.70, *top3_only_range, width=8)
    assert full_fill < top3_fill
    assert full_fill == 3


@pytest.mark.parametrize(
    ("unit_price", "min_unit", "max_unit", "fill"),
    [
        (2.33, 2.33, 2.66, 0),
        (2.66, 2.33, 2.66, 8),
        (18.98, 18.98, 22.33, 0),
        (22.33, 18.98, 22.33, 8),
    ],
)
def test_unit_price_bar_fill_and_markup(
    unit_price: float,
    min_unit: float,
    max_unit: float,
    fill: int,
) -> None:
    cell = unit_price_bar(unit_price, min_unit, max_unit, width=8)
    assert cell.count("█") == fill
    assert "on #1d4ed8" in cell
    assert "$" not in cell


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
