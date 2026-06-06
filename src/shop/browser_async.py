"""Background asyncio loop for sync callers using nodriver."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Coroutine
from typing import Any, TypeVar

_T = TypeVar("_T")


class AsyncLoop:
    """Run coroutines from sync code on a dedicated thread loop."""

    def __init__(self) -> None:
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._loop.run_forever,
            name="shop-nodriver",
            daemon=True,
        )
        self._thread.start()

    def run(self, coro: Coroutine[Any, Any, _T], *, timeout: float = 120) -> _T:
        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        return future.result(timeout=timeout)

    def close(self) -> None:
        if self._loop.is_running():
            self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=5)
