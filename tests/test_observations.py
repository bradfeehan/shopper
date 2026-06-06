from datetime import UTC, datetime

from shop.models import Observation
from shop.storage import Observations


def _obs(**kwargs) -> Observation:
    defaults = {
        "ref": "l_test",
        "retailer": "HB",
        "url": "https://example.com",
        "title": "Test",
        "canonical_id": "test",
        "category": "dry",
        "price": 10.0,
        "in_stock": True,
        "pack_size": 1,
        "pack_unit": "kg",
        "unit_price": 10.0,
        "observed_at": datetime.now(UTC),
        "source": "test",
    }
    defaults.update(kwargs)
    return Observation(**defaults)


def test_ranked_prefers_in_stock_and_cheaper_unit_price():
    obs = Observations(
        (
            _obs(unit_price=5.0, in_stock=False),
            _obs(unit_price=3.0, in_stock=True, ref="l_cheap"),
            _obs(unit_price=2.0, in_stock=False, ref="l_oos"),
        )
    )
    ranked = list(obs.ranked())
    assert ranked[0].ref == "l_cheap"
    assert ranked[1].ref == "l_oos"
    assert ranked[2].ref == "l_test"


def test_by_canonical_id_groups():
    obs = Observations((_obs(canonical_id="a"), _obs(canonical_id="b", ref="l_b")))
    groups = obs.by_canonical_id()
    assert len(groups["a"]) == 1
    assert len(groups["b"]) == 1
