"""Find pack variants on a retailer catalog and optionally add them to config."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol

from rich.table import Table

from shop.adapters.registry import get_adapter
from shop.config import (
    Product,
    ProductListing,
    load_products,
    load_retailers,
    save_products,
)
from shop.config import (
    Retailer as Config,
)
from shop.console import out_console
from shop.discovery_urls import (
    discovery_seed_urls,
    listing_url_known,
)
from shop.display import stock_visual
from shop.http_errors import request_error_summary
from shop.models import CatalogEntry, Fetch
from shop.types import RetailerId

logger = logging.getLogger(__name__)


@dataclass
class Retailer:
    """Runtime retailer — config plus catalog discovery behaviour."""

    id: RetailerId
    config: Config

    @classmethod
    def load(cls, retailer_id: RetailerId) -> Retailer:
        return cls(id=retailer_id, config=load_retailers()[retailer_id])

    @staticmethod
    def _match_text(text: str) -> str:
        """Normalize titles for term matching (e.g. ``7+`` ↔ ``7 plus``)."""
        return text.lower().replace("+", " plus ")

    @staticmethod
    def title_matches(title: str, terms: list[str], exclude: list[str]) -> bool:
        text = Retailer._match_text(title)
        if any(Retailer._match_text(ex) in text for ex in exclude):
            return False
        return all(Retailer._match_text(term) in text for term in terms)

    def existing_urls(self, product: Product) -> set[str]:
        return {lst.url for lst in product.listings if lst.retailer == self.id}

    def _add_entry(
        self,
        entries: dict[str, CatalogEntry],
        entry: CatalogEntry,
        *,
        terms: list[str],
        exclude: list[str],
    ) -> None:
        if not self.title_matches(entry.title, terms, exclude):
            return
        key = entry.url.split("?")[0].split("#")[0].rstrip("/").lower()
        entries[key] = entry

    def _expand_variants(
        self,
        adapter: object,
        url: str,
        entries: dict[str, CatalogEntry],
        *,
        terms: list[str],
        exclude: list[str],
    ) -> None:
        iter_variants = getattr(adapter, "iter_variants", None)
        if iter_variants is None:
            return
        try:
            for entry in iter_variants(url):
                self._add_entry(entries, entry, terms=terms, exclude=exclude)
        except Exception as exc:
            logger.warning(
                "discover variant expansion failed for %s @ %s: %s",
                url,
                self.id,
                request_error_summary(exc),
            )

    def _entry_from_fetch(self, fetch: Fetch) -> CatalogEntry:
        handle = fetch.sku or fetch.url.rsplit("/", 1)[-1]
        return CatalogEntry(
            handle=handle,
            title=fetch.title,
            url=fetch.url.split("?")[0].split("#")[0],
            price=fetch.price,
            in_stock=fetch.in_stock,
        )

    def _iter_discovery_entries(self, adapter: object, product: Product) -> Iterator[CatalogEntry]:
        assert product.discover is not None
        terms = product.discover.terms
        exclude = product.discover.exclude
        by_url: dict[str, CatalogEntry] = {}

        seeds = discovery_seed_urls(
            [lst.url for lst in product.listings if lst.retailer == self.id],
            self.id,
        )
        # Full Shopify catalog crawls are slow and rate-limited; seeded variant
        # expansion is enough when listings already exist (e.g. PS pack SKUs).
        use_catalog = hasattr(adapter, "iter_catalog") and not (
            seeds and hasattr(adapter, "iter_variants")
        )
        if use_catalog:
            try:
                for entry in adapter.iter_catalog():
                    if not self.title_matches(entry.title, terms, exclude):
                        continue
                    self._add_entry(by_url, entry, terms=terms, exclude=exclude)
                    self._expand_variants(adapter, entry.url, by_url, terms=terms, exclude=exclude)
            except Exception as exc:
                logger.warning(
                    "discover catalog crawl failed for %s @ %s: %s",
                    product.id,
                    self.id,
                    request_error_summary(exc),
                )

        for seed in seeds:
            self._expand_variants(adapter, seed, by_url, terms=terms, exclude=exclude)

        if hasattr(adapter, "search"):
            query = " ".join(terms)
            try:
                for fetch in adapter.search(query):
                    self._expand_variants(
                        adapter, fetch.url, by_url, terms=terms, exclude=exclude
                    )
                    if not hasattr(adapter, "iter_variants"):
                        self._add_entry(
                            by_url,
                            self._entry_from_fetch(fetch),
                            terms=terms,
                            exclude=exclude,
                        )
            except Exception as exc:
                logger.warning(
                    "discover search failed for %s @ %s: %s",
                    product.id,
                    self.id,
                    request_error_summary(exc),
                )

        yield from by_url.values()

    def discover_variants(self, product: Product) -> tuple[list[CatalogEntry], list[CatalogEntry]]:
        """Return (already_configured, new_candidates) for this retailer."""
        if product.discover is None:
            msg = (
                f"Product {product.id} has no discover.terms — "
                "add a discover block to config/products.yaml"
            )
            raise ValueError(msg)

        adapter = get_adapter(self.id, self.config)
        if not (
            hasattr(adapter, "iter_catalog")
            or hasattr(adapter, "iter_variants")
            or hasattr(adapter, "search")
        ):
            msg = f"Retailer {self.id} adapter does not support discovery yet"
            raise ValueError(msg)

        terms = product.discover.terms
        exclude = product.discover.exclude
        known = self.existing_urls(product)

        logger.info(
            "discovering variants for %s @ %s (terms=%s)",
            product.id,
            self.id,
            terms,
        )

        configured: list[CatalogEntry] = []
        candidates: list[CatalogEntry] = []

        try:
            for entry in self._iter_discovery_entries(adapter, product):
                if listing_url_known(entry.url, known):
                    configured.append(entry)
                else:
                    candidates.append(entry)
        finally:
            if hasattr(adapter, "close"):
                adapter.close()

        candidates.sort(key=lambda e: (not e.in_stock, e.price))
        configured.sort(key=lambda e: e.price)
        logger.info(
            "discovery complete for %s @ %s: %d configured, %d candidates",
            product.id,
            self.id,
            len(configured),
            len(candidates),
        )
        return configured, candidates

    def apply_variants(self, product_id: str, entries: list[CatalogEntry]) -> int:
        """Append discovered listings to products.yaml; return count added."""
        products = load_products()
        product = next((p for p in products if p.id == product_id), None)
        if product is None:
            msg = f"Unknown product: {product_id}"
            raise ValueError(msg)

        known = self.existing_urls(product)
        added = 0
        for entry in entries:
            if listing_url_known(entry.url, known):
                continue
            product.listings.append(ProductListing(retailer=self.id, url=entry.url))
            known.add(entry.url)
            added += 1

        save_products(products)
        return added


@dataclass(frozen=True)
class Report:
    product_id: str
    product_name: str
    retailer: RetailerId
    terms: tuple[str, ...]
    exclude: tuple[str, ...]
    configured: tuple[CatalogEntry, ...]
    candidates: tuple[CatalogEntry, ...]

    @classmethod
    def for_product(cls, retailer_id: RetailerId, product: Product) -> Report:
        configured, candidates = Retailer.load(retailer_id).discover_variants(product)
        discover = product.discover
        return cls(
            product_id=product.id,
            product_name=product.name,
            retailer=retailer_id,
            terms=tuple(discover.terms if discover else []),
            exclude=tuple(discover.exclude if discover else []),
            configured=tuple(configured),
            candidates=tuple(candidates),
        )

    @property
    def has_candidates(self) -> bool:
        return bool(self.candidates)

    def format_text(self, formatter: Formatter | None = None) -> str:
        fmt = formatter or TextFormatter()
        return fmt.format(self)


class Formatter(Protocol):
    def format(self, report: Report) -> str: ...


@dataclass
class TextFormatter:
    """Concise text for terminal / agent consumption."""

    def format(self, report: Report) -> str:
        lines = [
            f"=== {report.product_name} @ {report.retailer} ===",
            f"terms: {list(report.terms)}",
        ]
        if report.exclude:
            lines.append(f"exclude: {list(report.exclude)}")
        lines.append("")
        lines.append(f"already in config ({len(report.configured)}):")
        if report.configured:
            for entry in report.configured:
                stock = "in stock" if entry.in_stock else "OOS"
                lines.append(f"  ${entry.price:.2f}  {stock}  {entry.title}  [{entry.handle}]")
        else:
            lines.append("  (none)")
        lines.append("")
        lines.append(f"new candidates ({len(report.candidates)}):")
        if report.candidates:
            for entry in report.candidates:
                stock = "in stock" if entry.in_stock else "OOS"
                lines.append(f"  + ${entry.price:.2f}  {stock}  {entry.title}")
                lines.append(f"    {entry.url}")
        else:
            lines.append("  (none — catalog matches config)")
        return "\n".join(lines)


def _catalog_table(
    entries: tuple[CatalogEntry, ...],
    *,
    title: str,
    show_url: bool = False,
    candidate: bool = False,
) -> Table:
    table = Table(title=title, show_header=True, header_style="bold", expand=False)
    if candidate:
        table.add_column("", justify="center", style="green")
    table.add_column("Price", justify="right")
    table.add_column("Stock", justify="center", no_wrap=True)
    table.add_column("Title")
    if show_url:
        table.add_column("URL", style="dim", overflow="fold")
    else:
        table.add_column("Handle", style="dim")

    if not entries:
        if candidate:
            table.add_row("", "(none)", "", "", "")
        else:
            table.add_row("(none)", "", "", "")
        return table

    for entry in entries:
        stock_cell = stock_visual(entry.in_stock)
        cells: list[str] = []
        if candidate:
            cells.append("+")
        cells.extend([f"${entry.price:.2f}", stock_cell, entry.title])
        cells.append(entry.url if show_url else f"[{entry.handle}]")
        table.add_row(*cells, style="green" if candidate else "")

    return table


@dataclass
class RichFormatter:
    """Discovery report as Rich tables."""

    def render(self, report: Report) -> None:
        out_console.rule(f"{report.product_name} @ {report.retailer}")
        out_console.print(f"terms: {list(report.terms)}")
        if report.exclude:
            out_console.print(f"exclude: {list(report.exclude)}")
        out_console.print()
        out_console.print(
            _catalog_table(
                report.configured,
                title=f"Already in config ({len(report.configured)})",
            )
        )
        out_console.print()
        out_console.print(
            _catalog_table(
                report.candidates,
                title=f"New candidates ({len(report.candidates)})",
                show_url=True,
                candidate=True,
            )
        )
