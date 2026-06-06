"""Domain errors with optional diagnostic payloads."""

from __future__ import annotations


class PageParseError(ValueError):
    """HTML fetched but could not be parsed into the expected structure."""

    def __init__(self, message: str, *, html: str | None = None) -> None:
        super().__init__(message)
        self.html = html
