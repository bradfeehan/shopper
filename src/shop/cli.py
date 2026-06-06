"""Typer CLI — filesystem-first, concise default output."""

from __future__ import annotations

import json
import logging
import os

import typer
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from shop.adapters.base import _HEADED_ENV
from shop.adapters.registry import get_adapter
from shop.compare import Report, SummaryRichFormatter
from shop.compare import RichFormatter as CompareRichFormatter
from shop.config import get_product, load_products, load_retailers, project_root
from shop.console import err_console, out_console
from shop.discover import Report as DiscoverReport
from shop.discover import Retailer
from shop.discover import RichFormatter as DiscoverRichFormatter
from shop.display import (
    failed_refs_table,
    fetch_table,
    listing_results_table,
    run_status_table,
    run_summary_table,
)
from shop.logging import apply_logging
from shop.models import ListingResult, Outcome
from shop.run import Run
from shop.storage import (
    PATHS,
    RUN_DIRS,
    ensure_data_dirs,
    latest_run_id,
    list_listing_refs,
    load_listing,
    load_outcome,
    load_result,
    make_run_id,
    run_dir,
    save_outcome,
    update_latest_symlink,
)
from shop.types import OfferFilter, RetailerId, RunStatus

_FAILED_REFS_LIMIT = 10


def _failed_ref_stats(refs: list[str]) -> tuple[set[str], set[str]]:
    products: set[str] = set()
    retailers: set[str] = set()
    for ref in refs:
        listing = load_listing(ref)
        if listing:
            products.add(listing.canonical_id)
            retailers.add(listing.retailer)
        else:
            parts = ref.split("_", 2)
            if len(parts) >= 2 and parts[0] == "l":
                retailers.add(parts[1])
    return products, retailers


def _print_failed_refs(refs: list[str], *, limit: int = _FAILED_REFS_LIMIT) -> None:
    if not refs:
        return
    products, retailers = _failed_ref_stats(refs)
    n = len(refs)
    out_console.print(
        f"{n} {'failure' if n == 1 else 'failures'} across "
        f"{len(products)} {'product' if len(products) == 1 else 'products'} and "
        f"{len(retailers)} {'retailer' if len(retailers) == 1 else 'retailers'}, "
        f"showing first {limit}:"
    )
    table = failed_refs_table(refs, limit=limit)
    if table is not None:
        out_console.print(table)


app = typer.Typer(no_args_is_help=True, help="Pet supplies value comparator")

_OFFERS_OPTION = typer.Option(
    "all",
    "--offers",
    help="Filter deal rows: all, once, subscription",
)

_VERBOSE_OPTION = typer.Option(
    False, "--verbose", "-v", help="INFO-level diagnostic logs"
)
_DEBUG_OPTION = typer.Option(False, "--debug", help="DEBUG-level diagnostic logs")

run_app = typer.Typer(help="Kickstarter pipeline: fetch all, write files, report")
app.add_typer(run_app, name="run")


@app.callback(invoke_without_command=True)
def _main(
    ctx: typer.Context,
    verbose: bool = _VERBOSE_OPTION,
    debug: bool = _DEBUG_OPTION,
) -> None:
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["debug"] = debug
    apply_logging(ctx, verbose=verbose, debug=debug)


@app.command()
def init(
    ctx: typer.Context,
    verbose: bool = _VERBOSE_OPTION,
    debug: bool = _DEBUG_OPTION,
) -> None:
    """Bootstrap data dirs and materialize listings from config."""
    apply_logging(ctx, verbose=verbose, debug=debug)
    ensure_data_dirs()
    listings = Run.bootstrap_listings()
    err_console.print(f"Initialized {len(listings)} listings in {project_root() / 'data/listings'}")


@app.command()
def fetch(
    ctx: typer.Context,
    retailer: RetailerId,
    url: str,
    verbose: bool = _VERBOSE_OPTION,
    debug: bool = _DEBUG_OPTION,
    json_out: bool = typer.Option(False, "--json", help="Full structured output"),
    headed: bool = typer.Option(
        False, "--headed", help="Show Chrome on screen (debug; default is minimized)"
    ),
) -> None:
    """Fetch a single listing (probe)."""
    apply_logging(ctx, verbose=verbose, debug=debug)
    if headed:
        os.environ[_HEADED_ENV] = "1"
    retailers = load_retailers()
    adapter = get_adapter(retailer, retailers[retailer])
    try:
        result = adapter.fetch(url)
        if json_out:
            typer.echo(json.dumps(result.model_dump(), indent=2))
        else:
            out_console.print(fetch_table(result))
    finally:
        if hasattr(adapter, "close"):
            adapter.close()


@run_app.command("status")
def run_status(
    ctx: typer.Context,
    verbose: bool = _VERBOSE_OPTION,
    debug: bool = _DEBUG_OPTION,
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Read latest run outcome."""
    apply_logging(ctx, verbose=verbose, debug=debug)
    run_id = latest_run_id()
    if not run_id:
        err_console.print("No runs yet. Try: shop run")
        raise typer.Exit(2)
    outcome = load_outcome(run_id)
    if json_out:
        typer.echo(json.dumps(outcome.model_dump(), indent=2))
    else:
        total = outcome.fetched + outcome.failed
        out_console.print(
            run_status_table(
                outcome.run_id,
                outcome.status,
                fetched=outcome.fetched,
                total=total,
                failed=outcome.failed,
                oos=outcome.oos,
            )
        )
        _print_failed_refs(outcome.failed_refs)


def execute_run(
    resume: str | None = None,
    *,
    offers: OfferFilter = "all",
) -> int:
    """Fetch all configured listings, write outcome, print comparison."""
    ensure_data_dirs()
    listings = Run.bootstrap_listings()
    if not listings:
        err_console.print("No listings configured.")
        return 2

    if resume:
        run_id = resume if resume != "latest" else (latest_run_id() or make_run_id())
        outcome = load_outcome(run_id) if PATHS[Outcome](run_id).exists() else None
        if outcome:
            resume_refs = set(outcome.failed_refs)
            to_process = [lst for lst in listings if lst.ref in resume_refs]
        else:
            to_process = listings
    else:
        run_id = make_run_id()
        run_dir(run_id).mkdir(parents=True, exist_ok=True)
        RUN_DIRS["results"](run_id).mkdir(exist_ok=True)
        RUN_DIRS["cache"](run_id).mkdir(exist_ok=True)
        update_latest_symlink(run_id)
        to_process = listings

    fetched = failed = oos = 0
    failed_refs: list[str] = []
    run = Run.load(run_id)

    show_progress = err_console.is_terminal
    run_logger = logging.getLogger("shop.run")
    run_logger_level = run_logger.level
    if show_progress:
        # Per-listing INFO lines break the live bar; the task description shows current ref.
        run_logger.setLevel(logging.WARNING)

    progress = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        TimeElapsedColumn(),
        console=err_console,
        transient=True,
        disable=not show_progress,
    )
    try:
        with progress:
            task = progress.add_task("Fetching listings", total=len(to_process))
            for listing in to_process:
                progress.update(task, description=f"Fetching {listing.ref}")
                result = run.process(listing)
                if result.ok and result.observation:
                    fetched += 1
                    if not result.observation.in_stock:
                        oos += 1
                else:
                    failed += 1
                    failed_refs.append(listing.ref)
                progress.advance(task)
    finally:
        run_logger.setLevel(run_logger_level)

    if failed == len(to_process):
        status: RunStatus = "catastrophic"
        exit_code = 2
    elif failed > 0:
        status = "partial"
        exit_code = 1
    else:
        status = "complete"
        exit_code = 0

    run.close_adapters()

    report = Report.from_run(run_id, offers=offers)

    outcome = Outcome(
        run_id=run_id,
        status=status,
        fetched=fetched,
        failed=failed,
        oos=oos,
        failed_refs=failed_refs,
    )
    save_outcome(outcome)

    total = fetched + failed
    out_console.print(
        run_summary_table(
            run_id,
            status,
            fetched=fetched,
            total=total,
            failed=failed,
            oos=oos,
            outcome_path=f"data/runs/{run_id}/run.json",
        )
    )
    _print_failed_refs(failed_refs)
    out_console.print()
    SummaryRichFormatter().render(report)

    return exit_code


@run_app.callback(invoke_without_command=True)
def run_main(
    ctx: typer.Context,
    verbose: bool = _VERBOSE_OPTION,
    debug: bool = _DEBUG_OPTION,
    resume: str | None = typer.Option(None, "--resume", help="Resume run id (default: latest)"),
    offers: OfferFilter = _OFFERS_OPTION,
) -> None:
    """Full pipeline: fetch all configured listings, write outcome."""
    apply_logging(ctx, verbose=verbose, debug=debug)
    if ctx.invoked_subcommand is not None:
        return
    raise typer.Exit(execute_run(resume, offers=offers))


@app.command("results")
def results_cmd(
    ctx: typer.Context,
    verbose: bool = _VERBOSE_OPTION,
    debug: bool = _DEBUG_OPTION,
    failed_only: bool = typer.Option(False, "--failed"),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """List result files from latest run."""
    apply_logging(ctx, verbose=verbose, debug=debug)
    run_id = latest_run_id()
    if not run_id:
        raise typer.Exit(2)
    rdir = RUN_DIRS["results"](run_id)
    loaded: list[ListingResult] = []
    for path in sorted(rdir.glob("*.json")):
        result = load_result(run_id, path.stem)
        if result is None:
            continue
        if failed_only and result.ok:
            continue
        loaded.append(result)

    if json_out:
        for result in loaded:
            typer.echo(json.dumps(result.model_dump(), default=str))
    elif loaded:
        out_console.print(listing_results_table(loaded))


@app.command("discover")
def run_discover(
    ctx: typer.Context,
    retailer: RetailerId,
    product_id: str | None = typer.Argument(
        None, help="Canonical product id (e.g. litter-breeders-choice); omit with --all"
    ),
    verbose: bool = _VERBOSE_OPTION,
    debug: bool = _DEBUG_OPTION,
    all_products: bool = typer.Option(False, "--all", help="Discover variants for every product"),
    apply: bool = typer.Option(
        False, "--apply", help="Append new listings to config/products.yaml"
    ),
    run_after: bool = typer.Option(
        False, "--run", help="After --apply, materialize listings and fetch"
    ),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Find pack variants on a retailer catalog and optionally add them for shop run."""
    apply_logging(ctx, verbose=verbose, debug=debug)
    if all_products and product_id:
        err_console.print("Use either PRODUCT_ID or --all, not both.")
        raise typer.Exit(1)
    if not all_products and not product_id:
        err_console.print("Provide PRODUCT_ID or pass --all.")
        raise typer.Exit(1)

    if all_products:
        product_ids = [p.id for p in load_products()]
    else:
        assert product_id is not None
        product_ids = [product_id]

    reports: list[DiscoverReport] = []
    total_added = 0

    for pid in product_ids:
        product = get_product(pid)
        if product is None:
            err_console.print(f"Unknown product: {pid}")
            raise typer.Exit(1)
        report = DiscoverReport.for_product(retailer, product)
        reports.append(report)
        if apply and report.candidates:
            total_added += Retailer.load(retailer).apply_variants(pid, list(report.candidates))

    has_candidates = any(r.has_candidates for r in reports)

    if json_out:
        payload = {
            "retailer": retailer,
            "reports": [r.format_text() for r in reports],
            "added": total_added,
        }
        typer.echo(json.dumps(payload, indent=2))
    else:
        for i, report in enumerate(reports):
            if i:
                out_console.print()
            DiscoverRichFormatter().render(report)
        if apply:
            out_console.print(f"\nAdded {total_added} listing(s) to config/products.yaml")
        elif has_candidates:
            out_console.print(
                "\nDry run — pass --apply to add candidates, or --apply --run to fetch"
            )

    if run_after:
        if not apply:
            err_console.print("--run requires --apply")
            raise typer.Exit(1)
        ensure_data_dirs()
        Run.bootstrap_listings()
        raise typer.Exit(execute_run())


@app.command("compare")
def run_compare(
    ctx: typer.Context,
    verbose: bool = _VERBOSE_OPTION,
    debug: bool = _DEBUG_OPTION,
    json_out: bool = typer.Option(False, "--json"),
    offers: OfferFilter = _OFFERS_OPTION,
) -> None:
    """Rank pack options per product from latest run (* = best in-stock deal)."""
    apply_logging(ctx, verbose=verbose, debug=debug)
    run_id = latest_run_id()
    if not run_id:
        err_console.print("No runs yet. Try: shop run")
        raise typer.Exit(2)
    report = Report.from_run(run_id, offers=offers)
    if json_out:
        typer.echo(report.format_json())
    else:
        CompareRichFormatter().render(report)


@app.command("ls")
def ls_cmd(
    ctx: typer.Context,
    verbose: bool = _VERBOSE_OPTION,
    debug: bool = _DEBUG_OPTION,
    target: str = typer.Argument("listings", help="runs | listings | results"),
) -> None:
    """Filesystem introspection helper."""
    apply_logging(ctx, verbose=verbose, debug=debug)
    if target == "listings":
        for ref in list_listing_refs():
            typer.echo(ref)
    elif target == "runs":
        runs = project_root() / "data" / "runs"
        if runs.exists():
            for p in sorted(runs.iterdir()):
                if p.is_dir():
                    typer.echo(p.name)
    elif target == "results":
        run_id = latest_run_id()
        if run_id:
            for p in sorted(RUN_DIRS["results"](run_id).glob("*.json")):
                typer.echo(p.stem)
    else:
        err_console.print(f"Unknown target: {target}")
        raise typer.Exit(1)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
