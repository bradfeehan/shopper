import pytest

from shop.discover import Report, Retailer
from shop.models import CatalogEntry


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
