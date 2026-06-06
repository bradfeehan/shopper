"""Build CatalogEntry rows from JSON-LD product variants."""

from __future__ import annotations

from typing import Any

from shop.models import CatalogEntry


def _offer_price(offer: dict[str, Any]) -> float | None:
    price = offer.get("price")
    if price is not None:
        return round(float(price), 2)
    for spec in offer.get("priceSpecification") or []:
        if not isinstance(spec, dict) or spec.get("validForMemberTier"):
            continue
        spec_price = spec.get("price")
        if spec_price is not None:
            return round(float(spec_price), 2)
    return None


def _in_stock(offer: dict[str, Any]) -> bool:
    availability = offer.get("availability")
    if isinstance(availability, str):
        return "InStock" in availability
    return True


def catalog_entry_from_variant(
    variant: dict[str, Any],
    *,
    group_name: str | None = None,
) -> CatalogEntry | None:
    if not isinstance(variant, dict):
        return None
    offer = variant.get("offers")
    if not isinstance(offer, dict):
        return None
    url = offer.get("url") or variant.get("url")
    if not isinstance(url, str) or not url:
        return None
    price = _offer_price(offer)
    if price is None:
        return None
    sku = str(variant.get("sku") or "")
    name = str(variant.get("name") or group_name or "Product")
    size = variant.get("size")
    title = name
    if size and str(size).lower() not in name.lower():
        title = f"{name} {size}"
    handle = sku or url.rsplit("/", 1)[-1]
    return CatalogEntry(
        handle=handle,
        title=title,
        url=url.split("?")[0].split("#")[0],
        price=price,
        in_stock=_in_stock(offer),
    )
