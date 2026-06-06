"""nodriver import helpers — Python 3.14 encoding fix and lazy import."""

from __future__ import annotations

import importlib
import importlib.util
from pathlib import Path
from typing import Any


def ensure_nodriver_importable() -> None:
    """Patch nodriver 0.50.x CDP stubs that use non-UTF-8 ± on Python 3.14+."""
    spec = importlib.util.find_spec("nodriver")
    if spec is None or not spec.origin:
        return
    network_py = Path(spec.origin).parent / "cdp" / "network.py"
    if not network_py.exists():
        return
    data = network_py.read_bytes()
    if b"\xb1Inf" not in data:
        return
    network_py.write_bytes(data.replace(b"(\xb1Inf)", b"(+/-Inf)"))
    importlib.invalidate_caches()


def import_nodriver() -> Any:
    ensure_nodriver_importable()
    return importlib.import_module("nodriver")
