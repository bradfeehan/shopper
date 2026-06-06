"""CLI logging bootstrap — RichHandler on stderr, Rich tracebacks on crash."""

from __future__ import annotations

import logging

from rich.logging import RichHandler
from rich.traceback import install

from shop.console import err_console

_NOISY_LOGGERS = ("httpx", "httpcore", "nodriver", "websockets")


def setup_logging(*, verbose: bool = False, debug: bool = False) -> None:
    install(show_locals=True)

    level = logging.DEBUG if debug else (logging.INFO if verbose else logging.WARNING)
    handler = RichHandler(
        console=err_console,
        rich_tracebacks=True,
        tracebacks_show_locals=True,
        show_path=debug,
        markup=False,
    )
    logging.basicConfig(level=level, handlers=[handler], format="%(message)s", force=True)
    for name in _NOISY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)


def apply_logging(
    ctx: object | None = None,
    *,
    verbose: bool = False,
    debug: bool = False,
) -> None:
    """Configure logging, merging flags from Typer context chain and local options."""
    v, d = verbose, debug
    current = ctx
    while current is not None:
        obj = getattr(current, "obj", None)
        if obj:
            v = v or obj.get("verbose", False)
            d = d or obj.get("debug", False)
        current = getattr(current, "parent", None)
    setup_logging(verbose=v, debug=d)
