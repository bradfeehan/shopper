import json
from datetime import UTC, datetime

import pytest

from shop.compare import Report, SummaryTextFormatter, expand_deals
from shop.config import Product
from shop.models import ListingResult, Observation
from shop.offers import BuyOnceOffer, IntroOffer, SubscriptionOffer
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


def _deal(
    rank: int,
    obs: Observation,
    *,
    best: bool = False,
    offer_kind: str = "once",
    price: float | None = None,
    unit_price: float | None = None,
    cadence_weeks: tuple[int, int] | None = None,
) -> Report.DealRow:
    return Report.DealRow(
        rank=rank,
        observation=obs,
        offer_kind=offer_kind,
        price=price if price is not None else obs.price,
        unit_price=unit_price if unit_price is not None else obs.unit_price,
        cadence_weeks=cadence_weeks,
        best=best,
    )


def _ps_litter_obs() -> Observation:
    subs = tuple(
        SubscriptionOffer(price=28.79, cadence_weeks=w, name=f"Delivery every {w} Weeks")
        for w in (2, 3, 4, 5, 6, 7, 8, 12, 16)
    )
    return _obs(
        ref="l_PS_litter",
        retailer="PS",
        url="https://www.petstock.com.au/products/litter",
        title="Breeder's Choice 30L",
        canonical_id="litter-test",
        category="litter",
        price=31.99,
        pack_size=30,
        pack_unit="L",
        unit_price=31.99 / 30,
        offers=(BuyOnceOffer(price=31.99), *subs),
    )


def test_section_warnings_single_option():
    obs = _obs()
    section = Report.Section(
        product_id="dry-test",
        name="Test",
        category="dry",
        deals=[_deal(1, obs, best=True)],
    )
    warnings = section.warnings
    assert any("only 1 pack option" in w.message for w in warnings)
    assert str(warnings[0]) == f"{warnings[0].product_id}: {warnings[0].message}"


def test_expand_deals_includes_intro_offer() -> None:
    condition = "Up to 20% off first 3 orders, max $50/order*"
    obs = _obs(
        ref="l_PC_hills",
        retailer="PC",
        price=126.99,
        pack_size=6,
        pack_unit="kg",
        unit_price=126.99 / 6,
        offers=(
            BuyOnceOffer(price=126.99),
            SubscriptionOffer(price=120.64, cadence_weeks=8),
            IntroOffer(price=101.59, cadence_weeks=8, condition=condition),
        ),
    )
    deals = expand_deals(obs)
    assert len(deals) == 3
    assert deals[0].offer_kind == "once"
    intro = next(d for d in deals if d.offer_kind == "intro")
    assert intro.price == 101.59
    assert intro.unit_price == pytest.approx(16.9317, rel=1e-4)
    assert intro.offer_condition == condition


def test_intro_ranks_above_subscription(tmp_path, monkeypatch) -> None:
    run_id = "2026-intro"
    monkeypatch.setattr("shop.storage._RUNS_DIR", tmp_path)
    monkeypatch.setattr(
        "shop.compare.load_products",
        lambda: [
            Product(id="dry-test", name="Hills", category="dry", base_unit="kg"),
        ],
    )
    save_result(
        run_id,
        ListingResult(
            ref="l_PC_hills",
            ok=True,
            observation=_obs(
                ref="l_PC_hills",
                retailer="PC",
                price=126.99,
                pack_size=6,
                pack_unit="kg",
                unit_price=126.99 / 6,
                offers=(
                    BuyOnceOffer(price=126.99),
                    SubscriptionOffer(price=120.64, cadence_weeks=8),
                    IntroOffer(
                        price=101.59,
                        cadence_weeks=8,
                        condition="Up to 20% off first 3 orders, max $50/order*",
                    ),
                ),
            ),
        ),
    )

    report = Report.from_run(run_id, offers="all")
    deals = report.sections[0].deals

    assert len(deals) == 3
    assert deals[0].offer_kind == "intro"
    assert not deals[0].best
    assert deals[1].offer_kind == "subscription"
    assert deals[1].best
    assert deals[2].offer_kind == "once"


def test_expand_deals_collapses_subscription_cadences():
    deals = expand_deals(_ps_litter_obs())
    assert len(deals) == 2
    assert deals[0].offer_kind == "once"
    assert deals[1].offer_kind == "subscription"
    assert deals[1].price == 28.79
    assert deals[1].cadence_weeks == (2, 16)


def test_subscription_ranks_above_once(tmp_path, monkeypatch):
    run_id = "2026-sub"
    monkeypatch.setattr("shop.storage._RUNS_DIR", tmp_path)
    monkeypatch.setattr(
        "shop.compare.load_products",
        lambda: [
            Product(id="litter-test", name="Litter", category="litter", base_unit="L"),
        ],
    )
    save_result(
        run_id,
        ListingResult(ref="l_PS_litter", ok=True, observation=_ps_litter_obs()),
    )

    report = Report.from_run(run_id, offers="all")
    deals = report.sections[0].deals

    assert len(deals) == 2
    assert deals[0].offer_kind == "subscription"
    assert deals[0].best
    assert deals[1].offer_kind == "once"


def test_offers_filter_once(tmp_path, monkeypatch):
    run_id = "2026-filter"
    monkeypatch.setattr("shop.storage._RUNS_DIR", tmp_path)
    monkeypatch.setattr(
        "shop.compare.load_products",
        lambda: [
            Product(id="litter-test", name="Litter", category="litter", base_unit="L"),
        ],
    )
    save_result(
        run_id,
        ListingResult(ref="l_PS_litter", ok=True, observation=_ps_litter_obs()),
    )

    report = Report.from_run(run_id, offers="once")
    deals = report.sections[0].deals

    assert len(deals) == 1
    assert deals[0].offer_kind == "once"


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
    assert dry["deals"][0]["offer_kind"] == "once"
    assert dry["deals"][0]["observation"]["ref"] == "l_cheap"
    assert dry["deals"][1]["rank"] == 2
    assert dry["deals"][1]["best"] is False

    wet = next(s for s in payload["sections"] if s["product_id"] == "wet-empty")
    assert wet["deals"] == []
    assert any(w["product_id"] == "wet-empty" for w in payload["warnings"])
    assert any("only 1 retailer" in w["message"] for w in payload["warnings"])


def test_summary_text_formatter_limits_deals_and_products(tmp_path, monkeypatch):
    run_id = "2026-summary"
    monkeypatch.setattr("shop.storage._RUNS_DIR", tmp_path)
    products = [
        Product(id=f"product-{i}", name=f"Product {i}", category="dry", base_unit="kg")
        for i in range(6)
    ]
    monkeypatch.setattr("shop.compare.load_products", lambda: products)

    for i in range(6):
        for j in range(5):
            save_result(
                run_id,
                ListingResult(
                    ref=f"l_HB_p{i}_v{j}",
                    ok=True,
                    observation=_obs(
                        ref=f"l_HB_p{i}_v{j}",
                        canonical_id=f"product-{i}",
                        title=f"Pack {j}",
                        price=10.0 + j,
                        unit_price=2.0 + j,
                    ),
                ),
            )

    report = Report.from_run(run_id)
    text = report.format_text(SummaryTextFormatter())

    assert "=== Product 0 (dry) (top 3 of 5) ===" in text
    assert "#4" not in text
    assert "=== Product 4 (dry) (top 3 of 5) ===" in text
    assert "=== Product 5 (dry)" not in text
    assert "... 1 more product" in text
