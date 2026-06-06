"""Adapter protocol and HTTP/Browser base classes."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from shop.config import Retailer
from shop.models import Fetch
from shop.types import RetailerId


@runtime_checkable
class RetailerAdapter(Protocol):
    retailer_id: RetailerId

    def fetch(self, url_or_sku: str) -> Fetch: ...

    def search(self, query: str) -> list[Fetch]: ...


class HttpAdapter:
    """Base for HTTP-only adapters."""

    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        self.retailer_id = retailer_id
        self.config = config
        self._client = httpx.Client(
            timeout=30.0,
            follow_redirects=True,
            headers={"User-Agent": "shop/0.1 (+personal price comparison)"},
        )

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def _get(self, url: str) -> httpx.Response:
        resp = self._client.get(url)
        resp.raise_for_status()
        return resp

    def close(self) -> None:
        self._client.close()


class BrowserAdapter:
    """Placeholder for Playwright tier — spike defers implementation."""

    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        self.retailer_id = retailer_id
        self.config = config

    def fetch(self, url_or_sku: str) -> Fetch:
        raise NotImplementedError(f"Browser adapter for {self.retailer_id} not yet implemented")

    def search(self, query: str) -> list[Fetch]:
        raise NotImplementedError(f"Browser adapter for {self.retailer_id} not yet implemented")
