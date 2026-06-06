"""Adapter protocol and HTTP/Browser base classes."""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, Literal, Protocol, runtime_checkable

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from shop.config import Retailer, project_root
from shop.http import create_http_client
from shop.models import Fetch
from shop.types import RetailerId

if TYPE_CHECKING:
    from playwright.sync_api import BrowserContext, Playwright, Route

logger = logging.getLogger(__name__)

_PageWaitUntil = Literal["commit", "domcontentloaded", "load", "networkidle"]

_BROWSER_PROFILE_DIR = project_root() / "data" / "browser-profile"

# Ads, analytics, and other third-party junk — keep page HTML, skip heavy assets.
_BLOCK_RESOURCE_TYPES = frozenset({"image", "media", "font"})
_BLOCK_URL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"googletagmanager\.com"),
    re.compile(r"google-analytics\.com"),
    re.compile(r"googleadservices\.com"),
    re.compile(r"doubleclick\.net"),
    re.compile(r"facebook\.net"),
    re.compile(r"connect\.facebook\.net"),
    re.compile(r"hotjar\.com"),
    re.compile(r"clarity\.ms"),
    re.compile(r"segment\.io"),
    re.compile(r"segment\.com"),
    re.compile(r"optimizely\.com"),
    re.compile(r"newrelic\.com"),
    re.compile(r"nr-data\.net"),
    re.compile(r"sentry\.io"),
    re.compile(r"bugsnag\.com"),
    re.compile(r"taboola\.com"),
    re.compile(r"outbrain\.com"),
    re.compile(r"criteo\.com"),
    re.compile(r"adservice\.google"),
)

_STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
"""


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
        self._client = create_http_client()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def _get(self, url: str) -> httpx.Response:
        logger.debug("HTTP GET %s (%s)", url, self.retailer_id)
        resp = self._client.get(url)
        logger.debug("HTTP %s %s -> %d", resp.request.method, url, resp.status_code)
        resp.raise_for_status()
        return resp

    def close(self) -> None:
        logger.debug("closing HTTP client for %s", self.retailer_id)
        self._client.close()


class BrowserAdapter:
    """Playwright base for Cloudflare-protected retailers.

    Subclasses implement ``fetch`` / ``search`` by calling ``fetch_html`` and parsing
    the returned markup. Uses a persistent Chromium profile under ``data/browser-profile/``
    so Cloudflare clearance cookies survive across runs.
    """

    def __init__(self, retailer_id: RetailerId, config: Retailer) -> None:
        self.retailer_id = retailer_id
        self.config = config
        self._playwright: Playwright | None = None
        self._context: BrowserContext | None = None
        self._block_url_patterns: tuple[re.Pattern[str], ...] = _BLOCK_URL_PATTERNS

    @property
    def browser_profile_dir(self) -> str:
        return str(_BROWSER_PROFILE_DIR)

    def _should_block(self, route: Route) -> bool:
        if route.request.resource_type in _BLOCK_RESOURCE_TYPES:
            return True
        url = route.request.url
        return any(pattern.search(url) for pattern in self._block_url_patterns)

    def _handle_route(self, route: Route) -> None:
        if self._should_block(route):
            route.abort()
        else:
            route.continue_()

    def _ensure_context(self) -> BrowserContext:
        if self._context is not None:
            return self._context

        from playwright.sync_api import sync_playwright

        _BROWSER_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        logger.info("launching browser context for %s", self.retailer_id)
        playwright = sync_playwright().start()
        try:
            context = playwright.chromium.launch_persistent_context(
                user_data_dir=self.browser_profile_dir,
                headless=True,
                locale="en-AU",
                timezone_id="Australia/Sydney",
                viewport={"width": 1280, "height": 720},
                args=["--disable-blink-features=AutomationControlled"],
            )
        except Exception:
            playwright.stop()
            raise
        context.add_init_script(_STEALTH_INIT_SCRIPT)
        context.route("**/*", self._handle_route)
        self._playwright = playwright
        self._context = context
        self._on_context_ready(context)
        return self._context

    def _on_context_ready(self, context: BrowserContext) -> None:
        """Hook for subclasses to add per-retailer init scripts or routes."""

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def fetch_html(
        self,
        url: str,
        *,
        wait_until: _PageWaitUntil = "domcontentloaded",
    ) -> str:
        """Load ``url`` in a headless browser and return page HTML."""
        logger.debug("browser fetch %s (%s)", url, self.retailer_id)
        context = self._ensure_context()
        page = context.new_page()
        try:
            page.goto(url, wait_until=wait_until, timeout=30_000)
            return page.content()
        finally:
            page.close()

    def fetch(self, url_or_sku: str) -> Fetch:
        raise NotImplementedError(f"Browser adapter for {self.retailer_id} not yet implemented")

    def search(self, query: str) -> list[Fetch]:
        raise NotImplementedError(f"Browser adapter for {self.retailer_id} not yet implemented")

    def close(self) -> None:
        if self._context is not None or self._playwright is not None:
            logger.debug("closing browser for %s", self.retailer_id)
        if self._context is not None:
            self._context.close()
            self._context = None
        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None
