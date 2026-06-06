# AGENTS.md

## Cursor Cloud specific instructions

### What this repo is

Filesystem-first **Python CLI** (`shop`) for comparing pet supply prices across Australian retailers. There is no web server or database — artifacts live under `data/` (gitignored).

### Prerequisites

- **uv** manages Python **3.14+** and the virtualenv (`.venv`). Run `export PATH="$HOME/.local/bin:$PATH"` if `uv` is not on PATH.
- **Chrome** is required for browser-backed retailers (Pet Stock `PS`, Budget Pet Products `BP`). HTTP-only retailers work without a visible browser.

### Standard commands

See `README.md` for full usage. Common dev commands:

| Task | Command |
|------|---------|
| Install deps | `uv sync` |
| Lint | `uv run ruff check src tests` |
| Typecheck | `uv run mypy` |
| Tests (offline, VCR) | `uv run pytest` |
| Bootstrap listings | `uv run shop init` |
| Full fetch + compare | `uv run shop run` |
| Compare latest run | `uv run shop compare` |
| Probe one URL | `uv run shop fetch <RETAILER> <URL>` |

### Non-obvious gotchas

- **`shop run` hits live retailer sites** and can take several minutes (62 listings). Exit code `1` = partial success (some listings failed); `2` = catastrophic.
- **Pet Circle (`PC`) uses `BrowserAdapter`** (minimized headed Chrome by default) because plain HTTP gets `403`/`429` from Cloudflare. Same browser session as PS/BP under `data/browser-profile/`.
- **Pytest blocks network by default** (`--record-mode=none --block-network` in `pyproject.toml`). Adapter E2E tests replay VCR cassettes under `tests/cassettes/`.
- **Ruff and mypy may report pre-existing issues** in the codebase; `pytest` (208 tests) is the reliable green check for CI-style validation.
- **Headed Chrome debugging**: `SHOP_BROWSER_HEADED=1` or `shop fetch --headed` (needs a display; default is minimized headed).

### Environment variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `SHOP_HTTP_ALLOW_NETWORK` | `1` (CLI) | Gate live HTTP |
| `SHOP_BROWSER_HEADED` | unset | `1` = visible Chrome |
| `SHOP_BROWSER_HEADLESS` | unset | `1` = force headless (often blocked by Cloudflare) |
