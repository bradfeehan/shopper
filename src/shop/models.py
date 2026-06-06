"""Runtime models for fetches, listings, observations, results, and run outcomes."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from shop.offers import Offer
from shop.types import BaseUnit, Category, RetailerId, RunStatus

_NO_UNIT_PRICE = 1e9


class Observation(BaseModel):
    """Enriched scrape merged with listing context."""

    ref: str
    retailer: RetailerId
    url: str
    sku: str | None = None
    title: str
    canonical_id: str
    category: Category
    price: float
    currency: str = "AUD"
    in_stock: bool
    on_special: bool = False
    was_price: float | None = None
    pack_size: float | None = None
    pack_unit: BaseUnit | None = None
    unit_price: float | None = None
    weight_grams: int | None = None
    offers: tuple[Offer, ...] = ()
    observed_at: datetime
    source: str

    def rank_key(self) -> tuple[bool, float]:
        return (not self.in_stock, self.unit_price or _NO_UNIT_PRICE)

    @classmethod
    def from_listing_and_fetch(
        cls,
        listing: Listing,
        fetch: Fetch,
        pack_size: float | None,
        pack_unit: BaseUnit | None,
        unit_price: float | None,
    ) -> Observation:
        return cls(
            ref=listing.ref,
            retailer=fetch.retailer,
            url=fetch.url,
            sku=fetch.sku,
            title=fetch.title,
            canonical_id=listing.canonical_id,
            category=listing.category,
            price=fetch.price,
            currency=fetch.currency,
            in_stock=fetch.in_stock,
            on_special=fetch.on_special,
            was_price=fetch.was_price,
            pack_size=pack_size,
            pack_unit=pack_unit,
            unit_price=unit_price,
            weight_grams=fetch.weight_grams,
            offers=fetch.offers,
            observed_at=datetime.now(UTC),
            source=fetch.source,
        )


class HistoryEntry(BaseModel):
    """One measurement line appended to history."""

    price: float
    in_stock: bool
    on_special: bool = False
    unit_price: float | None = None
    observed_at: datetime


class CatalogEntry(BaseModel):
    """Lightweight row from a retailer catalog crawl."""

    handle: str
    title: str
    url: str
    price: float
    in_stock: bool


class Fetch(BaseModel):
    """Raw scrape result from an adapter — no canonical_id."""

    retailer: RetailerId
    url: str
    sku: str | None = None
    title: str
    price: float
    currency: str = "AUD"
    in_stock: bool
    on_special: bool = False
    was_price: float | None = None
    weight_grams: int | None = None
    pack_text: str | None = None
    offers: tuple[Offer, ...] = ()
    source: str


class Listing(BaseModel):
    """Persistent listing metadata — relatively static."""

    ref: str
    retailer: RetailerId
    url: str
    sku: str | None = None
    canonical_id: str
    category: Category
    pack_size: float | None = None
    pack_unit: BaseUnit | None = None
    title: str | None = None
    last_observed_at: datetime | None = None
    last_price: float | None = None
    in_stock: bool | None = None


class ListingError(BaseModel):
    kind: str
    message: str


class ListingResult(BaseModel):
    """Outcome of fetching one listing in a run."""

    ref: str
    ok: bool
    observation: Observation | None = None
    error: ListingError | None = None
    cache: str | None = None


class Outcome(BaseModel):
    """Summary of a completed run — counts, status, failed refs."""

    run_id: str
    status: RunStatus
    fetched: int = 0
    failed: int = 0
    oos: int = 0
    unmatched: int = 0
    failed_refs: list[str] = Field(default_factory=list)
