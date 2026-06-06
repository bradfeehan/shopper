import json

from shop.config import Product
from shop.models import Fetch, HistoryEntry, Listing, ListingError
from shop.run import Run
from shop.storage import (
    PATHS,
    RUN_DIRS,
    load_listing,
    load_result,
)


class FakeAdapter:
    retailer_id = "HB"

    def __init__(self, *, fetch: Fetch | None = None, error: Exception | None = None) -> None:
        self._fetch = fetch
        self._error = error

    def fetch(self, url: str) -> Fetch:
        if self._error is not None:
            raise self._error
        assert self._fetch is not None
        return self._fetch

    def search(self, query: str) -> list[Fetch]:
        return []


def _patch_storage(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("shop.storage._LISTINGS_DIR", tmp_path / "listings")
    monkeypatch.setattr("shop.storage._HISTORY_DIR", tmp_path / "history")
    monkeypatch.setattr("shop.storage._RUNS_DIR", tmp_path / "runs")


def _run(monkeypatch, tmp_path) -> Run:
    _patch_storage(monkeypatch, tmp_path)
    run = Run(
        run_id="2026-test",
        retailers={},
        products={
            "dry-test": Product(
                id="dry-test",
                name="Test Dry",
                category="dry",
                base_unit="kg",
            ),
        },
    )
    return run


def _listing() -> Listing:
    return Listing(
        ref="l_HB_dry",
        retailer="HB",
        url="https://example.com/3kg",
        canonical_id="dry-test",
        category="dry",
    )


def _fetch() -> Fetch:
    return Fetch(
        retailer="HB",
        url="https://example.com/3kg",
        title="Royal Canin Indoor 3kg",
        price=6.0,
        in_stock=True,
        source="fake",
    )


def test_process_success_updates_listing_history_and_result(tmp_path, monkeypatch):
    run = _run(monkeypatch, tmp_path)
    listing = _listing()
    run._adapters["HB"] = FakeAdapter(fetch=_fetch())

    result = run.process(listing)

    assert result.ok
    assert result.error is None
    assert result.observation is not None
    assert result.observation.pack_size == 3.0
    assert result.observation.pack_unit == "kg"
    assert result.observation.unit_price == 2.0

    saved = load_result(run.run_id, listing.ref)
    assert saved is not None
    assert saved.ok
    assert saved.observation is not None
    assert saved.observation.ref == listing.ref

    updated = load_listing(listing.ref)
    assert updated is not None
    assert updated.title == _fetch().title
    assert updated.pack_size == 3.0
    assert updated.last_price == 6.0
    assert updated.in_stock is True

    history = PATHS[HistoryEntry](listing.ref).read_text().strip().splitlines()
    assert len(history) == 1
    entry = json.loads(history[0])
    assert entry["price"] == 6.0
    assert entry["unit_price"] == 2.0


def test_process_failure_saves_error_result_and_cache_log(tmp_path, monkeypatch):
    run = _run(monkeypatch, tmp_path)
    listing = _listing()
    run._adapters["HB"] = FakeAdapter(error=RuntimeError("fetch failed"))

    result = run.process(listing)

    assert not result.ok
    assert result.observation is None
    assert result.error == ListingError(kind="RuntimeError", message="RuntimeError: fetch failed")
    assert result.cache == f"cache/{listing.ref}.log"

    saved = load_result(run.run_id, listing.ref)
    assert saved is not None
    assert not saved.ok
    assert saved.error is not None
    assert saved.error.kind == "RuntimeError"

    cache_path = RUN_DIRS["cache"](run.run_id) / f"{listing.ref}.log"
    assert cache_path.exists()
    assert "RuntimeError" in cache_path.read_text()
    assert "fetch failed" in cache_path.read_text()


def test_process_failure_saves_html_cache_for_page_parse_error(tmp_path, monkeypatch):
    from shop.errors import PageParseError

    run = _run(monkeypatch, tmp_path)
    listing = _listing()
    run._adapters["HB"] = FakeAdapter(
        error=PageParseError("no product json-ld", html="<html>challenge</html>")
    )

    result = run.process(listing)

    assert not result.ok
    assert result.cache == f"cache/{listing.ref}.html"

    html_path = RUN_DIRS["cache"](run.run_id) / f"{listing.ref}.html"
    log_path = RUN_DIRS["cache"](run.run_id) / f"{listing.ref}.log"
    assert html_path.exists()
    assert log_path.exists()
    assert "challenge" in html_path.read_text()
