import httpx
import pytest
from tenacity import RetryError, retry, stop_after_attempt

from shop.http_errors import request_error_root, request_error_summary


def test_request_error_summary_http_status() -> None:
    request = httpx.Request("GET", "https://example.com/products.json")
    response = httpx.Response(429, request=request)
    exc = httpx.HTTPStatusError("rate limited", request=request, response=response)

    summary = request_error_summary(exc)

    assert "HTTP 429 Too Many Requests" in summary
    assert "GET https://example.com/products.json" in summary
    assert request_error_root(exc) is exc


def test_request_error_summary_unwraps_retry_error() -> None:
    request = httpx.Request("GET", "https://shop.example/products/1.json")
    response = httpx.Response(503, request=request)
    root = httpx.HTTPStatusError("unavailable", request=request, response=response)

    @retry(stop=stop_after_attempt(1), reraise=False)
    def _fail() -> None:
        raise root

    with pytest.raises(RetryError) as err:
        _fail()

    summary = request_error_summary(err.value)
    assert "HTTP 503 Service Unavailable" in summary
    assert request_error_root(err.value) is root
