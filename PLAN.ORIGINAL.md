---
name: pet-supplies-value-comparator
overview: Build a modern-Python CLI toolbox (uv/ruff) with a filesystem-first data model and a `shop run` kickstarter that attempts the full fetch-and-report pipeline, writes everything to disk, and surfaces failures for a scheduled agent to investigate and wrap up.
todos:
  - id: scaffold
    content: "Scaffold uv project: pyproject.toml (ruff/mypy/deps), src/shop layout, pydantic models, config.py (load+validate retailers.yaml/products.yaml), filesystem data layer (data/runs/, data/listings/, data/history/) as source of truth, .gitignore, README."
    status: pending
  - id: shopify-adapter
    content: Implement adapters/base.py (RetailerAdapter protocol, HttpAdapter/BrowserAdapter bases) and generic adapters/shopify.py; wire HB end-to-end (fetch -> Fetch -> normalize -> storage). Add registry.py + standalone module entrypoint.
    status: pending
  - id: http-adapters
    content: Add adapters/bigcommerce.py (PO) and adapters/petstock.py (PS); each returns Fetch JSON, wired through normalize + storage.
    status: pending
  - id: normalize
    content: "Implement normalize.py: parse pack descriptors (e.g. '2 x 4kg', '24 x 85g', '8L') into (pack_size, base_unit) and compute unit_price; cover with unit tests."
    status: pending
  - id: shipping-optimizer
    content: Implement shipping.py (flat / free_over / tiered / optional weight policies) and optimize.py (subset enumeration + per-retailer grouped shipping; best plan + top-N alternatives for A,B,C,AB,AC,BC,ABC). Unit-test both.
    status: pending
  - id: report
    content: "Implement report.py: three per-product matrices (retailer x deals: price, qty, unit price, in stock) + recommendation per subset with rationale + considered-alternatives appendix; write Markdown to reports/ and print a concise summary + file path (offload detail); rich console view; add history view."
    status: pending
  - id: run-kickstarter
    content: "Implement `shop run` kickstarter: create timestamped run dir, attempt fetch-all + report with continue-on-failure, write run.json manifest (successes/failures/warnings + artifact paths), symlink data/latest, exit 0/1/2 for complete/partial/catastrophic. Add `shop run status` and `shop run resume <id>`."
    status: pending
  - id: cli-toolbox
    content: "Wire Typer CLI: `run` (primary entry), plus fetch/search/price/stock/refresh/history/status/report/optimize and match add|list|confirm; layered output (concise text default, --json/--raw, filesystem-first, stable refs), clear exit codes + machine-readable errors for agent reactions."
    status: pending
  - id: playwright-tier
    content: "Add BrowserAdapter (Playwright + stealth, persistent user-data-dir + a long-lived browser session/daemon to reuse Cloudflare clearance and avoid per-call cold starts) and bespoke adapters one by one: Pet Circle, My Pet Warehouse, Budget Pet Products, Pet Shop Direct, Petbarn (reverse-engineer internal APIs where possible)."
    status: pending
  - id: agent-playbook
    content: "Write AGENTS.md and .cursor/skills/pet-supply-shop/SKILL.md (+ references/): two-phase workflow (scheduled `shop run` first, then agent reads run.json + results/<ref>.json for failed refs, investigates, wraps up report); skill quick-start leads with `shop run`; add parser fixtures + tests for adapters."
    status: pending
isProject: false
---

# Pet Supplies Value Comparator

A Python CLI toolbox with a filesystem-first data model. A `shop run` kickstarter attempts the full pipeline unattended; a scheduled agent reads what landed on disk, investigates failures, and ensures the report is complete.

## Goal

For each canonical product, fetch live price/stock/pack-size at every configured retailer, store it with history, and output a report: three per-product matrices plus a shipping-aware recommendation for each basket subset (A, B, C, A+B, A+C, B+C, A+B+C).

## Architecture at a glance

```mermaid
flowchart TD
  Config["config/*.yaml"] --> Run["shop run (kickstarter)"]
  Run -->|attempts all| Fetch["fetch all configured listings"]
  Fetch --> Adapters["Retailer adapters"]
  Adapters --> Files["data/runs/TIMESTAMP/ (results, cache)"]
  Files --> Report["reports/TIMESTAMP.md"]
  Run --> Manifest["data/runs/TIMESTAMP/run.json"]
  Manifest -->|"partial failures"| Agent["Scheduled agent (wrap-up)"]
  Agent -->|"reads failed results, retries, matches"| CLI["shop CLI tools"]
  CLI --> Files
  Agent --> Report
  Files --> Optimize["optimizer reads latest observations"]
```

**Two-phase workflow:**
1. **Unattended** (cron / automation): `uv run shop run` — tries everything, writes files, prints a short summary + failure count. Continues on per-listing errors.
2. **Agent wrap-up** (scheduled after, or on partial exit): read `data/runs/latest/run.json`; for each failed ref, inspect `results/<ref>.json` + `cache/`; retry specific listings; handle OOS/unmatched via `search`/`match`; re-run `shop report` or `shop run resume` until the report is complete.

## Tech stack and layout (greenfield)

- Python with `uv` + `ruff`. Target `requires-python = ">=3.13"`. Note: Python 3.15 is not yet GA (final is ~Oct 2026; only pre-releases exist now), so we target 3.14 and bump to 3.15 on release.
- Deps: `httpx`, `selectolax` (+ `parsel` for CSS/XPath/JSON-LD), `playwright` (+ a stealth shim such as `playwright-stealth`/`patchright`), `pydantic` v2, `typer` + `rich`, `tenacity`, `pyyaml`. Dev: `pytest`, `ruff`, `mypy`. No SQLite — pure filesystem.
- Structure:
  - `pyproject.toml`, `uv.lock`, `README.md`, `AGENTS.md`, `.cursor/skills/pet-supply-shop/`
  - `config/retailers.yaml`, `config/products.yaml`
  - `src/shop/`: `cli.py`, `models.py`, `storage.py` (filesystem read/write), `config.py`, `normalize.py`, `shipping.py`, `optimize.py`, `report.py`
  - `src/shop/adapters/`: `base.py`, `registry.py`, platform modules (`shopify.py`, `bigcommerce.py`), bespoke retailer modules (`petcircle.py`, `petbarn.py`, …), and optional per-retailer asset dirs (`petcircle/init.js`, `block.yaml`, `fixtures/`) — see Adapter design
  - `tests/` (parser fixtures, optimizer + shipping unit tests)
  - `data/` (gitignored, filesystem-first):
    - `runs/<timestamp>/` — per-run artifacts: `run.json`, `results/<ref>.json`, `cache/` (raw payloads)
    - `latest` — symlink to most recent run
    - `listings/<ref>.json` — persistent listing metadata + latest observation pointer
    - `history/<ref>.jsonl` — append-only price/stock history per listing
    - `matches/` — canonical<->listing match records
  - `reports/<timestamp>.md` + `reports/<timestamp>-summary.txt` (gitignored)

## Retailer identifiers

Every retailer has a fixed **two-character uppercase ID** used in config, CLI, observations, listing refs, and reports:

| ID | Retailer |
|----|----------|
| `PC` | Pet Circle |
| `PB` | Petbarn |
| `BP` | Budget Pet Products |
| `MW` | My Pet Warehouse |
| `HB` | Habitat Pets |
| `PS` | Pet Stock |
| `PO` | Peto |
| `SD` | Pet Shop Direct |

`config/retailers.yaml` keys on these IDs. CLI takes them as the retailer argument (`shop fetch PC <url>`). Listing refs embed the retailer ID: `l_HB_4831`, `l_PC_001`. Adapter Python modules keep lowercase filenames (`petcircle.py`); the registry maps `PC` -> adapter.

## Retailer / platform map (verified by probing)

HTTP tier (no browser needed):
- Habitat Pets - Shopify; `/products.json` yields title, `price`, `available` (stock), `sku`, `grams` (weight). Reusable generic Shopify adapter.
- Peto - BigCommerce; parse JSON-LD / storefront data.
- Pet Stock - Next.js on Shopify backend; parse `__NEXT_DATA__` or Storefront API.

Playwright-stealth tier (bot-protected/custom):
- Pet Circle - `403` Cloudflare.
- My Pet Warehouse - `403` Cloudflare (`cf-ray` confirmed).
- Budget Pet Products - `403` (Neto/Maropost).
- Pet Shop Direct - `403` (even `/products.json`).
- Petbarn - open `200` but custom SPA; use Playwright, reverse-engineer internal API where possible.

Browser tier uses a persistent user-data-dir to retain Cloudflare clearance cookies; polite rate-limiting + caching throughout.

## Data model and persistence (filesystem-first)

**Principle: everything is a file.** The agent (and you) can `cat`, `jq`, `rg`, or `ls` the data tree directly. CLI commands are thin wrappers that read/write these files consistently.

Human-curated config (source of truth):
- `config/retailers.yaml`: keyed by retailer ID (`PC`, `HB`, …); fields: `name`, `domain`, `adapter`, `postcode`, `shipping` policy.
- `config/products.yaml`: canonical products with `id`, `category` (litter/dry/wet), `base_unit` (kg/L/count), optional `need_per_month`, and curated `listings` (`retailer` ID + `url`).

On first `shop run` (or `shop init`), config listings are materialized into `data/listings/<ref>.json` with generated refs (`l_<RETAILER>_<seq>`, e.g. `l_HB_001`). `data/matches/` is only for listings discovered later via `search` pending confirmation — not a duplicate of config.

Machine-managed files under `data/`:
- `listings/<ref>.json` — matched (retailer, url, sku) -> canonical product + pack size/unit.
- `history/<ref>.jsonl` — append-only measurement lines (price, in_stock, on_special, unit_price, observed_at). One line per successful scrape.
- `matches/<canonical_id>.json` — links/aliases for discovery + dedup.
- `runs/<timestamp>/run.json` — run manifest (summary index; see `shop run` below).
- `runs/<timestamp>/results/<ref>.json` — **one file per listing attempt**, success or failure (see Result envelope below). No separate `failures/` directory.
- `runs/<timestamp>/cache/` — raw scrape payloads (HTML, API JSON) for debugging; referenced from result files.

**Result envelope** — every attempted listing gets exactly one `results/<ref>.json`:

```json
// success
{ "ref": "l_HB_4831", "ok": true, "observation": { "retailer": "HB", "price": 109.99, "in_stock": false, ... } }

// failure
{ "ref": "l_PC_001", "ok": false, "error": { "type": "cloudflare", "message": "403" }, "cache": "cache/l_PC_001.html" }
```

Why not a `failures/` directory? At ~50 listings with typically few failures, a separate dir duplicates what `run.json` already summarizes and forces the agent to look in two places. One file per listing per run is the complete picture; `run.json` is the index; `cache/` holds bulky evidence.

**No SQLite.** At ~50–80 listings, nothing here requires a database. All reads/writes go through `storage.py` against the file tree:

- Optimizer/report: load `data/runs/latest/results/*.json` where `ok: true` (or `data/listings/<ref>.json` for current state).
- `shop status`: scan listing files + latest run manifest (~milliseconds at this scale).
- Price history: tail/parse `data/history/<ref>.jsonl`; cross-retailer trends iterate jsonl files in Python.
- Run comparison: diff two `data/runs/<timestamp>/` directories.

If the catalog ever grows to hundreds of listings and file scans become slow, we can add a derived index then — but not upfront.

### Observation vs Listing (keep these separate)

**Listing** (`data/listings/<ref>.json`) — relatively static, human/config curated:
`ref`, `retailer`, `url`, `sku`, `canonical_id`, `category`, `pack_size`, `pack_unit` (known or confirmed via `match`).

**Observation** — a point-in-time scrape of one listing. What changes run-to-run:
`price`, `currency`, `in_stock`, `on_special`, `was_price` (if on special), `weight_grams`, `observed_at`, `source`.

Adapters return a **Fetch** (retailer + url/sku/title + raw price/stock/weight/special flags). `normalize.py` parses pack text into `pack_size`/`pack_unit`/`unit_price`. Storage merges Fetch + Listing into the enriched snapshot stored in `results/<ref>.json` and appended to `history/<ref>.jsonl`.

Do **not** put `canonical_id` on what the adapter returns — that comes from the listing/match layer. `search` results are Fetches without a listing ref or canonical_id until matched.

**Enriched observation** (what lands in `results/<ref>.json` on success):

```json
{
  "ref": "l_HB_4831",
  "retailer": "HB",
  "url": "https://habitatpets.com.au/products/...",
  "sku": "729849157101",
  "title": "PetSafe ScoopFree 2-pack",
  "canonical_id": "litter-petsafe-scoopfree",
  "category": "litter",
  "price": 109.99,
  "currency": "AUD",
  "in_stock": false,
  "on_special": false,
  "was_price": null,
  "pack_size": 2,
  "pack_unit": "count",
  "unit_price": 54.995,
  "weight_grams": 3780,
  "observed_at": "2026-06-06T05:37:00Z",
  "source": "shopify-products-json"
}
```

**History jsonl** stores the measurement subset only (no title/url duplication): `price`, `in_stock`, `on_special`, `unit_price`, `observed_at`.

## Adapter design

`adapters/base.py` defines a `RetailerAdapter` protocol: `search(query) -> list[Fetch]`, `fetch(url_or_sku) -> Fetch`. Shipping is **config-based only in v1** (`shipping.py` + `retailers.yaml`); live cart-quote adapters are a future enhancement. Two base classes: `HttpAdapter` and `BrowserAdapter` (Playwright). `shopify.py` is a generic, domain-configurable adapter (drives Habitat Pets now; reusable for other Shopify stores). Each adapter is importable and runnable standalone (e.g. `python -m shop.adapters.shopify fetch <url>`), and registered in `registry.py` so the CLI dispatches by retailer ID (`PC`, `HB`, etc.). Adapters return a `Fetch` (raw scrape); the pipeline enriches into an observation for storage/reporting. Rendering (concise text vs `--json`/`--raw`) is handled by the CLI output layer (see Output model).

### Where adapters live

Adapters are the site-specific layer. Everything retailer- or platform-specific stays here; shared pipeline code (`normalize.py`, `shipping.py`, `optimize.py`, `report.py`, `storage.py`) stays retailer-agnostic.

```
src/shop/adapters/
  base.py              # RetailerAdapter protocol, HttpAdapter, BrowserAdapter
  registry.py          # retailer ID -> adapter instance
  shopify.py           # generic platform adapter (domain from config)
  bigcommerce.py
  petstock.py
  petcircle.py         # bespoke retailer modules (lowercase filenames)
  petbarn.py
  ...
  petcircle/           # optional per-retailer assets (colocated with module)
    init.js            # addInitScript userscript (cookie banners, DOM cleanup)
    block.yaml         # URL patterns to route.abort() (ads, trackers, images)
    fixtures/          # saved HTML/JSON for parser tests
```

- **One Python module per retailer** (or per reusable platform): `petcircle.py`, `shopify.py`, etc. The registry maps config retailer IDs (`PC`, `HB`, …) to these modules via `config/retailers.yaml` `adapter` field.
- **Optional subdirectory per bespoke retailer** for colocated assets: userscripts (`init.js`), block lists (`block.yaml`), parser fixtures. Generic platform adapters (`shopify.py`, `bigcommerce.py`) usually need no subdirectory — domain and selectors come from config.
- **Per-site quirks for agents** live in `.cursor/skills/pet-supply-shop/references/<retailer>.md` (shipping gotchas, known OOS patterns, when to warm the browser profile). Code owns behavior; references own operational notes for wrap-up.

### Scripts first, MCP for exploration

Steady-state fetching is **script-driven**: `BrowserAdapter` uses Playwright as a library inside `shop fetch` / `shop run`, emitting structured JSON to disk. That is the production path — deterministic, cacheable, cheap to run on a schedule.

**Playwright MCP** (or similar agent browser tools) is a **dev/fallback** layer, not the main fetch path. Use it when building or repairing an adapter: discover selectors after a layout change, probe an internal API, handle a one-off login/captcha, or explore a new retailer before codifying it into a module. The agent's normal job is to read `run.json` + `results/<ref>.json` and invoke CLI tools — not click through retailer sites on every scheduled run.

### What belongs in an adapter

Each adapter encapsulates everything that differs by site:

| Concern | Where it lives |
|---------|----------------|
| Junk filtering (ads, analytics, heavy images) | `BrowserAdapter` applies `route().abort()` from `block.yaml` or inline patterns |
| Userscripts / page prep | `addInitScript({ path: '.../init.js' })` in adapter or `BrowserAdapter` base |
| Fetch strategy (API vs HTML vs platform generic) | Adapter module (`petbarn.py` reverse-engineers API; `shopify.py` hits `/products.json`) |
| Selectors / response parsing | Adapter module; fixtures in `adapters/<site>/fixtures/` |
| Pack/title quirks `normalize.py` can't generalize | Adapter may pre-clean title text; otherwise `normalize.py` |
| Shipping cost | **Not** in adapter in v1 — `shipping.py` + `retailers.yaml` policy |
| Canonical product mapping | **Not** in adapter — listing/match layer (`config/products.yaml`, `data/matches/`) |

Adapters return a raw `Fetch` only. Enrichment (`canonical_id`, `unit_price`, history append, report matrices) is always downstream.

## Output model (inspired by playwright-cli)

Following Microsoft's `@playwright/cli` philosophy (concise, token-efficient output for coding agents; large data offloaded to disk), commands default to compact human/LLM-readable text rather than JSON:
- Default: concise text. Single probes return one aligned line; aggregates print a short summary. Example `fetch`: `HB  PetSafe ScoopFree 2pk  $109.99  OOS  $54.99/ea  3.78kg  [l_HB_4831]`.
- `--json`: full structured object (Observation/report schema) for non-LLM scripts.
- `--raw`: bare value(s) for shell piping (e.g. just the price) with `jq`/scripts.
- Filesystem-first: all durable state lives under `data/` and `reports/` as files. Commands print a one-line path + summary; the agent reads files on demand (`cat`, `jq`, or `shop cat`).
- Stable refs: listings embed retailer ID (e.g. `l_HB_4831`, `l_PC_001`); canonical products use slugs (`litter-petsafe-scoopfree`). The agent round-trips refs into follow-up commands (`shop match confirm l_HB_4831`) instead of copying long URLs.

This serves both audiences from your question: terse text for an LLM-driven agent, and `--json`/`--raw` when a script invokes the tool directly with no LLM.

## `shop run` — the kickstarter command

The primary entry point. Scheduled automation runs this; the agent runs afterward only if needed.

```bash
uv run shop run                    # full pipeline: fetch all -> write files -> generate report
uv run shop run status             # read data/latest/run.json, print concise summary
uv run shop run resume             # retry failures from latest run, regenerate report
uv run shop run resume <timestamp> # resume a specific run
```

What `shop run` does (continue-on-failure throughout):
1. Create `data/runs/<timestamp>/` and update `data/latest` symlink.
2. For each configured listing: fetch -> write `results/<ref>.json` (ok true/false); on success also append `history/<ref>.jsonl` and update `listings/<ref>.json` (`last_observed_at`, `last_price`, `in_stock`); on failure cache raw payload, keep going.
   - **Failed** = scrape error (timeout, 403, parse error). Counted in `failed_refs`.
   - **OOS** = scrape succeeded but `in_stock: false`. Not a failure; counted separately in manifest for agent awareness.
3. Generate report from successful observations; mark missing/failed listings and OOS gaps in report + manifest.
4. Write `run.json` manifest:

```json
{
  "run_id": "2026-06-06T155800",
  "status": "partial",
  "fetched": 18, "failed": 6, "oos": 2, "unmatched": 1,
  "report": "reports/2026-06-06T155800.md",
  "failed_refs": ["l_PC_001", "l_MW_002"],
  "warnings": ["litter-petsafe-scoopfree: all retailers OOS"]
}
```

5. Print concise stdout (not the full report):

```
Run 2026-06-06T155800  partial  18/24 fetched  6 failed  2 OOS
Report: reports/2026-06-06T155800.md
Failed: l_PC_001 l_MW_002 ...  (see results/<ref>.json)
```

Exit codes: `0` complete success, `1` partial (agent should wrap up), `2` catastrophic (config broken, no retailers reachable).

## CLI toolbox (granular tools for the agent)

All support the output model above (concise text default; `--json`/`--raw` opt-in). These are for investigation and wrap-up after `shop run`, not the normal starting point:
- `shop fetch <retailer> <url|sku>` — price/stock/pack for one listing; writes observation file.
- `shop search <retailer> <query>` — candidate listings (discovery).
- `shop stock <retailer> <url>` / `shop price <retailer> <url>` — thin probes.
- `shop refresh [--product X] [--retailer Y]` — scrape subset without full run orchestration.
- `shop match add|list|confirm` — manage canonical<->listing matches + dedup; writes `data/matches/`.
- `shop history <ref>` — tail `data/history/<ref>.jsonl`.
- `shop status` — read latest run + listing files; stale/OOS/unmatched summary.
- `shop report` / `shop optimize` — regenerate from current files on disk.
- `shop cat <ref>` / `shop ls [runs|listings|results]` — direct filesystem introspection helpers.
- `shop results [--failed]` — list result files from latest run; `--failed` filters `ok: false`.

Commands use clear exit codes. The agent reads `run.json` for the failure list, then `results/<ref>.json` + `cache/` for detail.

## Normalization

`normalize.py` parses pack descriptors into `(pack_size, pack_unit)` aligned to the canonical product's `base_unit` (kg/L/count), and computes `unit_price` for value ranking. Robust unit parsing (e.g. "2 x 4kg", "8L", "24 x 85g") with a small unit-test suite.

## Shipping model

`shipping.py` evaluates per-retailer policies from config: `flat`, `free_over` (free above threshold), `tiered` (by subtotal), and optional `weight` tiers (Shopify `grams` enables this). Signature: `shipping_cost(retailer, subtotal, weight, postcode) -> float`. Postcode zones are a later enhancement; v1 covers flat + free-over + tiers.

## Holistic optimizer (the core value)

`optimize.py`: given a basket (subset of canonical products), for each product pick one in-stock listing (deal), then group by retailer for shipping. Minimize `sum(item prices) + sum over used-retailers of shipping(grouped subtotal, weight)`. Brute-force over deal choices is trivial at this scale (~5–10 listings per product). Skip OOS and failed listings; if a product has zero in-stock options, report "no viable option" for subsets involving it. Enumerate all 7 non-empty subsets of {litter, dry, wet}: A, B, C, AB, AC, BC, ABC. Each plan reports retailer split, item costs, shipping per retailer, total, and a one-line rationale. `need_per_month` is informational in the report (flags oversized packs) but does not change the optimizer in v1.

## Report output

`report.py` writes Markdown (plus a `rich` console view) to `reports/`:
- Three matrices (litter / dry / wet): grouped by retailer, deals as sub-rows (retailer blocks with indented deal lines). Columns: pack, price, unit price, stock, special. Sorted by unit price within each product. Failed listings shown as "fetch failed"; OOS shown explicitly. This handles ragged deal counts per retailer without a literal wide table.
- Recommendation section: best plan per subset + alternatives + rationale.
- Appendix: full list of considered deals (the "comprehensive alternatives").

The `report` command itself prints only a short headline (top pick per subset + total) and the file path; full detail stays in the markdown file on disk.

## Agent playbook

`AGENTS.md` documents the two-phase workflow, filesystem layout, output modes, schemas, and exit codes.

**Default loop (scheduled automation already ran `shop run`):**
1. `shop run status` — if exit 0 and report looks complete, done.
2. If partial: read `data/runs/latest/run.json` (`failed_refs` list).
3. For each failed ref: inspect `results/<ref>.json` + `cache/`; retry `fetch`, or `search` + `match add` for OOS/unmatched.
4. `shop run resume` — retries only `failed_refs` from the target run, writes new result files into the **same** run dir, updates `run.json`, regenerates report. Or `shop report` if only regen needed.
5. Present report summary to user; point to full file at `reports/<timestamp>.md`.

Ship a Cursor skill at `.cursor/skills/pet-supply-shop/SKILL.md`, modeled on playwright-cli but with quick-start leading `shop run` (not manual refresh). Center on "How to reason": you are the wrap-up phase; read files on disk first; always optimize for shipping; OOS -> search -> match -> resume. Per-site quirks/shipping/schema/filesystem layout in `references/*.md`.

## Build order (easiest first)

Phase 1 scaffold (filesystem layout, models, config→listings materialization) -> Phase 2 generic Shopify (HB end-to-end) -> Phase 3 PO + PS -> Phase 4 `shop run` + shipping + optimizer + report (core value on HTTP sites) -> Phase 5 Playwright tier (PC, MW, BP, SD, PB) -> Phase 6 search/match discovery flow + AGENTS.md + skill.

## Assumptions / notes

- Python 3.15 isn't GA yet (~Oct 2026); we target 3.14 now, bump later.
- Personal-use scraping: respect rate limits, cache responses, reuse browser sessions; some Cloudflare-managed challenges may occasionally need a warmed/headed profile.
- You'll fill in `config/products.yaml` (products + curated URLs), your postcode, and per-retailer shipping policies; `search`/`match` is for discovery beyond config, not day-one setup.
- Shipping in v1 is estimated from config policies, not live cart/checkout quotes — good enough for comparison; note accuracy limits in report footer.

## Plan review notes (resolved / open)

**Solid:**
- Two-phase `shop run` → agent wrap-up workflow
- Filesystem-first with `results/<ref>.json` envelope
- Listing / Fetch / Observation separation
- Two-char retailer IDs
- HTTP-before-Playwright build order

**Fixed in this review:** stale DB reference; OOS vs failed distinction; `run resume` semantics; config→listings bootstrap; shipping config-only v1; matrix layout realism; optimizer partial-data handling; todo terminology drift.

**Open (acceptable for v1, revisit if painful):**
- Shipping accuracy without live cart quotes — config thresholds may drift from reality
- Cloudflare sites may need occasional manual browser warm-up
- `selectolax` vs `parsel` — pick one during scaffold unless both prove necessary
- Browser daemon complexity — start with persistent profile per `shop run`; extract daemon only if cold starts hurt
