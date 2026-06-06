from datetime import UTC, datetime

import pytest

from shop.models import Observation
from shop.unit import COUNT, KG, LITRE, Pack, Unit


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


def test_unit_singletons():
    assert Unit.from_id("kg") is KG
    assert Unit.from_id("L") is LITRE
    assert Unit.from_id("count") is COUNT


@pytest.mark.parametrize(
    ("unit", "size", "expected"),
    [
        (LITRE, 30, "30L"),
        (KG, 3, "3.0kg"),
        (KG, 1.5, "1.5kg"),
        (COUNT, 12, "12pk"),
    ],
)
def test_format_size(unit: Unit, size: float, expected: str) -> None:
    assert unit.format_size(size) == expected


def test_pack_from_observation():
    pack = Pack.from_observation(_obs())
    assert pack is not None
    assert pack.size == 30
    assert pack.unit is LITRE
    assert pack.format() == "30L"


def test_pack_from_observation_missing():
    assert Pack.from_observation(_obs(pack_size=None, pack_unit=None)) is None


@pytest.mark.parametrize(
    ("text", "base", "expected_size", "expected_unit"),
    [
        ("Royal Canin Indoor 2 x 4kg", KG, 8.0, KG),
        ("4kg bag", "kg", 4.0, KG),
        ("500g", "kg", 0.5, KG),
        ("4 x 500g", "kg", 2.0, KG),
        ("250ml", "L", 0.25, LITRE),
        ("24 x 85g", "count", 24.0, COUNT),
        ("PetSafe ScoopFree 2-pack", COUNT, 2.0, COUNT),
        ("8L", LITRE, 8.0, LITRE),
        ("Royal Canin Wet Food Pouch 85g", "count", 1.0, COUNT),
        ("Royal Canin Wet Food Pouch 85g x12", "count", 12.0, COUNT),
        ("", KG, 1.0, KG),
        ("no pack info here", "L", 1.0, LITRE),
    ],
)
def test_parse(
    text: str,
    base: Unit | str,
    expected_size: float,
    expected_unit: Unit,
) -> None:
    pack = Pack.parse(text, base)
    assert pack.size == expected_size
    assert pack.unit is expected_unit


def test_unit_price_at():
    pack = Pack(2.0, COUNT)
    assert pack.unit_price_at(109.99) == 54.995


@pytest.mark.parametrize(
    ("pack", "price", "expected"),
    [
        (Pack(1, COUNT), 2.55, "$2.55/ea"),
        (Pack(12, COUNT), 2.33, "$2.33/ea"),
        (Pack(30, LITRE), 1.07, "$1.07/L"),
        (Pack(3, KG), 18.98, "$18.98/kg"),
    ],
)
def test_format_unit_price(pack: Pack, price: float, expected: str) -> None:
    assert pack.format_unit_price(price) == expected
