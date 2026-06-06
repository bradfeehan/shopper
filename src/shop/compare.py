"""Comparison report model and formatters."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Protocol

from shop.config import load_products
from shop.console import out_console
from shop.display import (
    DisplayRow,
    deals_table,
    intro_footnotes,
    render_intro_footnotes,
    render_warnings,
    unit_price_bounds,
)
from shop.models import Observation
from shop.offers import IntroOffer, SubscriptionOffer
from shop.storage import Observations
from shop.types import Category, OfferFilter, OfferKind
from shop.unit import Pack

_NO_UNIT_PRICE = 1e9


def _display_row(deal: Report.DealRow) -> DisplayRow:
    return DisplayRow(
        observation=deal.observation,
        rank=deal.rank,
        best=deal.best,
        offer_kind=deal.offer_kind,
        price=deal.price,
        unit_price=deal.unit_price,
        cadence_weeks=deal.cadence_weeks,
        offer_condition=deal.offer_condition,
    )


def _deal_rank_key(deal: Report.DealRow) -> tuple[bool, float]:
    return (not deal.observation.in_stock, deal.unit_price or _NO_UNIT_PRICE)


def expand_deals(obs: Observation) -> list[Report.DealRow]:
    """Turn one observation into once and collapsed subscription deal rows."""
    deals: list[Report.DealRow] = [
        Report.DealRow(
            rank=0,
            observation=obs,
            offer_kind="once",
            price=obs.price,
            unit_price=obs.unit_price,
        )
    ]

    pack = Pack.from_observation(obs)

    for intro in (o for o in obs.offers if isinstance(o, IntroOffer)):
        unit_price = pack.unit_price_at(intro.price) if pack else None
        deals.append(
            Report.DealRow(
                rank=0,
                observation=obs,
                offer_kind="intro",
                price=intro.price,
                unit_price=unit_price,
                cadence_weeks=(intro.cadence_weeks, intro.cadence_weeks),
                offer_condition=intro.condition,
            )
        )

    subs = [o for o in obs.offers if isinstance(o, SubscriptionOffer)]
    if subs:
        by_price: dict[float, list[SubscriptionOffer]] = {}
        for sub in subs:
            by_price.setdefault(sub.price, []).append(sub)

        for price in sorted(by_price):
            group = by_price[price]
            weeks = [s.cadence_weeks for s in group]
            unit_price = pack.unit_price_at(price) if pack else None
            deals.append(
                Report.DealRow(
                    rank=0,
                    observation=obs,
                    offer_kind="subscription",
                    price=price,
                    unit_price=unit_price,
                    cadence_weeks=(min(weeks), max(weeks)),
                )
            )

    return deals


@dataclass(frozen=True)
class Report:
    @dataclass(frozen=True)
    class Warning:
        product_id: str
        message: str

        def __str__(self) -> str:
            return f"{self.product_id}: {self.message}"

    @dataclass(frozen=True)
    class DealRow:
        rank: int
        observation: Observation
        offer_kind: OfferKind
        price: float
        unit_price: float | None
        cadence_weeks: tuple[int, int] | None = None
        offer_condition: str | None = None
        best: bool = False

    @dataclass(frozen=True)
    class Section:
        product_id: str
        name: str
        category: Category
        deals: list[Report.DealRow] = field(default_factory=list)

        @property
        def warnings(self) -> tuple[Report.Warning, ...]:
            out: list[Report.Warning] = []
            if not self.deals:
                out.append(Report.Warning(self.product_id, "no options fetched"))
                return tuple(out)
            refs = {d.observation.ref for d in self.deals}
            if len(refs) == 1:
                out.append(
                    Report.Warning(
                        self.product_id,
                        "only 1 pack option checked — suspicious, validate manually",
                    )
                )
            retailers = {d.observation.retailer for d in self.deals}
            if len(retailers) == 1:
                retailer = next(iter(retailers))
                out.append(
                    Report.Warning(self.product_id, f"only 1 retailer ({retailer}) — add more")
                )
            return tuple(out)

    run_id: str
    sections: list[Report.Section] = field(default_factory=list)

    @classmethod
    def from_run(cls, run_id: str, *, offers: OfferFilter = "all") -> Report:
        products = {p.id: p for p in load_products()}
        by_product = Observations.from_run(run_id).by_canonical_id()

        sections: list[Report.Section] = []
        for product_id, product in products.items():
            candidates: list[Report.DealRow] = []
            for obs in by_product.get(product_id, Observations()).items:
                candidates.extend(expand_deals(obs))

            if offers != "all":
                candidates = [d for d in candidates if d.offer_kind == offers]

            ranked = sorted(candidates, key=_deal_rank_key)
            best_rank = next(
                (
                    i
                    for i, d in enumerate(ranked, 1)
                    if d.observation.in_stock and d.offer_kind != "intro"
                ),
                None,
            )
            deals = [
                Report.DealRow(
                    rank=i,
                    observation=d.observation,
                    offer_kind=d.offer_kind,
                    price=d.price,
                    unit_price=d.unit_price,
                    cadence_weeks=d.cadence_weeks,
                    offer_condition=d.offer_condition,
                    best=i == best_rank,
                )
                for i, d in enumerate(ranked, 1)
            ]
            sections.append(
                Report.Section(
                    product_id=product_id,
                    name=product.name,
                    category=product.category,
                    deals=deals,
                )
            )

        return cls(run_id=run_id, sections=sections)

    @property
    def warnings(self) -> tuple[Report.Warning, ...]:
        return tuple(w for section in self.sections for w in section.warnings)

    def format_text(self, formatter: Formatter | None = None) -> str:
        fmt = formatter or TextFormatter()
        return fmt.format(self)

    def format_json(self) -> str:
        payload = {
            "run_id": self.run_id,
            "sections": [
                {
                    "product_id": s.product_id,
                    "name": s.name,
                    "category": s.category,
                    "deals": [
                        {
                            "rank": d.rank,
                            "best": d.best,
                            "offer_kind": d.offer_kind,
                            "price": d.price,
                            "unit_price": d.unit_price,
                            "cadence_weeks": list(d.cadence_weeks)
                            if d.cadence_weeks
                            else None,
                            "offer_condition": d.offer_condition,
                            "observation": d.observation.model_dump(mode="json"),
                        }
                        for d in s.deals
                    ],
                }
                for s in self.sections
            ],
            "warnings": [
                {"product_id": w.product_id, "message": w.message} for w in self.warnings
            ],
        }
        return json.dumps(payload, indent=2, default=str)


class Formatter(Protocol):
    def format(self, report: Report) -> str: ...


_SUMMARY_MAX_PRODUCTS = 5
_SUMMARY_MAX_DEALS = 3


def _section_title(section: Report.Section, *, max_deals: int | None = None) -> str:
    base = f"=== {section.name} ({section.category})"
    total = len(section.deals)
    if max_deals is not None and total > max_deals:
        base += f" (top {max_deals} of {total})"
    return f"{base} ==="


@dataclass
class TextFormatter:
    """Full aligned text for terminal / agent consumption."""

    def format(self, report: Report) -> str:
        lines: list[str] = []
        for section in report.sections:
            lines.append(_section_title(section))
            if not section.deals:
                lines.append("  (no successful fetches)")
                lines.append("")
                continue
            rows = [_display_row(d) for d in section.deals]
            widths = DisplayRow.Widths.for_rows(rows)
            lines.extend(row.format(widths) for row in rows)
            for note in intro_footnotes(rows):
                lines.append(f"  {note}")
            lines.append("")
        return "\n".join(lines).rstrip()


@dataclass
class SummaryTextFormatter:
    """Truncated post-run summary: top deals per product, limited product count."""

    max_products: int = _SUMMARY_MAX_PRODUCTS
    max_deals: int = _SUMMARY_MAX_DEALS

    def format(self, report: Report) -> str:
        lines: list[str] = []
        with_deals = [s for s in report.sections if s.deals]
        without_deals = [s for s in report.sections if not s.deals]
        ordered = with_deals + without_deals
        shown = ordered[: self.max_products]
        omitted_products = len(ordered) - len(shown)

        for section in shown:
            lines.append(_section_title(section, max_deals=self.max_deals))
            if not section.deals:
                lines.append("  (no successful fetches)")
                lines.append("")
                continue
            deals = section.deals[: self.max_deals]
            rows = [_display_row(d) for d in deals]
            widths = DisplayRow.Widths.for_rows(rows)
            lines.extend(row.format(widths) for row in rows)
            for note in intro_footnotes(rows):
                lines.append(f"  {note}")
            lines.append("")

        if omitted_products:
            noun = "product" if omitted_products == 1 else "products"
            lines.append(f"... {omitted_products} more {noun}")

        return "\n".join(lines).rstrip()


def _section_table_title(section: Report.Section, *, max_deals: int | None = None) -> str:
    title = f"{section.name} ({section.category})"
    total = len(section.deals)
    if max_deals is not None and total > max_deals:
        title += f" — top {max_deals} of {total}"
    return title


@dataclass
class RichFormatter:
    """Full comparison report as Rich tables."""

    def render(self, report: Report) -> None:
        for section in report.sections:
            if not section.deals:
                out_console.print(
                    f"[bold]{section.name} ({section.category})[/] — no successful fetches"
                )
                out_console.print()
                continue
            rows = [_display_row(d) for d in section.deals]
            out_console.print(
                deals_table(rows, title=_section_table_title(section)),
            )
            render_intro_footnotes(intro_footnotes(rows))
        if report.warnings:
            render_warnings(report.warnings)


@dataclass
class SummaryRichFormatter:
    """Truncated post-run summary as Rich tables."""

    max_products: int = _SUMMARY_MAX_PRODUCTS
    max_deals: int = _SUMMARY_MAX_DEALS

    def render(self, report: Report) -> None:
        with_deals = [s for s in report.sections if s.deals]
        without_deals = [s for s in report.sections if not s.deals]
        ordered = with_deals + without_deals
        shown = ordered[: self.max_products]
        omitted_products = len(ordered) - len(shown)

        for section in shown:
            if not section.deals:
                out_console.print(
                    f"[bold]{section.name} ({section.category})[/] — no successful fetches"
                )
                out_console.print()
                continue
            all_rows = [_display_row(d) for d in section.deals]
            deals = section.deals[: self.max_deals]
            rows = [_display_row(d) for d in deals]
            bar_range = unit_price_bounds(all_rows)
            out_console.print(
                deals_table(
                    rows,
                    title=_section_table_title(section, max_deals=self.max_deals),
                    unit_price_range=bar_range,
                ),
            )
            render_intro_footnotes(intro_footnotes(rows))

        if omitted_products:
            noun = "product" if omitted_products == 1 else "products"
            out_console.print(f"[dim]... {omitted_products} more {noun}[/]")
