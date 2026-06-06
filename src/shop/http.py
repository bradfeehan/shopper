"""HTTP client factory — single entry point for outbound requests."""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

_USER_AGENT = "shop/0.1 (+personal price comparison)"
_ALLOW_ENV = "SHOP_HTTP_ALLOW_NETWORK"

logger = logging.getLogger(__name__)


class NetworkBlockedError(RuntimeError):
    """Raised when a test or tool attempts live HTTP without permission."""


class _BlockNetworkTransport(httpx.BaseTransport):
    def handle_request(self, request: httpx.Request) -> httpx.Response:
        msg = f"HTTP blocked: {request.method} {request.url}"
        logger.warning(msg)
        raise NetworkBlockedError(msg)


def http_allowed() -> bool:
    """True when live HTTP is permitted (CLI default; tests set explicitly)."""
    return os.environ.get(_ALLOW_ENV, "1") == "1"


def create_http_client(**kwargs: Any) -> httpx.Client:
    """Create an httpx client; uses a blocking transport when HTTP is disallowed."""
    allowed = http_allowed()
    logger.debug("creating httpx client (network_allowed=%s)", allowed)
    if not allowed and "transport" not in kwargs:
        kwargs["transport"] = _BlockNetworkTransport()
    return httpx.Client(
        timeout=kwargs.pop("timeout", 30.0),
        follow_redirects=kwargs.pop("follow_redirects", True),
        headers=kwargs.pop("headers", {"User-Agent": _USER_AGENT}),
        **kwargs,
    )
