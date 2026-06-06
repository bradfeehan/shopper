"""Filesystem-first read/write layer for listings, history, runs, and cache."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from shop.config import Product, project_root
from shop.models import HistoryEntry, Listing, ListingResult, Observation, Outcome
from shop.refs import listing_ref

logger = logging.getLogger(__name__)

DATA_DIR = project_root() / "data"
_LISTINGS_DIR = DATA_DIR / "listings"
_HISTORY_DIR = DATA_DIR / "history"
_RUNS_DIR = DATA_DIR / "runs"
_LATEST_LINK = DATA_DIR / "latest"


def run_dir(run_id: str) -> Path:
    return _RUNS_DIR / run_id


RUN_DIRS: dict[str, Callable[[str], Path]] = {
    "results": lambda run_id: run_dir(run_id) / "results",
    "cache": lambda run_id: run_dir(run_id) / "cache",
}

PATHS: dict[type, Callable[..., Path]] = {
    Listing: lambda ref: _LISTINGS_DIR / f"{ref}.json",
    HistoryEntry: lambda ref: _HISTORY_DIR / f"{ref}.jsonl",
    Outcome: lambda run_id: run_dir(run_id) / "run.json",
    ListingResult: lambda run_id, ref: RUN_DIRS["results"](run_id) / f"{ref}.json",
}


def ensure_data_dirs() -> None:
    for d in (_LISTINGS_DIR, _HISTORY_DIR, _RUNS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str) + "\n")


def _read_json(path: Path) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(path.read_text()))


def load_listing(ref: str) -> Listing | None:
    path = PATHS[Listing](ref)
    if not path.exists():
        return None
    return Listing.model_validate(_read_json(path))


def save_listing(listing: Listing) -> None:
    _write_json(PATHS[Listing](listing.ref), listing.model_dump(mode="json"))


def append_history(ref: str, entry: HistoryEntry) -> None:
    path = PATHS[HistoryEntry](ref)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(entry.model_dump(mode="json"), default=str)
    with path.open("a") as f:
        f.write(line + "\n")


def save_result(run_id: str, result: ListingResult) -> None:
    _write_json(PATHS[ListingResult](run_id, result.ref), result.model_dump(mode="json"))


def load_result(run_id: str, ref: str) -> ListingResult | None:
    path = PATHS[ListingResult](run_id, ref)
    if not path.exists():
        return None
    return ListingResult.model_validate(_read_json(path))


def save_outcome(outcome: Outcome) -> None:
    _write_json(PATHS[Outcome](outcome.run_id), outcome.model_dump(mode="json"))


def load_outcome(run_id: str) -> Outcome:
    return Outcome.model_validate(_read_json(PATHS[Outcome](run_id)))


def update_latest_symlink(run_id: str) -> None:
    ensure_data_dirs()
    target = run_dir(run_id)
    if _LATEST_LINK.is_symlink() or _LATEST_LINK.exists():
        _LATEST_LINK.unlink()
    _LATEST_LINK.symlink_to(target.relative_to(DATA_DIR))
    logger.debug("updated latest symlink -> %s", run_id)


def latest_run_id() -> str | None:
    if _LATEST_LINK.is_symlink():
        return _LATEST_LINK.resolve().name
    runs = sorted(_RUNS_DIR.iterdir()) if _RUNS_DIR.exists() else []
    return runs[-1].name if runs else None


def save_cache(run_id: str, ref: str, content: str | bytes, ext: str = "txt") -> str:
    """Write raw payload to cache; return relative path from run dir."""
    path = RUN_DIRS["cache"](run_id) / f"{ref}.{ext}"
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content)
    return f"cache/{ref}.{ext}"


def make_run_id() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H%M%S")


def list_listing_refs() -> list[str]:
    if not _LISTINGS_DIR.exists():
        return []
    return sorted(p.stem for p in _LISTINGS_DIR.glob("*.json"))


def materialize_listings(products: list[Product]) -> list[Listing]:
    """Bootstrap listings from config; sync metadata, drop orphans."""
    ensure_data_dirs()
    config_keys: set[str] = set()
    for product in products:
        for cfg in product.listings:
            config_keys.add(f"{cfg.retailer}:{cfg.url}")

    # Remove listings no longer in config (stale refs / old URL schemes).
    removed = 0
    for path in list(_LISTINGS_DIR.glob("*.json")):
        listing = Listing.model_validate(_read_json(path))
        if f"{listing.retailer}:{listing.url}" not in config_keys:
            path.unlink()
            hist = PATHS[HistoryEntry](listing.ref)
            if hist.exists():
                hist.unlink()
            removed += 1
    if removed:
        logger.info("removed %d orphan listing(s)", removed)

    url_to_ref: dict[str, str] = {}
    for p in _LISTINGS_DIR.glob("*.json"):
        listing = Listing.model_validate(_read_json(p))
        url_to_ref[f"{listing.retailer}:{listing.url}"] = listing.ref

    listings: list[Listing] = []

    for product in products:
        for cfg in product.listings:
            key = f"{cfg.retailer}:{cfg.url}"
            if key in url_to_ref:
                ref = url_to_ref[key]
                loaded = load_listing(ref)
                if loaded is None:
                    continue
                if loaded.canonical_id != product.id or loaded.category != product.category:
                    loaded.canonical_id = product.id
                    loaded.category = product.category
                    save_listing(loaded)
                listings.append(loaded)
                continue
            ref = listing_ref(cfg.retailer, cfg.url)
            listing = Listing(
                ref=ref,
                retailer=cfg.retailer,
                url=cfg.url,
                canonical_id=product.id,
                category=product.category,
            )
            save_listing(listing)
            url_to_ref[key] = ref
            listings.append(listing)
            logger.debug("materialized listing %s", ref)

    logger.debug("materialized %d listing(s)", len(listings))
    return listings


def update_listing_from_observation(listing: Listing, obs: Observation) -> None:
    listing.title = obs.title
    listing.sku = obs.sku
    listing.pack_size = obs.pack_size
    listing.pack_unit = obs.pack_unit
    listing.last_observed_at = obs.observed_at
    listing.last_price = obs.price
    listing.in_stock = obs.in_stock
    save_listing(listing)


@dataclass(frozen=True)
class Observations:
    """Immutable observations from one run."""

    items: tuple[Observation, ...] = ()

    @classmethod
    def from_run(cls, run_id: str) -> Observations:
        rdir = RUN_DIRS["results"](run_id)
        if not rdir.exists():
            return cls()
        return cls(
            tuple(
                e.observation
                for path in sorted(rdir.glob("*.json"))
                if (e := load_result(run_id, path.stem)) and e.ok and e.observation
            )
        )

    def __iter__(self) -> Iterator[Observation]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)

    def ranked(self) -> Observations:
        return Observations(tuple(sorted(self.items, key=Observation.rank_key)))

    def by_canonical_id(self) -> dict[str, Observations]:
        groups: dict[str, list[Observation]] = {}
        for obs in self.items:
            groups.setdefault(obs.canonical_id, []).append(obs)
        return {key: Observations(tuple(vals)) for key, vals in groups.items()}
