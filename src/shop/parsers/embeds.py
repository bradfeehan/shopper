"""Extract structured data embedded in retailer product page HTML."""

from __future__ import annotations

import json
import re
from typing import Any, cast

_LD_JSON_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)
_NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',
    re.DOTALL,
)


def extract_json_ld(html: str, type_: str) -> dict[str, Any] | None:
    """Return the first JSON-LD object matching ``@type`` (e.g. ``Product``)."""
    for match in _LD_JSON_RE.finditer(html):
        data = cast(dict[str, Any], json.loads(match.group(1)))
        if data.get("@type") == type_:
            return data
    return None


def extract_next_data(html: str) -> dict[str, Any] | None:
    """Return parsed ``__NEXT_DATA__`` script payload, or ``None`` if absent."""
    match = _NEXT_DATA_RE.search(html)
    if not match:
        return None
    return cast(dict[str, Any], json.loads(match.group(1)))


def extract_script_json(html: str, script_id: str) -> dict[str, Any] | None:
    """Return parsed JSON from ``<script id="...">``, or ``None`` if absent."""
    pattern = re.compile(
        rf'<script id="{re.escape(script_id)}"[^>]*>(.*?)</script>',
        re.DOTALL,
    )
    match = pattern.search(html)
    if not match:
        return None
    return cast(dict[str, Any], json.loads(match.group(1)))
