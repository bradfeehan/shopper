"""Concise formatting for observations."""

from __future__ import annotations

from dataclasses import dataclass

from rich.table import Table

from shop.models import Fetch, ListingResult, Observation
from shop.types import OfferKind, RunStatus
from shop.unit import Pack

# Shopify often stores 999000g as a placeholder for volume-based products.
_MAX_SANE_WEIGHT_GRAMS = 50_000


def _retailer_label(
    retailer: str,
    offer_kind: OfferKind,
    cadence_weeks: tuple[int, int] | None,
) -> str:
    if offer_kind == "once":
        return retailer
    label = f"{retailer} sub"
    if cadence_weeks is not None:
        lo, hi = cadence_weeks
        label += f" {lo}-{hi}wk" if lo != hi else f" {lo}wk"
    return label


@dataclass(frozen=True)
class DisplayRow:
    """Observation plus optional rank/marker for aligned terminal output."""

    @dataclass(frozen=True)
    class Widths:
        """Column widths shared across a group so decimals line up."""

        rank: int = 0
        retailer: int = 2
        pack: int = 4
        price: int = 7
        unit: int = 10
        stock: int = 8
        weight: int = 0

        @classmethod
        def for_rows(cls, rows: list[DisplayRow]) -> DisplayRow.Widths:
            if not rows:
                return cls()
            return cls(
                rank=3 if any(r.rank is not None for r in rows) else 0,
                retailer=max((len(r.retailer_label) for r in rows), default=2),
                pack=max((len(str(r.pack or "-")) for r in rows), default=4),
                price=max((len(f"${r.shelf_price:.2f}") for r in rows), default=7),
                unit=max((len(r.unit) for r in rows), default=10),
                stock=max((len(r.stock) for r in rows), default=8),
                weight=max((len(r.weight) for r in rows), default=0),
            )

    observation: Observation
    rank: int | None = None
    marker: str = ""
    offer_kind: OfferKind = "once"
    price: float | None = None
    unit_price: float | None = None
    cadence_weeks: tuple[int, int] | None = None

    @property
    def retailer_label(self) -> str:
        return _retailer_label(
            self.observation.retailer,
            self.offer_kind,
            self.cadence_weeks,
        )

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

    @property
    def weight(self) -> str:
        grams = self.observation.weight_grams
        if not grams or grams > _MAX_SANE_WEIGHT_GRAMS:
            return ""
        return f"{grams / 1000:.2f}kg"

    def format(self, widths: Widths | None = None) -> str:
        w = widths or self.Widths.for_rows([self])
        obs = self.observation
        parts: list[str] = []
        if w.rank:
            parts.append(f"#{self.rank:<2}" if self.rank is not None else "   ")
        parts.append(self.retailer_label.ljust(w.retailer))
        parts.append(str(self.pack or "-").rjust(w.pack))
        parts.append(f"${self.shelf_price:.2f}".rjust(w.price))
        parts.append(self.unit.rjust(w.unit))
        parts.append(self.stock.ljust(w.stock))
        if w.weight:
            parts.append(self.weight.ljust(w.weight))
        parts.append(f"[{obs.ref}]{self.marker}")
        return "  ".join(parts)

    @property
    def is_best(self) -> bool:
        return "*" in self.marker


def deals_table(rows: list[DisplayRow], *, title: str | None = None) -> Table:
    """Rich table for ranked deal rows."""
    show_rank = any(r.rank is not None for r in rows)
    show_weight = any(r.weight for r in rows)

    table = Table(title=title, show_header=True, header_style="bold", expand=False)
    if show_rank:
        table.add_column("#", justify="right", style="dim")
    table.add_column("Retailer")
    table.add_column("Pack", justify="right")
    table.add_column("Price", justify="right")
    table.add_column("Unit", justify="right")
    table.add_column("Stock")
    if show_weight:
        table.add_column("Weight", justify="right")
    table.add_column("Ref", style="dim")

    for row in rows:
        stock_style = "red" if row.stock == "OOS" else ""
        row_style = "bold" if row.is_best else ""
        cells: list[str] = []
        if show_rank:
            cells.append(str(row.rank) if row.rank is not None else "")
        cells.extend(
            [
                row.retailer_label,
                str(row.pack or "-"),
                f"${row.shelf_price:.2f}",
                row.unit,
                f"[{stock_style}]{row.stock}[/]" if stock_style else row.stock,
            ]
        )
        if show_weight:
            cells.append(row.weight)
        ref = row.observation.ref
        if row.is_best:
            ref += " *"
        cells.append(ref)
        table.add_row(*cells, style=row_style)

    return table


def fetch_table(fetch: Fetch) -> Table:
    """Single-row table for shop fetch probe output."""
    stock = "OOS" if not fetch.in_stock else "in stock"
    stock_cell = f"[red]{stock}[/]" if not fetch.in_stock else stock
    table = Table(show_header=True, header_style="bold", expand=False)
    table.add_column("Retailer")
    table.add_column("Title")
    table.add_column("Price", justify="right")
    table.add_column("Stock")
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
            row = DisplayRow(result.observation)
            detail = f"${obs.price:.2f}  {row.stock}"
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
