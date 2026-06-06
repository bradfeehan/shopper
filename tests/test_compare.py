import json
from datetime import UTC, datetime

from shop.compare import Report
from shop.config import Product
from shop.models import ListingResult, Observation
from shop.storage import save_result


def _obs(**kwargs) -> Observation:
    defaults = {
        "ref": "l_cheap",
        "retailer": "HB",
        "url": "https://example.com/cheap",
        "title": "Test 3kg",
        "canonical_id": "dry-test",
        "category": "dry",
        "price": 6.0,
        "in_stock": True,
        "pack_size": 3,
        "pack_unit": "kg",
        "unit_price": 2.0,
        "observed_at": datetime.now(UTC),
        "source": "test",
    }
    defaults.update(kwargs)
    return Observation(**defaults)


def test_section_warnings_single_option():
    obs = _obs()
    section = Report.Section(
        product_id="dry-test",
        name="Test",
        category="dry",
        deals=[Report.DealRow(1, obs, True)],
    )
    warnings = section.warnings
    assert any("only 1 pack option" in w.message for w in warnings)
    assert str(warnings[0]) == f"{warnings[0].product_id}: {warnings[0].message}"


def test_report_from_run(tmp_path, monkeypatch):
    run_id = "2026-test"
    monkeypatch.setattr("shop.storage._RUNS_DIR", tmp_path)
    monkeypatch.setattr(
        "shop.compare.load_products",
        lambda: [
            Product(id="dry-test", name="Test Dry", category="dry", base_unit="kg"),
            Product(id="wet-empty", name="Empty Wet", category="wet", base_unit="count"),
        ],
    )

    save_result(
        run_id,
        ListingResult(ref="l_cheap", ok=True, observation=_obs()),
    )
    save_result(
        run_id,
        ListingResult(
            ref="l_dear",
            ok=True,
            observation=_obs(
                ref="l_dear",
                url="https://example.com/dear",
                title="Test 1.5kg",
                price=12.0,
                pack_size=1.5,
                unit_price=8.0,
            ),
        ),
    )

    report = Report.from_run(run_id)

    assert report.run_id == run_id
    assert len(report.sections) == 2

    dry = next(s for s in report.sections if s.product_id == "dry-test")
    assert len(dry.deals) == 2
    assert dry.deals[0].rank == 1
    assert dry.deals[0].observation.ref == "l_cheap"
    assert dry.deals[0].best
    assert dry.deals[1].observation.ref == "l_dear"
    assert not dry.deals[1].best

    wet = next(s for s in report.sections if s.product_id == "wet-empty")
    assert not wet.deals
    assert any("no options fetched" in w.message for w in wet.warnings)

    assert any("only 1 retailer" in w.message for w in report.warnings)

    text = report.format_text()
    assert "=== Test Dry (dry) ===" in text
    assert "=== Empty Wet (wet) ===" in text
    assert "(no successful fetches)" in text


def test_report_format_json(tmp_path, monkeypatch):
    run_id = "2026-test"
    monkeypatch.setattr("shop.storage._RUNS_DIR", tmp_path)
    monkeypatch.setattr(
        "shop.compare.load_products",
        lambda: [
            Product(id="dry-test", name="Test Dry", category="dry", base_unit="kg"),
            Product(id="wet-empty", name="Empty Wet", category="wet", base_unit="count"),
        ],
    )

    save_result(
        run_id,
        ListingResult(ref="l_cheap", ok=True, observation=_obs()),
    )
    save_result(
        run_id,
        ListingResult(
            ref="l_dear",
            ok=True,
            observation=_obs(
                ref="l_dear",
                url="https://example.com/dear",
                title="Test 1.5kg",
                price=12.0,
                pack_size=1.5,
                unit_price=8.0,
            ),
        ),
    )

    report = Report.from_run(run_id)
    payload = json.loads(report.format_json())

    assert payload["run_id"] == run_id
    assert {s["product_id"] for s in payload["sections"]} == {"dry-test", "wet-empty"}

    dry = next(s for s in payload["sections"] if s["product_id"] == "dry-test")
    assert dry["name"] == "Test Dry"
    assert dry["category"] == "dry"
    assert len(dry["deals"]) == 2
    assert dry["deals"][0]["rank"] == 1
    assert dry["deals"][0]["best"] is True
    assert dry["deals"][0]["observation"]["ref"] == "l_cheap"
    assert dry["deals"][1]["rank"] == 2
    assert dry["deals"][1]["best"] is False

    wet = next(s for s in payload["sections"] if s["product_id"] == "wet-empty")
    assert wet["deals"] == []
    assert any(w["product_id"] == "wet-empty" for w in payload["warnings"])
    assert any("only 1 retailer" in w["message"] for w in payload["warnings"])
