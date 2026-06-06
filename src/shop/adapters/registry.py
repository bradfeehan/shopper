"""Adapter registration and lookup by config ``adapter`` name."""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable
from functools import cache
from typing import TypeVar, cast

from shop.adapters.base import HttpAdapter, RetailerAdapter
from shop.config import Retailer
from shop.types import RetailerId

T = TypeVar("T", bound=type[HttpAdapter])

_adapters: dict[str, type[HttpAdapter]] = {}


def register(name: str) -> Callable[[T], T]:
    """Register an adapter class under a config ``adapter`` name."""

    def deco(cls: T) -> T:
        _adapters[name] = cls
        return cls

    return deco


def get_adapter(retailer_id: RetailerId, config: Retailer) -> RetailerAdapter:
    cls = _registry().get(config.adapter)
    if cls is None:
        msg = f"No adapter registered for {config.adapter!r} (retailer {retailer_id})"
        raise ValueError(msg)
    return cast(RetailerAdapter, cls(retailer_id, config))


_SKIP_ADAPTER_MODULES = frozenset({"base", "registry"})


@cache
def _registry() -> dict[str, type[HttpAdapter]]:
    """Discover adapter modules once; return name → class registry."""
    import shop.adapters as package

    for info in pkgutil.iter_modules(package.__path__):
        if info.name in _SKIP_ADAPTER_MODULES:
            continue
        importlib.import_module(f"{package.__name__}.{info.name}")
    return _adapters
