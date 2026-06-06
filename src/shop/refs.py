"""Stable, content-based listing refs derived from retailer + product handle."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from shop.types import RetailerId


def handle_from_url(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path.rstrip("/")

    if "/products/" in path:
        return path.split("/products/")[-1]

    parts = [part for part in path.strip("/").split("/") if part]

    if parts and parts[0] == "product":
        if len(parts) == 2:
            return parts[1]
        if len(parts) >= 3:
            return f"{parts[1]}-{parts[2].split('?')[0]}"

    if parts and parts[0] == "p":
        if len(parts) == 2:
            return parts[1]
        if len(parts) >= 3:
            return f"{parts[1]}-{parts[2]}"

    if len(parts) >= 3 and parts[0] == "shop" and parts[1] == "item":
        return parts[2]

    mpn = parse_qs(parsed.query).get("mpn", [None])[0]
    if mpn:
        slug = parts[-1] if parts else "unknown"
        return f"{slug}-mpn{mpn}"

    if parts:
        return parts[-1]

    msg = f"Not a product URL: {url}"
    raise ValueError(msg)


def listing_ref(retailer: RetailerId, url: str) -> str:
    """e.g. l_HB_breeders-choice-30ltr"""
    return f"l_{retailer}_{handle_from_url(url)}"
