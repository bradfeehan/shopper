"""Human-readable summaries for HTTP client failures."""

from __future__ import annotations

import httpx

try:
    from tenacity import RetryError
except ImportError:  # pragma: no cover
    RetryError = ()  # type: ignore[misc, assignment]


def request_error_root(exc: BaseException) -> BaseException:
    """Unwrap tenacity RetryError to the last attempt's exception."""
    if isinstance(exc, RetryError) and exc.last_attempt.failed:
        inner = exc.last_attempt.exception()
        if inner is not None:
            return inner
    return exc


def request_error_summary(exc: BaseException) -> str:
    """Short message for logs (status line, URL, or exception type)."""
    root = request_error_root(exc)
    if isinstance(root, httpx.HTTPStatusError):
        response = root.response
        return (
            f"HTTP {response.status_code} {response.reason_phrase} "
            f"for {response.request.method} {response.request.url}"
        )
    if isinstance(root, httpx.RequestError) and root.request is not None:
        return f"{type(root).__name__} for {root.request.method} {root.request.url}"
    return f"{type(root).__name__}: {root}"
