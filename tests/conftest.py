"""Pytest configuration — network policy and VCR recording."""

from __future__ import annotations

import pytest

from shop.http import _ALLOW_ENV


@pytest.fixture(autouse=True)
def _http_network_policy(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Block httpx at transport layer (see also --block-network for socket-level guard)."""
    if request.node.get_closest_marker("allow_http") is not None:
        allow = True
    elif request.node.get_closest_marker("vcr") is not None:
        # VCR intercepts httpx; a block transport prevents replay. Recording needs live HTTP.
        allow = True
    else:
        allow = False
    monkeypatch.setenv(_ALLOW_ENV, "1" if allow else "0")


@pytest.fixture(scope="module")
def vcr_config() -> dict[str, object]:
    # Cassette dir defaults to tests/cassettes/<module>/ — don't override; rewrite
    # deletes via that path and must match where recordings are stored.
    return {
        "match_on": ["method", "scheme", "host", "port", "path", "query"],
        "filter_headers": ["user-agent"],
        "decode_compressed_response": True,
    }


def pytest_recording_configure(config: pytest.Config, vcr: object) -> None:
    """Skip catalog pagination — product .json omits `available`, but full crawl is huge."""
    from vcr.request import Request

    def before_record_request(request: Request) -> Request | None:
        if request.path.endswith("/products.json") or "/products.json?" in request.path:
            return None
        return request

    vcr.before_record_request = before_record_request  # type: ignore[attr-defined]
