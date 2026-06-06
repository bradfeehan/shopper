from shop.discovery_urls import (
    discovery_seed_url,
    discovery_seed_urls,
    listing_url_known,
    normalize_listing_url,
)


def test_normalize_listing_url_strips_query_and_slash() -> None:
    a = "https://www.petcircle.com.au/product/foo/bar/"
    b = "https://www.petcircle.com.au/product/foo/bar?x=1"
    assert normalize_listing_url(a) == normalize_listing_url(b)


def test_listing_url_known_case_insensitive() -> None:
    known = {"https://www.Petstock.com.au/products/foo-variant-1/"}
    assert listing_url_known(
        "https://www.petstock.com.au/products/foo-variant-1",
        known,
    )


def test_discovery_seed_pc_collapses_skus() -> None:
    url = "https://www.petcircle.com.au/product/breeders-choice-cat-litter/fib0751"
    assert discovery_seed_url(url, "PC") == (
        "https://www.petcircle.com.au/product/breeders-choice-cat-litter"
    )


def test_discovery_seed_ps_strips_variant_suffix() -> None:
    url = (
        "https://www.petstock.com.au/products/"
        "breeders-choice-recycled-paper-cat-litter-variant-132214000002"
    )
    assert discovery_seed_url(url, "PS") == (
        "https://www.petstock.com.au/products/breeders-choice-recycled-paper-cat-litter"
    )


def test_discovery_seed_urls_dedupes() -> None:
    urls = [
        "https://www.petcircle.com.au/product/foo/fib001",
        "https://www.petcircle.com.au/product/foo/fib002",
    ]
    assert discovery_seed_urls(urls, "PC") == ["https://www.petcircle.com.au/product/foo"]
