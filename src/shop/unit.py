"""Pack units — parsing, formatting, and identity for kg, litres, and count."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from shop.models import Observation
from shop.types import BaseUnit


class Unit(ABC):
    id: ClassVar[BaseUnit]
    _suffix: ClassVar[str]
    _size_spec: ClassVar[str] = "g"

    def format_size(self, size: float) -> str:
        return f"{size:{self._size_spec}}{self._suffix}"

    def format_unit_price(self, price: float) -> str:
        return f"${price:.2f}/{self.id}"

    @classmethod
    def from_id(cls, unit_id: BaseUnit) -> Unit:
        return _REGISTRY[unit_id]

class Kg(Unit):
    id = "kg"
    _suffix = "kg"
    _size_spec = ".1f"


class Litre(Unit):
    id = "L"
    _suffix = "L"


class Count(Unit):
    id = "count"
    _suffix = "pk"


KG = Kg()
LITRE = Litre()
COUNT = Count()

_REGISTRY: dict[BaseUnit, Unit] = {
    "kg": KG,
    "L": LITRE,
    "count": COUNT,
}


def _size_in_base(size: float, raw_unit: str | None, base_unit: BaseUnit) -> float:
    """Convert a parsed amount using the raw unit token (g, ml, kg, L, …)."""
    if not raw_unit:
        return size
    token = raw_unit.lower()
    if base_unit == "kg" and token == "g":
        return size / 1000
    if base_unit == "L" and token == "ml":
        return size / 1000
    return size


class ParseStrategy(ABC):
    @abstractmethod
    def try_parse(self, text: str, base_unit: BaseUnit) -> Pack | None: ...


class MultiPackParse(ParseStrategy):
    PATTERN = re.compile(
        r"(?P<count>\d+)\s*[x×]\s*(?P<size>\d+(?:\.\d+)?)\s*"
        r"(?P<unit>kg|g|l|ml|L|count|pk|pack)?",
        re.IGNORECASE,
    )

    def try_parse(self, text: str, base_unit: BaseUnit) -> Pack | None:
        m = self.PATTERN.search(text)
        if not m:
            return None
        return Pack.multi(
            float(m.group("count")),
            float(m.group("size")),
            m.group("unit"),
            base_unit,
        )


class ReverseMultiParse(ParseStrategy):
    PATTERN = re.compile(
        r"(?P<size>\d+(?:\.\d+)?)\s*(?P<unit>kg|g|l|ml|L)\s*[x×]\s*(?P<count>\d+)",
        re.IGNORECASE,
    )

    def try_parse(self, text: str, base_unit: BaseUnit) -> Pack | None:
        m = self.PATTERN.search(text)
        if not m:
            return None
        return Pack.multi(
            float(m.group("count")),
            float(m.group("size")),
            m.group("unit"),
            base_unit,
        )


class PackCountParse(ParseStrategy):
    PATTERN = re.compile(r"(?P<count>\d+)\s*[- ]?pack", re.IGNORECASE)

    def try_parse(self, text: str, base_unit: BaseUnit) -> Pack | None:
        m = self.PATTERN.search(text)
        if not m:
            return None
        return Pack(float(m.group("count")), COUNT)


class SinglePackParse(ParseStrategy):
    PATTERN = re.compile(
        r"(?P<size>\d+(?:\.\d+)?)\s*(?P<unit>kg|g|l|ml|L|count|pk|pack)",
        re.IGNORECASE,
    )

    def try_parse(self, text: str, base_unit: BaseUnit) -> Pack | None:
        m = self.PATTERN.search(text)
        if not m:
            return None
        raw_unit = (m.group("unit") or "").lower()
        if base_unit == "count" and raw_unit in ("g", "kg", "l", "ml"):
            return Pack(1.0, COUNT)
        size = _size_in_base(float(m.group("size")), m.group("unit"), base_unit)
        return Pack(size, Unit.from_id(base_unit))


class FallbackPackParse(ParseStrategy):
    """Default when no descriptor matches — assume one pack in the product's base unit."""

    def try_parse(self, text: str, base_unit: BaseUnit) -> Pack:
        return Pack(1.0, Unit.from_id(base_unit))


_PARSE_STRATEGIES: tuple[ParseStrategy, ...] = (
    MultiPackParse(),
    ReverseMultiParse(),
    PackCountParse(),
    SinglePackParse(),
    FallbackPackParse(),
)


@dataclass(frozen=True)
class Pack:
    size: float
    unit: Unit

    def format(self) -> str:
        return self.unit.format_size(self.size)

    def __str__(self) -> str:
        return self.format()

    def format_unit_price(self, price: float) -> str:
        if self.unit.id == "count":
            return f"${price:.2f}/ea"
        return self.unit.format_unit_price(price)

    def unit_price_at(self, price: float) -> float | None:
        if self.size <= 0:
            return None
        return round(price / self.size, 4)

    @staticmethod
    def multi(count: float, size: float, raw_unit: str | None, base_unit: BaseUnit) -> Pack:
        if base_unit == "count":
            return Pack(count, COUNT)
        per_item = _size_in_base(size, raw_unit, base_unit)
        return Pack(count * per_item, Unit.from_id(base_unit))

    @classmethod
    def parse(cls, text: str, base: Unit | BaseUnit) -> Pack:
        """Parse pack descriptor text into a size in the product's base unit."""
        base_unit = base.id if isinstance(base, Unit) else base
        for strategy in _PARSE_STRATEGIES:
            if pack := strategy.try_parse(text, base_unit):
                return pack
        msg = "parse strategies must end with FallbackPackParse"
        raise RuntimeError(msg)

    @classmethod
    def from_observation(cls, obs: Observation) -> Pack | None:
        if obs.pack_size is None or obs.pack_unit is None:
            return None
        return cls(obs.pack_size, Unit.from_id(obs.pack_unit))
