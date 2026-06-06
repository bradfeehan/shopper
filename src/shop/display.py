"""Concise formatting for observations."""

from __future__ import annotations

from dataclasses import dataclass

from rich.table import Table

from shop.models import Fetch, ListingResult, Observation
from shop.types import BaseUnit, OfferKind, RunStatus
from shop.unit import Pack

_MAX_PACK_QTY_TIER = 4

# Upper bounds per tier (inclusive) → tier 1..4. Count singles (≤1) → tier 0 (no meter).
_LITRE_BOUNDS = (10.0, 15.0, 24.0, 30.0)
_KG_BOUNDS = (1.5, 3.0, 4.0, 10.0)
_COUNT_BOUNDS = (12.0, 24.0, 36.0, 48.0)

_PACK_QTY_ICON = "📦"

# Shopify often stores 999000g as a placeholder for volume-based products.
_MAX_SANE_WEIGHT_GRAMS = 50_000


def _tier_from_upper_bounds(size: float, bounds: tuple[float, ...]) -> int:
    for index, bound in enumerate(bounds):
        if size <= bound:
            return index + 1
    return _MAX_PACK_QTY_TIER


def pack_qty_tier(size: float, unit: BaseUnit) -> int:
    """Map pack size to a 0-4 tier (0 = single-count, no meter)."""
    if unit == "count":
        if size <= 1:
            return 0
        return _tier_from_upper_bounds(size, _COUNT_BOUNDS)
    if unit == "L":
        return _tier_from_upper_bounds(size, _LITRE_BOUNDS)
    if unit == "kg":
        return _tier_from_upper_bounds(size, _KG_BOUNDS)
    return 0


def stock_visual(in_stock: bool) -> str:
    """Compact stock indicator for Rich tables."""
    if in_stock:
        return "[green]✓[/]"
    return "[red]✗[/]"


def pack_qty_meter(pack: Pack | None) -> str:
    """Visual pack quantity: up to four box emojis (singles show nothing)."""
    if pack is None:
        return ""
    tier = pack_qty_tier(pack.size, pack.unit.id)
    if tier == 0:
        return ""
    return _PACK_QTY_ICON * tier


_PRICE_BAR_WIDTH = 8
_PRICE_BAR_FILL_STYLE = "on #1d4ed8"
_PRICE_BAR_EMPTY_STYLE = "on #1e293b"


def price_bar_fill_count(
    value: float,
    min_value: float,
    max_value: float,
    *,
    width: int = _PRICE_BAR_WIDTH,
) -> int:
    """Filled cells for a data bar (0 = lowest value in group)."""
    if width <= 0:
        return 0
    if max_value <= min_value:
        return width
    ratio = (value - min_value) / (max_value - min_value)
    return max(0, min(width, round(ratio * width)))


def unit_price_bounds(rows: list[DisplayRow]) -> tuple[float, float] | None:
    """Min/max shelf unit price across rows, or None when no priced rows."""
    unit_prices = [
        unit_price
        for row in rows
        if (unit_price := row.shelf_unit_price) is not None
    ]
    if not unit_prices:
        return None
    return min(unit_prices), max(unit_prices)


def unit_price_bar(
    unit_price: float,
    min_unit_price: float,
    max_unit_price: float,
    *,
    width: int = _PRICE_BAR_WIDTH,
) -> str:
    """Rich markup: unit-price data bar track only (pairs with a separate Unit label column)."""
    fill = price_bar_fill_count(unit_price, min_unit_price, max_unit_price, width=width)
    empty = width - fill
    return (
        f"[{_PRICE_BAR_FILL_STYLE}]{'█' * fill}[/]"
        f"[{_PRICE_BAR_EMPTY_STYLE}]{' ' * empty}[/]"
    )


def _offer_label(
    offer_kind: OfferKind,
    cadence_weeks: tuple[int, int] | None,
) -> str:
    if offer_kind == "once":
        return ""
    if offer_kind == "intro":
        return "intro"
    if cadence_weeks is not None:
        lo, hi = cadence_weeks
        return f"sub {lo}-{hi}wk" if lo != hi else f"sub {lo}wk"
    return "sub"


@dataclass(frozen=True)
class DisplayRow:
    """Observation plus optional rank for aligned terminal output."""

    @dataclass(frozen=True)
    class Widths:
        """Column widths shared across a group so decimals line up."""

        rank: int = 0
        retailer: int = 2
        pack: int = 4
        price: int = 7
        unit: int = 10
        stock: int = 8
        offer: int = 4

        @classmethod
        def for_rows(cls, rows: list[DisplayRow]) -> DisplayRow.Widths:
            if not rows:
                return cls()
            return cls(
                rank=3 if any(r.rank is not None for r in rows) else 0,
                retailer=max((len(r.observation.retailer) for r in rows), default=2),
                pack=max((len(str(r.pack or "-")) for r in rows), default=4),
                price=max((len(f"${r.shelf_price:.2f}") for r in rows), default=7),
                unit=max((len(r.unit) for r in rows), default=10),
                stock=max((len(r.stock) for r in rows), default=8),
                offer=max((len(r.offer_label) for r in rows), default=4),
            )

    observation: Observation
    rank: int | None = None
    best: bool = False
    offer_kind: OfferKind = "once"
    price: float | None = None
    unit_price: float | None = None
    cadence_weeks: tuple[int, int] | None = None
    offer_condition: str | None = None

    @property
    def offer_label(self) -> str:
        return _offer_label(self.offer_kind, self.cadence_weeks)

    @property
    def shelf_price(self) -> float:
        return self.price if self.price is not None else self.observation.price

    @property
    def shelf_unit_price(self) -> float | None:
        if self.unit_price is not None:
            return self.unit_price
        return self.observation.unit_price

    @property
    def pack(self) -> Pack | None:
        return Pack.from_observation(self.observation)

    @property
    def unit(self) -> str:
        if self.pack is None or self.shelf_unit_price is None:
            return "—"
        return self.pack.format_unit_price(self.shelf_unit_price)

    @property
    def stock(self) -> str:
        return "OOS" if not self.observation.in_stock else "in stock"

    def format(self, widths: Widths | None = None) -> str:
        w = widths or self.Widths.for_rows([self])
        obs = self.observation
        parts: list[str] = []
        if w.rank:
            parts.append(f"#{self.rank:<2}" if self.rank is not None else "   ")
        parts.append(obs.retailer.ljust(w.retailer))
        parts.append(f"${self.shelf_price:.2f}".rjust(w.price))
        parts.append(str(self.pack or "-").rjust(w.pack))
        parts.append(self.unit.rjust(w.unit))
        parts.append(self.stock.ljust(w.stock))
        parts.append(self.offer_label.ljust(w.offer))
        parts.append(obs.url)
        return "  ".join(parts)

    @property
    def is_best(self) -> bool:
        return self.best


def deal_row_style(row: DisplayRow) -> str:
    """Row emphasis: intro offers dimmed; cheapest non-intro bold."""
    if row.offer_kind == "intro":
        return "dim"
    if row.is_best:
        return "bold"
    return ""


def deals_table(
    rows: list[DisplayRow],
    *,
    title: str | None = None,
    unit_price_range: tuple[float, float] | None = None,
) -> Table:
    """Rich table for ranked deal rows."""
    show_rank = any(r.rank is not None for r in rows)

    table = Table(title=title, show_header=True, header_style="bold", expand=False)
    if show_rank:
        table.add_column("#", justify="right", style="dim")
    table.add_column("Retailer")
    table.add_column("Price", justify="right")
    table.add_column("Qty", justify="center", no_wrap=True)
    table.add_column("Pack", justify="right")
    table.add_column("Unit", justify="right", no_wrap=True)
    table.add_column("", justify="left", no_wrap=True, min_width=_PRICE_BAR_WIDTH)
    table.add_column("Stock", justify="center", no_wrap=True)
    table.add_column("Offer")
    table.add_column("URL", style="dim", overflow="fold")

    bounds = unit_price_range if unit_price_range is not None else unit_price_bounds(rows)
    min_unit, max_unit = bounds if bounds is not None else (0.0, 0.0)

    for row in rows:
        row_style = deal_row_style(row)
        cells: list[str] = []
        if show_rank:
            cells.append(str(row.rank) if row.rank is not None else "")
        cells.extend(
            [
                row.observation.retailer,
                f"${row.shelf_price:.2f}",
                pack_qty_meter(row.pack),
                str(row.pack or "-"),
                row.unit,
                (
                    unit_price_bar(row.shelf_unit_price, min_unit, max_unit)
                    if row.shelf_unit_price is not None
                    else ""
                ),
                stock_visual(row.observation.in_stock),
                row.offer_label,
            ]
        )
        cells.append(row.observation.url)
        table.add_row(*cells, style=row_style)

    return table


def intro_footnotes(rows: list[DisplayRow]) -> tuple[str, ...]:
    """Unique ``{retailer} intro: {condition}`` lines for intro deal rows."""
    seen: set[str] = set()
    notes: list[str] = []
    for row in rows:
        if row.offer_kind != "intro" or not row.offer_condition:
            continue
        line = f"{row.observation.retailer} intro: {row.offer_condition}"
        if line in seen:
            continue
        seen.add(line)
        notes.append(line)
    return tuple(notes)


def render_intro_footnotes(notes: tuple[str, ...]) -> None:
    """Print intro offer legends below a deals table."""
    if not notes:
        return
    from shop.console import out_console

    for note in notes:
        out_console.print(f"[dim]{note}[/]")
    out_console.print()


def fetch_table(fetch: Fetch) -> Table:
    """Single-row table for shop fetch probe output."""
    stock_cell = stock_visual(fetch.in_stock)
    table = Table(show_header=True, header_style="bold", expand=False)
    table.add_column("Retailer")
    table.add_column("Title")
    table.add_column("Price", justify="right")
    table.add_column("Stock", justify="center", no_wrap=True)
    table.add_column("Source", style="dim")
    table.add_row(
        fetch.retailer,
        fetch.title[:50],
        f"${fetch.price:.2f}",
        stock_cell,
        fetch.source,
    )
    return table


def run_summary_table(
    run_id: str,
    status: RunStatus,
    *,
    fetched: int,
    total: int,
    failed: int,
    oos: int,
    outcome_path: str,
) -> Table:
    """Compact run outcome summary."""
    table = Table(title="Run summary", show_header=True, header_style="bold", expand=False)
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("Run ID", run_id)
    table.add_row("Status", status)
    table.add_row("Fetched", f"{fetched}/{total}")
    table.add_row("Failed", str(failed))
    table.add_row("OOS", str(oos))
    table.add_row("Outcome", outcome_path)
    return table


def run_status_table(
    run_id: str,
    status: RunStatus,
    *,
    fetched: int,
    total: int,
    failed: int,
    oos: int,
) -> Table:
    """Compact table for shop run status."""
    table = Table(show_header=True, header_style="bold", expand=False)
    table.add_column("Run ID")
    table.add_column("Status")
    table.add_column("Fetched", justify="right")
    table.add_column("Failed", justify="right")
    table.add_column("OOS", justify="right")
    table.add_row(run_id, status, f"{fetched}/{total}", str(failed), str(oos))
    return table


def failed_refs_table(refs: list[str], *, limit: int = 10) -> Table | None:
    """Table of failed listing refs, or None when empty."""
    if not refs:
        return None
    table = Table(title="Failed listings", show_header=True, header_style="bold", expand=False)
    table.add_column("Ref", style="red")
    for ref in refs[:limit]:
        table.add_row(ref)
    return table


def listing_results_table(results: list[ListingResult]) -> Table:
    """Table of per-listing results from a run."""
    table = Table(show_header=True, header_style="bold", expand=False)
    table.add_column("Ref")
    table.add_column("Status")
    table.add_column("Detail", justify="right")

    for result in results:
        if result.ok and result.observation:
            obs = result.observation
            detail = f"${obs.price:.2f}  {stock_visual(obs.in_stock)}"
            table.add_row(result.ref, "OK", detail)
        else:
            err = result.error.message if result.error else "unknown"
            table.add_row(result.ref, "[red]FAILED[/]", err)

    return table


def render_warnings(warnings: tuple[object, ...]) -> None:
    """Print report warnings to stdout."""
    from shop.console import out_console

    for warning in warnings:
        out_console.print(f"[yellow]⚠ {warning}[/]")
