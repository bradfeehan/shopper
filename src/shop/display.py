"""Concise formatting for observations."""

from __future__ import annotations

from dataclasses import dataclass

from shop.models import Observation
from shop.types import OfferKind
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
