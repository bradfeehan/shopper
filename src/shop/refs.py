"""Stable, content-based listing refs derived from retailer + product handle."""

from __future__ import annotations

from urllib.parse import urlparse

from shop.types import RetailerId


def handle_from_url(url: str) -> str:
    path = urlparse(url).path.rstrip("/")
    if "/products/" not in path:
        msg = f"Not a product URL: {url}"
        raise ValueError(msg)
    return path.split("/products/")[-1]


def listing_ref(retailer: RetailerId, url: str) -> str:
    """e.g. l_HB_breeders-choice-30ltr"""
    return f"l_{retailer}_{handle_from_url(url)}"
