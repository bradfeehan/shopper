"""My Pet Warehouse — redirects to PetO (BigCommerce); GraphQL for variant prices."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

from shop.adapters.base import HttpAdapter
from shop.adapters.registry import register
from shop.config import Retailer
from shop.models import Fetch
from shop.offers import default_offers
from shop.types import RetailerId

_PETO_BASE = "https://peto.com.au"
_GST_MULTIPLIER = 1.1
_JWT_RE = re.compile(r"(eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)")
_BCDATA_RE = re.compile(r"var BCData = ({.*?});\s*</script>", re.DOTALL)

_VARIANTS_QUERY = """
query Product($path: String!) {
  site {
    route(path: $path) {
      node {
        ... on Product {
          name
          variants(first: 50) {
            edges {
              node {
                sku
                mpn
                isPurchasable
                prices {
                  price { value }
                  basePrice { value }
                  salePrice { value }
                  retailPrice { value }
                }
                options(first: 5) {
                  edges {
                    node {
                      displayName
                      values(first: 5) {
                        edges { node { label } }
                      }
                    }
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""


def _path_from_url(url: str) -> str:
    path = urlparse(url).path
    if not path.endswith("/"):
        path = f"{path}/"
    return path


def _variant_hint_from_url(url: str) -> tuple[str | None, str | None]:
    params = parse_qs(urlparse(url).query)
    mpn = params.get("mpn", [None])[0]
    sku = params.get("sku", [None])[0]
    return mpn, sku


def _with_tax(ex_gst: float) -> float:
    return round(ex_gst * _GST_MULTIPLIER, 2)


def _variant_labels(variant: dict[str, Any]) -> list[str]:
    labels: list[str] = []
    for edge in variant.get("options", {}).get("edges", []):
        for value_edge in edge.get("node", {}).get("values", {}).get("edges", []):
            label = value_edge.get("node", {}).get("label")
            if label:
                labels.append(str(label))
    return labels


def _variant_price(variant: dict[str, Any]) -> tuple[float, float | None]:
    prices = variant.get("prices", {})
    sale = prices.get("salePrice")
    base = prices.get("basePrice") or prices.get("price")
    sale_val = float(sale["value"]) if sale and sale.get("value") is not None else None
    base_val = float(base["value"]) if base and base.get("value") is not None else 0.0
    if sale_val is not None and sale_val < base_val:
        return _with_tax(sale_val), _with_tax(base_val)
    return _with_tax(base_val), None


@register("mypetwarehouse")
class MypetwarehouseAdapter(HttpAdapter):
    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        super().__init__(retailer_id, config)
        self.base_url = f"https://{config.domain}"

    @property
    def catalog_base_url(self) -> str:
        return self.base_url

    def _storefront_token(self, html: str) -> str:
        match = _JWT_RE.search(html)
        if not match:
            msg = "Storefront API token not found on page"
            raise ValueError(msg)
        return match.group(1)

    def _bc_attributes(self, html: str) -> dict[str, Any]:
        match = _BCDATA_RE.search(html)
        if not match:
            return {}
        data = json.loads(match.group(1))
        attrs = data.get("product_attributes")
        return attrs if isinstance(attrs, dict) else {}

    def _gql_variants(self, token: str, path: str) -> tuple[str, list[dict[str, Any]]]:
        resp = self._client.post(
            f"{_PETO_BASE}/graphql",
            json={"query": _VARIANTS_QUERY, "variables": {"path": path}},
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        resp.raise_for_status()
        payload = resp.json()
        node = payload.get("data", {}).get("site", {}).get("route", {}).get("node", {})
        name = str(node.get("name") or "")
        edges = node.get("variants", {}).get("edges", [])
        variants = [edge["node"] for edge in edges if isinstance(edge.get("node"), dict)]
        return name, variants

    def _select_variant(
        self,
        variants: list[dict[str, Any]],
        *,
        mpn: str | None,
        sku: str | None,
        bc_attrs: dict[str, Any],
    ) -> dict[str, Any]:
        if not variants:
            msg = "No variants returned from storefront GraphQL"
            raise ValueError(msg)

        for key, value in (("mpn", mpn), ("sku", sku)):
            if value:
                for variant in variants:
                    if str(variant.get(key) or "") == value:
                        return variant

        for key in ("mpn", "sku"):
            hint = bc_attrs.get(key)
            if hint:
                for variant in variants:
                    if str(variant.get(key) or "") == str(hint):
                        return variant

        if len(variants) == 1:
            return variants[0]

        msg = "Multiple variants available; specify ?mpn= or ?sku= in the listing URL"
        raise ValueError(msg)

    def _parse_product(
        self,
        *,
        url: str,
        product_name: str,
        variant: dict[str, Any],
        bc_attrs: dict[str, Any],
    ) -> Fetch:
        labels = _variant_labels(variant)
        price, was_from_gql = _variant_price(variant)
        bc_price = bc_attrs.get("price", {}) if bc_attrs else {}
        bc_with_tax = bc_price.get("with_tax", {})
        bc_non_sale = bc_price.get("non_sale_price_with_tax", {})
        bc_sale = bc_price.get("sale_price_with_tax", {})

        if (
            str(variant.get("mpn") or "") == str(bc_attrs.get("mpn") or "")
            or str(variant.get("sku") or "") == str(bc_attrs.get("sku") or "")
        ):
            if bc_with_tax.get("value") is not None:
                price = round(float(bc_with_tax["value"]), 2)
            bc_was = bc_non_sale.get("value")
            bc_sale_val = bc_sale.get("value")
            if bc_was and bc_sale_val and float(bc_was) > float(bc_sale_val):
                was_from_gql = round(float(bc_was), 2)
                price = round(float(bc_sale_val), 2)

        on_special = bool(was_from_gql and was_from_gql > price)
        was_price = was_from_gql if on_special else None
        title = product_name
        pack_text = f"{title} {' '.join(labels)}".strip() if labels else title
        in_stock = bool(variant.get("isPurchasable", True))
        if bc_attrs.get("instock") is not None and (
            str(variant.get("mpn") or "") == str(bc_attrs.get("mpn") or "")
            or str(variant.get("sku") or "") == str(bc_attrs.get("sku") or "")
        ):
            in_stock = bool(bc_attrs["instock"])

        return Fetch(
            retailer=self.retailer_id,
            url=url,
            sku=str(variant.get("sku") or variant.get("mpn") or ""),
            title=title,
            price=price,
            in_stock=in_stock,
            on_special=on_special,
            was_price=was_price,
            weight_grams=None,
            pack_text=pack_text,
            offers=default_offers(price),
            source="mypetwarehouse-peto-graphql",
        )

    def fetch(self, url_or_sku: str) -> Fetch:
        if url_or_sku.startswith("http"):
            url = url_or_sku
        else:
            url = f"{self.base_url}/{url_or_sku.lstrip('/')}"

        mpn, sku = _variant_hint_from_url(url)
        resp = self._get(url)
        final_url = str(resp.url).split("?")[0]
        if not final_url.endswith("/"):
            final_url = f"{final_url}/"

        token = self._storefront_token(resp.text)
        bc_attrs = self._bc_attributes(resp.text)
        product_name, variants = self._gql_variants(token, _path_from_url(final_url))
        variant = self._select_variant(variants, mpn=mpn, sku=sku, bc_attrs=bc_attrs)
        return self._parse_product(
            url=url,
            product_name=product_name,
            variant=variant,
            bc_attrs=bc_attrs,
        )
