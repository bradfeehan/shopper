import pytest

from shop.config import (
    Discover,
    Product,
    ProductListing,
    ShippingPolicy,
    load_products,
    save_products,
)
from shop.config import (
    Retailer as ConfigRetailer,
)
from shop.discover import Report, Retailer
from shop.models import CatalogEntry


def _retailer_config() -> ConfigRetailer:
    return ConfigRetailer(
        name="Habitat Pets",
        domain="habitatpets.com.au",
        adapter="shopify",
        postcode="2000",
        shipping=ShippingPolicy(type="flat", amount=9.95),
    )


def _discover_product() -> Product:
    return Product(
        id="litter-test",
        name="Breeders Choice",
        category="litter",
        base_unit="L",
        discover=Discover(terms=["breeder", "choice", "litter"], exclude=["kitten"]),
        listings=[ProductListing(retailer="HB", url="https://example.com/known")],
    )


class FakeCatalogAdapter:
    retailer_id = "HB"

    def __init__(self) -> None:
        self.closed = False

    def iter_catalog(self):
        yield CatalogEntry(
            handle="known",
            title="Breeders Choice Cat Litter 30L",
            url="https://example.com/known",
            price=29.99,
            in_stock=True,
        )
        yield CatalogEntry(
            handle="new",
            title="Breeders Choice Cat Litter 10L",
            url="https://example.com/new",
            price=14.99,
            in_stock=True,
        )
        yield CatalogEntry(
            handle="kitten",
            title="Breeders Choice Kitten Litter 10L",
            url="https://example.com/kitten",
            price=9.99,
            in_stock=True,
        )
        yield CatalogEntry(
            handle="other",
            title="Unrelated Product",
            url="https://example.com/other",
            price=1.0,
            in_stock=True,
        )

    def close(self) -> None:
        self.closed = True


class FakeVariantAdapter:
    retailer_id = "PC"

    def __init__(self) -> None:
        self.closed = False
        self.seeds: list[str] = []

    def iter_variants(self, url: str):
        self.seeds.append(url)
        yield CatalogEntry(
            handle="fib0751",
            title="Breeders Choice Cat Litter 30L",
            url="https://example.com/product/litter/fib0751",
            price=33.49,
            in_stock=True,
        )
        yield CatalogEntry(
            handle="fib0751vo3x",
            title="Breeders Choice Cat Litter 3 x 30L",
            url="https://example.com/product/litter/fib0751vo3x",
            price=81.99,
            in_stock=True,
        )

    def close(self) -> None:
        self.closed = True


@pytest.mark.parametrize(
    ("title", "terms", "exclude", "expected"),
    [
        (
            "Breeders Choice Cat Litter 30L",
            ["breeder", "choice", "litter"],
            ["kitten", "dog"],
            True,
        ),
        (
            "Breeders Choice Plus Kitten Litter 10L",
            ["breeder", "choice", "litter"],
            ["kitten"],
            False,
        ),
        (
            "Hills Prescription Diet Cat t/d Dental Care Dry Food 3kg",
            ["hill", "prescription", "cat", "t/d"],
            ["dog", "wet"],
            True,
        ),
        (
            "Hills Prescription Diet Dog t/d Dental Care Dry Food 3kg",
            ["hill", "prescription", "cat", "t/d"],
            ["dog"],
            False,
        ),
        (
            "Royal Canin Indoor 7 Plus Adult Gravy Wet Cat Food Pouches",
            ["royal", "canin", "indoor", "7+", "gravy"],
            ["dog", "dry"],
            True,
        ),
    ],
)
def test_title_matches(title: str, terms: list[str], exclude: list[str], expected: bool) -> None:
    assert Retailer.title_matches(title, terms, exclude) is expected


def test_discover_report_format_text():
    report = Report(
        product_id="litter-test",
        product_name="Breeders Choice",
        retailer="HB",
        terms=("breeder", "choice", "litter"),
        exclude=("kitten",),
        configured=(
            CatalogEntry(
                handle="breeders-choice-30ltr",
                title="Breeders Choice Cat Litter 30L",
                url="https://example.com/30l",
                price=29.99,
                in_stock=True,
            ),
        ),
        candidates=(
            CatalogEntry(
                handle="breeders-choice-10ltr",
                title="Breeders Choice Plus 10L",
                url="https://example.com/10l",
                price=14.99,
                in_stock=False,
            ),
        ),
    )
    text = report.format_text()
    assert "=== Breeders Choice @ HB ===" in text
    assert "exclude: ['kitten']" in text
    assert "already in config (1):" in text
    assert "new candidates (1):" in text
    assert "https://example.com/10l" in text
    assert report.has_candidates


def test_discover_variants_splits_configured_and_candidates(monkeypatch):
    adapter = FakeCatalogAdapter()
    monkeypatch.setattr("shop.discover.get_adapter", lambda _id, _cfg: adapter)

    retailer = Retailer(id="HB", config=_retailer_config())
    configured, candidates = retailer.discover_variants(_discover_product())

    assert len(configured) == 1
    assert configured[0].url == "https://example.com/known"
    assert len(candidates) == 1
    assert candidates[0].url == "https://example.com/new"
    assert adapter.closed


def test_discover_variants_expands_seed_urls(monkeypatch):
    adapter = FakeVariantAdapter()
    monkeypatch.setattr("shop.discover.get_adapter", lambda _id, _cfg: adapter)

    product = Product(
        id="litter-test",
        name="Breeders Choice",
        category="litter",
        base_unit="L",
        discover=Discover(terms=["breeder", "choice", "litter"], exclude=["kitten"]),
        listings=[
            ProductListing(
                retailer="PC",
                url="https://example.com/product/litter/fib0751",
            )
        ],
    )

    retailer = Retailer(id="PC", config=_retailer_config())
    configured, candidates = retailer.discover_variants(product)

    assert len(configured) == 1
    assert configured[0].handle == "fib0751"
    assert len(candidates) == 1
    assert candidates[0].handle == "fib0751vo3x"
    assert adapter.seeds == ["https://example.com/product/litter"]
    assert adapter.closed


def test_apply_variants_appends_new_listings(tmp_path, monkeypatch):
    monkeypatch.setattr("shop.config.config_dir", lambda: tmp_path)
    product = _discover_product()
    save_products([product])

    retailer = Retailer(id="HB", config=_retailer_config())
    added = retailer.apply_variants(
        "litter-test",
        [
            CatalogEntry(
                handle="new",
                title="Breeders Choice Cat Litter 10L",
                url="https://example.com/new",
                price=14.99,
                in_stock=True,
            ),
            CatalogEntry(
                handle="known",
                title="Breeders Choice Cat Litter 30L",
                url="https://example.com/known",
                price=29.99,
                in_stock=True,
            ),
        ],
    )

    assert added == 1

    reloaded = load_products()
    assert len(reloaded) == 1
    urls = {lst.url for lst in reloaded[0].listings}
    assert urls == {"https://example.com/known", "https://example.com/new"}
