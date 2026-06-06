"""URL canonicalization for discovery — seeds, dedup, and configured matching."""

from __future__ import annotations

from urllib.parse import urlparse

from shop.adapters.shopify import _handle_from_url
from shop.types import RetailerId


def _petstock_base_handle(handle: str) -> str:
    if "-variant-" in handle:
        return handle.rsplit("-variant-", 1)[0]
    return handle


def normalize_listing_url(url: str) -> str:
    """Lowercase path match key (no fragment, trimmed trailing slash)."""
    parsed = urlparse(url.split("#")[0].strip())
    path = parsed.path.rstrip("/").lower()
    host = parsed.netloc.lower()
    return f"{parsed.scheme}://{host}{path}" if path else url.strip().lower()


def listing_url_known(entry_url: str, known_urls: set[str]) -> bool:
    return any(
        normalize_listing_url(entry_url) == normalize_listing_url(known)
        for known in known_urls
    )


def discovery_seed_url(url: str, retailer_id: RetailerId) -> str:
    """Canonical fetch URL for variant expansion (one seed per product page)."""
    parsed = urlparse(url.split("#")[0].strip())
    path = parsed.path.rstrip("/")
    origin = f"{parsed.scheme}://{parsed.netloc}"

    if retailer_id == "PC":
        parts = path.strip("/").split("/")
        if len(parts) >= 2 and parts[0] == "product":
            return f"{origin}/product/{parts[1]}"
        return url.split("?")[0].split("#")[0]

    if retailer_id == "PO":
        base = f"{origin}{path}/"
        return base

    if retailer_id == "SD":
        if not path.endswith("/"):
            path = f"{path}/"
        return f"{origin}{path}"

    if retailer_id == "PS" and "/products/" in path:
        handle = _handle_from_url(url)
        base = _petstock_base_handle(handle)
        return f"{origin}/products/{base}"

    return url.split("?")[0].split("#")[0].rstrip("/")


def discovery_seed_urls(urls: list[str], retailer_id: RetailerId) -> list[str]:
    seen: set[str] = set()
    seeds: list[str] = []
    for url in urls:
        seed = discovery_seed_url(url, retailer_id)
        key = normalize_listing_url(seed)
        if key in seen:
            continue
        seen.add(key)
        seeds.append(seed)
    return seeds
