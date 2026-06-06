"""Extract structured data embedded in retailer product page HTML."""

from __future__ import annotations

import json
import re
from typing import Any, cast

_LD_JSON_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',
    re.DOTALL,
)

_CLOUDFLARE_MARKERS = (
    "just a moment",
    "cf-challenge",
    "challenge-platform",
    "checking your browser",
    "attention required",
    "cf-browser-verification",
)


def _find_json_ld_type(data: object, type_: str) -> dict[str, Any] | None:
    if not isinstance(data, dict):
        return None
    node_type = data.get("@type")
    if node_type == type_ or (isinstance(node_type, list) and type_ in node_type):
        return cast(dict[str, Any], data)
    graph = data.get("@graph")
    if isinstance(graph, list):
        for item in graph:
            hit = _find_json_ld_type(item, type_)
            if hit is not None:
                return hit
    return None


def _json_ld_types(data: object) -> list[str]:
    if not isinstance(data, dict):
        return []
    types: list[str] = []
    node_type = data.get("@type")
    if isinstance(node_type, str):
        types.append(node_type)
    elif isinstance(node_type, list):
        types.extend(str(item) for item in node_type)
    graph = data.get("@graph")
    if isinstance(graph, list):
        for item in graph:
            types.extend(_json_ld_types(item))
    return types


def _page_title(html: str) -> str | None:
    match = _TITLE_RE.search(html)
    if not match:
        return None
    return re.sub(r"\s+", " ", match.group(1)).strip()[:160]


def page_title(html: str) -> str | None:
    """Visible ``<title>`` text, if present."""
    return _page_title(html)


def is_active_cloudflare_challenge(html: str) -> bool:
    """True only for an in-progress Cloudflare interstitial (not CDN hints on real pages)."""
    title = (page_title(html) or "").lower()
    if "just a moment" in title or "attention required" in title:
        return True
    lower = html.lower()
    if len(html.strip()) < 3000 and "checking your browser" in lower:
        return True
    if len(html.strip()) < 3000 and any(
        marker in lower for marker in ("cf-browser-verification", "cf-challenge-running")
    ):
        return True
    return False


def is_cloudflare_challenge(html: str) -> bool:
    """Broad Cloudflare signal check (diagnostics); prefer :func:`is_active_cloudflare_challenge`."""
    if is_active_cloudflare_challenge(html):
        return True
    lower = html.lower()
    return any(marker in lower for marker in _CLOUDFLARE_MARKERS)


_BLANK_PAGE_RE = re.compile(
    r"^<html><head></head><body(?:></body>|/>)</html>$",
    re.IGNORECASE,
)


def is_blank_page(html: str) -> bool:
    """True when the browser has not rendered meaningful content yet."""
    stripped = html.strip()
    if _BLANK_PAGE_RE.match(re.sub(r"\s+", "", stripped.lower())):
        return True
    if _page_title(html) is not None:
        return False
    if "application/ld+json" in stripped.lower():
        return False
    return len(stripped) < 200


def is_page_ready(html: str) -> bool:
    """True when HTML looks like a loaded page we can parse."""
    if is_blank_page(html):
        return False
    if is_active_cloudflare_challenge(html):
        return False
    if "application/ld+json" in html.lower():
        return True
    if len(html.strip()) > 2000:
        return True
    title = page_title(html)
    return title is not None and len(html.strip()) >= 200


def _page_signals(html: str) -> list[str]:
    lower = html.lower()
    signals: list[str] = []
    for marker in _CLOUDFLARE_MARKERS:
        if marker in lower:
            signals.append(f"cloudflare:{marker}")
    if len(html.strip()) < 500:
        signals.append("suspiciously_short")
    if "application/ld+json" not in lower:
        signals.append("no_ld_json_script_tag")
    if "<html" not in lower:
        signals.append("missing_html_root")
    return signals


def _scan_json_ld(html: str) -> tuple[list[str], list[str], int]:
    """Return (types_found, parse_errors, block_count)."""
    types_found: list[str] = []
    parse_errors: list[str] = []
    block_count = 0
    for index, match in enumerate(_LD_JSON_RE.finditer(html), start=1):
        block_count += 1
        raw = match.group(1).strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            preview = raw[:80].replace("\n", " ")
            parse_errors.append(f"block#{index}: {exc.msg} at pos {exc.pos} ({preview!r}…)")
            continue
        for node_type in _json_ld_types(data):
            if node_type not in types_found:
                types_found.append(node_type)
    return types_found, parse_errors, block_count


def format_json_ld_failure(
    html: str,
    *,
    url: str,
    want_type: str = "Product",
) -> str:
    """Build a multi-line explanation when JSON-LD extraction fails."""
    title = _page_title(html)
    signals = _page_signals(html)
    types_found, parse_errors, block_count = _scan_json_ld(html)

    lines = [
        f"No {want_type} JSON-LD at {url}",
        f"html_bytes={len(html.encode('utf-8', errors='replace'))}",
        f"title={title!r}" if title else "title=(missing)",
        f"ld_json_blocks={block_count}",
    ]
    if types_found:
        lines.append(f"json_ld_types={types_found}")
    else:
        lines.append("json_ld_types=(none parsed)")
    if parse_errors:
        lines.append(f"json_ld_parse_errors={parse_errors}")
    if signals:
        lines.append(f"page_signals={signals}")
    if any(sig.startswith("cloudflare:") for sig in signals):
        lines.append(
            "hint: page looks like a bot challenge — warm data/browser-profile in Chrome "
            "or retry later"
        )
    elif block_count == 0:
        lines.append(
            "hint: no application/ld+json scripts in HTML — browser may have returned a "
            "block/challenge page instead of the product"
        )
    elif types_found and want_type not in types_found:
        lines.append(
            f"hint: JSON-LD present but no @type {want_type!r} — page template may have changed"
        )
    return "\n".join(lines)


def extract_json_ld(html: str, type_: str) -> dict[str, Any] | None:
    """Return the first JSON-LD object matching ``@type`` (e.g. ``Product``)."""
    for match in _LD_JSON_RE.finditer(html):
        try:
            data = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
        found = _find_json_ld_type(data, type_)
        if found is not None:
            return found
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
