"""Shared Rich consoles — stdout for reports, stderr for hints and logs."""

from __future__ import annotations

from rich.console import Console

out_console = Console()
err_console = Console(stderr=True)
