"""Config schemas and loaders for retailers.yaml and products.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, TypeAdapter

from shop.types import BaseUnit, Category, RetailerId
from shop.unit import Unit


class ShippingPolicy(BaseModel):
    """Per-retailer shipping estimate for the basket optimizer (config-only in v1).

    ``type`` selects which fields apply:

    flat
        Fixed delivery fee on every order. Use ``amount``.
    free_over
        Free delivery when subtotal >= ``threshold``; otherwise ``fallback_flat``.
    tiered
        Subtotal-based steps in ``tiers``: each entry has ``max`` (subtotal cap,
        ``null`` = no cap) and ``amount`` (fee for that band).
    weight
        Weight-based steps in ``tiers`` (same shape as tiered, but matched on
        basket weight in kg). Used when product ``weight_grams`` is available.
    """

    type: Literal["flat", "free_over", "tiered", "weight"]
    amount: float | None = None  # flat
    threshold: float | None = None  # free_over
    fallback_flat: float | None = None  # free_over
    tiers: list[dict[str, Any]] | None = None  # tiered, weight


class Retailer(BaseModel):
    name: str
    domain: str
    adapter: str
    postcode: str
    shipping: ShippingPolicy


class ProductListing(BaseModel):
    retailer: RetailerId
    url: str


class Discover(BaseModel):
    """Terms for `shop discover` — all must appear in title; exclude rejects matches."""

    terms: list[str]
    exclude: list[str] = Field(default_factory=list)


class Product(BaseModel):
    id: str
    name: str
    category: Category
    base_unit: BaseUnit
    need_per_month: float | None = None
    discover: Discover | None = None
    listings: list[ProductListing] = Field(default_factory=list)

    @property
    def unit(self) -> Unit:
        return Unit.from_id(self.base_unit)


def project_root() -> Path:
    """Find repo root by walking up from cwd and this file."""
    for start in (Path.cwd(), Path(__file__).resolve().parent):
        for parent in (start, *start.parents):
            if (parent / "config" / "retailers.yaml").exists():
                return parent
            if (parent / "pyproject.toml").exists() and (parent / "config").is_dir():
                return parent
    msg = "Could not find project root (expected config/retailers.yaml)"
    raise FileNotFoundError(msg)


def config_dir() -> Path:
    return project_root() / "config"


def load_retailers(path: Path | None = None) -> dict[RetailerId, Retailer]:
    config_path = path or config_dir() / "retailers.yaml"
    raw = yaml.safe_load(config_path.read_text())
    adapter = TypeAdapter(dict[RetailerId, Retailer])
    return adapter.validate_python(raw)


def load_products(path: Path | None = None) -> list[Product]:
    config_path = path or config_dir() / "products.yaml"
    raw = yaml.safe_load(config_path.read_text())
    return TypeAdapter(list[Product]).validate_python(raw["products"])


def get_product(product_id: str) -> Product | None:
    return next((p for p in load_products() if p.id == product_id), None)


def save_products(products: list[Product], path: Path | None = None) -> None:
    config_path = path or config_dir() / "products.yaml"
    payload = {"products": [p.model_dump(exclude_none=True) for p in products]}
    config_path.write_text(yaml.dump(payload, default_flow_style=False, sort_keys=False))
