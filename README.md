# Shop — Pet Supplies Value Comparator

Filesystem-first Python CLI for comparing pet supply prices across Australian retailers. A scheduled `shop run` fetches everything and writes artifacts to disk; an agent reads failures and wraps up.

## Quick start

```bash
uv sync
uv run shop init          # materialize listings from config
uv run shop discover HB litter-breeders-choice   # find pack variants (dry run)
uv run shop discover HB --all --apply --run      # add new variants + fetch all
uv run shop run           # fetch all configured listings
uv run shop compare       # rank pack options per product
uv run shop run status
uv run shop results
```

## Spike status

This spike validates:

- uv project scaffold (Python 3.13+, ruff, pytest)
- Pydantic models + YAML config loading
- Filesystem data layer (`data/listings/`, `data/runs/`, `data/history/`)
- Generic Shopify adapter (Habitat Pets) + Pet Stock browser adapter (`www.petstock.com.au` / `__NEXT_DATA__`)
- `shop run` kickstarter with continue-on-failure + `run.json` manifest
- Pack normalization with unit tests

**Discover:** `shop discover <retailer> <product-id>` finds pack variants using `discover.terms` / `discover.exclude` in `config/products.yaml`. HB crawls Shopify `/products.json`; PS expands variants from seeded product pages via browser. PC, PB, and SD expand all SKUs from configured product-page seeds; PC also searches when needed. Pass `--apply` to append new URLs, then `shop init` and `shop run`.

**Report model:** `shop.report` builds a `ComparisonReport` dataclass; `TextReportFormatter` renders CLI output. Add `MarkdownReportFormatter` later for `reports/*.md`.

Dev install is editable (`uv sync`); code changes apply without reinstall.

**HTTP in tests:** adapters use `shop.http.create_http_client()`. Pytest defaults block network (`--record-mode=none --block-network`); `@pytest.mark.vcr` tests replay cassettes. Re-record: `--record-mode=rewrite` (socket unblocked while recording).

**VCR tests:** `tests/test_adapter_fetch.py` replays recorded HTTP for all 12 configured listings (HB product JSON; PS product JSON + public page for subscriptions). Cassettes live in `tests/cassettes/test_adapter_fetch/`.

Re-record after site changes (`once` only creates *missing* cassettes; use `rewrite` to replace existing):

```bash
uv run pytest tests/test_adapter_fetch.py --record-mode=rewrite
```

**Browser tier (started):** shared `BrowserAdapter` in `adapters/base.py` — persistent `data/browser-profile/`, route blocking, `fetch_html()` for retailer subclasses. Live today: Pet Stock, Budget Pet Products, Pet Circle. SD still needs a browser parser.

Not yet implemented: shipping optimizer, markdown report file, retailer Playwright adapters, search/match, AGENTS.md skill.

## Layout

```
config/retailers.yaml   # retailer IDs (HB, PC, …) + shipping policies
config/products.yaml    # canonical products + curated listing URLs
src/shop/               # CLI, models, storage, adapters, pipeline
data/                   # gitignored — runs, listings, history
reports/                # gitignored — generated markdown reports
```

## Exit codes (`shop run`)


| Code | Meaning                                    |
| ---- | ------------------------------------------ |
| 0    | Complete success                           |
| 1    | Partial — some listings failed             |
| 2    | Catastrophic — all failed or config broken |


