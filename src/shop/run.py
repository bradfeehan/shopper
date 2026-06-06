"""Fetch run — adapters, config, and per-listing processing."""

from __future__ import annotations

import logging
import traceback
from contextlib import suppress
from dataclasses import dataclass, field

import httpx

from shop.adapters.base import RetailerAdapter
from shop.adapters.registry import get_adapter
from shop.config import Product, Retailer, load_products, load_retailers
from shop.models import HistoryEntry, Listing, ListingError, ListingResult, Observation
from shop.storage import (
    append_history,
    materialize_listings,
    save_cache,
    save_result,
    update_listing_from_observation,
)
from shop.http_errors import request_error_root, request_error_summary
from shop.types import RetailerId
from shop.unit import COUNT, Pack

logger = logging.getLogger(__name__)


@dataclass
class Run:
    run_id: str
    retailers: dict[RetailerId, Retailer]
    products: dict[str, Product]
    _adapters: dict[RetailerId, RetailerAdapter] = field(default_factory=dict, repr=False)

    @classmethod
    def load(cls, run_id: str) -> Run:
        return cls(
            run_id=run_id,
            retailers=load_retailers(),
            products={p.id: p for p in load_products()},
        )

    @staticmethod
    def bootstrap_listings() -> list[Listing]:
        return materialize_listings(load_products())

    def adapter(self, retailer: RetailerId) -> RetailerAdapter:
        if retailer not in self._adapters:
            logger.debug("creating adapter for %s", retailer)
            self._adapters[retailer] = get_adapter(retailer, self.retailers[retailer])
        return self._adapters[retailer]

    def close_adapters(self) -> None:
        if self._adapters:
            logger.debug("closing %d adapter(s)", len(self._adapters))
        for adapter in self._adapters.values():
            if hasattr(adapter, "close"):
                adapter.close()
        self._adapters.clear()

    def process(self, listing: Listing) -> ListingResult:
        ref = listing.ref
        logger.info("fetching %s (%s)", ref, listing.retailer)

        try:
            fetch = self.adapter(listing.retailer).fetch(listing.url)
            product = self.products.get(listing.canonical_id)
            base = product.unit if product else COUNT
            pack_text = fetch.pack_text or fetch.title
            pack = Pack.parse(pack_text, base)
            logger.debug("parsed pack for %s: %s", ref, pack)
            obs = Observation.from_listing_and_fetch(
                listing, fetch, pack.size, pack.unit.id, pack.unit_price_at(fetch.price)
            )

            update_listing_from_observation(listing, obs)
            append_history(
                ref,
                HistoryEntry(
                    price=obs.price,
                    in_stock=obs.in_stock,
                    on_special=obs.on_special,
                    unit_price=obs.unit_price,
                    observed_at=obs.observed_at,
                ),
            )

            result = ListingResult(ref=ref, ok=True, observation=obs)
            save_result(self.run_id, result)
            logger.info(
                "fetched %s: $%.2f %s",
                ref,
                obs.price,
                "OOS" if not obs.in_stock else "in stock",
            )
            return result

        except Exception as exc:
            root = request_error_root(exc)
            summary = request_error_summary(exc)
            if isinstance(root, httpx.HTTPStatusError | httpx.RequestError):
                logger.error("fetch failed for %s: %s", ref, summary)
            else:
                logger.exception("fetch failed for %s: %s", ref, summary)
            raw = traceback.format_exc()
            cache_rel: str | None = None
            with suppress(Exception):
                cache_rel = save_cache(self.run_id, ref, raw, ext="log")
            page_html = getattr(root, "html", None)
            if isinstance(page_html, str) and page_html:
                with suppress(Exception):
                    cache_rel = save_cache(self.run_id, ref, page_html, ext="html")
            result = ListingResult(
                ref=ref,
                ok=False,
                error=ListingError(kind=type(root).__name__, message=summary),
                cache=cache_rel,
            )
            save_result(self.run_id, result)
            return result
