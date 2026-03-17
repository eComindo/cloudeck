"""Cloudeck CLI — entry point for all commands."""
from __future__ import annotations

import asyncio
import sys
import time
from datetime import date
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

console = Console()
err_console = Console(stderr=True)


# ─────────────────────────────────────────────────────────────────────────────
# Main group
# ─────────────────────────────────────────────────────────────────────────────

@click.group()
def main() -> None:
    """Cloudeck — Azure Cloud Usage Report Generator."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())  # type: ignore[attr-defined]


# ─────────────────────────────────────────────────────────────────────────────
# cloudeck version
# ─────────────────────────────────────────────────────────────────────────────

@main.command()
def version() -> None:
    """Print the tool version."""
    from cloudeck import __version__
    console.print(f"cloudeck {__version__}")


# ─────────────────────────────────────────────────────────────────────────────
# cloudeck check
# ─────────────────────────────────────────────────────────────────────────────

@main.command("check")
def check_cmd() -> None:
    """Verify all prerequisites before running cloudeck."""
    from cloudeck.checks import run_checks

    console.print("\n[bold]Cloudeck Pre-flight Check[/bold]")
    console.print("─" * 40)

    results = run_checks()
    failed = [r for r in results if not r.passed]

    table = Table(show_header=False, box=None, padding=(0, 1))
    for r in results:
        icon = "[green]✓[/green]" if r.passed else "[red]✗[/red]"
        detail = r.detail or ""
        table.add_row(icon, r.item, detail)
    console.print(table)

    if failed:
        console.print(f"\n[red]{len(failed)} check(s) failed.[/red] Fix the issues above then re-run `cloudeck check`.")
        if any(r.fix_instruction for r in failed):
            console.print("\nFix instructions:")
            for r in failed:
                if r.fix_instruction:
                    console.print(f"  [yellow]{r.item}[/yellow]: {r.fix_instruction}")
        sys.exit(1)
    else:
        console.print("\n[green]All checks passed.[/green] Ready to run `cloudeck run`.")


# ─────────────────────────────────────────────────────────────────────────────
# cloudeck init
# ─────────────────────────────────────────────────────────────────────────────

@main.command("init")
@click.option("--tenant", required=True, help="Azure Tenant ID (GUID).")
@click.option("--subscription", "subscriptions", required=True, multiple=True,
              help="Subscription ID (GUID). Repeatable.")
@click.option("--customer", required=True, help="Customer display name.")
@click.option("--advisor-name", default="", help="Advisor full name.")
@click.option("--advisor-company", default="", help="Advisor company.")
@click.option("--advisor-email", default="", help="Advisor email.")
@click.option("--report-dir", default="./reports", help="Output directory for reports.")
@click.option("--template-path", default=None, help="Custom PPT template path.")
def init_cmd(
    tenant: str,
    subscriptions: tuple[str, ...],
    customer: str,
    advisor_name: str,
    advisor_company: str,
    advisor_email: str,
    report_dir: str,
    template_path: str | None,
) -> None:
    """Initialize or update the customer configuration."""
    from cloudeck.config import Config, SubscriptionConfig, ConfigOptions, save_config
    from cloudeck.utils.paths import get_config_path

    if not tenant.strip():
        err_console.print("[red]Error:[/red] --tenant cannot be empty.")
        sys.exit(1)
    if not subscriptions:
        err_console.print("[red]Error:[/red] At least one --subscription is required.")
        sys.exit(1)

    sub_configs = [SubscriptionConfig(id=s.strip(), name=s.strip()) for s in subscriptions]
    config = Config(
        customer_name=customer,
        tenant_id=tenant,
        subscriptions=sub_configs,
        report_dir=Path(report_dir),
        template_path=Path(template_path) if template_path else None,
        advisor_name=advisor_name,
        advisor_company=advisor_company,
        advisor_email=advisor_email,
        options=ConfigOptions(),
    )

    config_path = get_config_path()
    save_config(config, config_path)

    sub_display = ", ".join(s.id[:8] + "..." for s in sub_configs)
    console.print(f"\n[green]Configuration saved to[/green] {config_path}")
    console.print(f"  Customer      : {customer}")
    console.print(f"  Tenant        : {tenant}")
    console.print(f"  Subscriptions : {sub_display}")
    console.print(f"  Report dir    : {report_dir}")
    console.print("\nRun [bold]`cloudeck check`[/bold] to verify prerequisites, then [bold]`cloudeck run`[/bold] to generate a report.")


# ─────────────────────────────────────────────────────────────────────────────
# cloudeck run
# ─────────────────────────────────────────────────────────────────────────────

@main.command("run")
@click.option("--output", default=None, help="Output .pptx path.")
@click.option("--open", "open_after", is_flag=True, default=False,
              help="Open the report after generation.")
@click.option("--skip-cost", is_flag=True, default=False,
              help="Skip cost data collection and cost slide.")
@click.option("--skip-security", is_flag=True, default=False,
              help="Skip security data collection and security slide.")
@click.option("--no-cache", is_flag=True, default=False,
              help="Force fresh data collection, ignoring cached raw data.")
def run_cmd(
    output: str | None,
    open_after: bool,
    skip_cost: bool,
    skip_security: bool,
    no_cache: bool,
) -> None:
    """Collect Azure data, analyze it, and generate a PowerPoint report."""
    asyncio.run(_run_async(output, open_after, skip_cost, skip_security, no_cache))


async def _run_async(
    output: str | None,
    open_after: bool,
    skip_cost: bool,
    skip_security: bool,
    no_cache: bool,
) -> None:
    import json
    from cloudeck.config import load_config, apply_env_overrides
    from cloudeck.utils.paths import get_config_path, get_default_report_dir, slugify, open_file, get_raw_data_dir
    from cloudeck.utils.logger import reset_section_counter, progress_section, success, warning, error, info
    from cloudeck.utils.az import run_az_with_retry
    from cloudeck.collector import collect_all
    from cloudeck.parser import parse_all
    from cloudeck.analyzer import analyze_all
    from cloudeck.renderer.base import ReportRenderer, ReportMetadata

    reset_section_counter(4)

    # ── Load config ──────────────────────────────────────────────────────────
    config_path = get_config_path()
    if not config_path.exists():
        err_console.print(
            "[red]Error:[/red] Configuration not found. Run `cloudeck init` first."
        )
        sys.exit(1)

    config = load_config(config_path)
    config = apply_env_overrides(config)

    # Apply CLI flags to config options
    config.options.skip_cost = skip_cost or config.options.skip_cost
    config.options.skip_security = skip_security or config.options.skip_security
    config.options.no_cache = no_cache

    # ── Pre-flight checks ─────────────────────────────────────────────────────
    console.print(f"\n[bold]Cloudeck Report Generator[/bold]")
    console.print(
        f"Customer: [cyan]{config.customer_name}[/cyan]  |  "
        f"Subscriptions: [cyan]{len(config.subscriptions)}[/cyan]  |  "
        f"Date: [cyan]{date.today().isoformat()}[/cyan]\n"
    )

    if len(config.subscriptions) > 10:
        console.print(
            "[yellow]⚠[/yellow] More than 10 subscriptions configured. "
            "Collection may take a long time.\n"
        )

    # Verify az auth
    try:
        await run_az_with_retry(["account", "show", "-o", "json"])
    except Exception as exc:
        err_console.print(f"[red]Pre-flight failed:[/red] Azure auth check failed — {exc}")
        err_console.print("Run `az login` to authenticate.")
        sys.exit(1)

    # Verify resource-graph extension
    try:
        await run_az_with_retry(["extension", "show", "--name", "resource-graph", "-o", "json"])
    except Exception:
        err_console.print("[red]Pre-flight failed:[/red] resource-graph extension not installed.")
        err_console.print("Run: az extension add --name resource-graph")
        sys.exit(1)

    # Clear cache if --no-cache
    if no_cache:
        raw_dir = get_raw_data_dir()
        if raw_dir.exists():
            for f in raw_dir.glob("*.json"):
                f.unlink()
            info("Cache cleared (--no-cache)")

    # Get az version for metadata
    az_version = "unknown"
    try:
        az_ver_raw = await run_az_with_retry(["version", "-o", "json"])
        az_ver_data = json.loads(az_ver_raw)
        az_version = az_ver_data.get("azure-cli", "unknown")
    except Exception:
        pass

    # ── Phase 1: Collect ─────────────────────────────────────────────────────
    collection_durations: dict[str, str] = {}
    with progress_section("Collecting data"):
        t0 = time.monotonic()
        raw, errors = await collect_all(config)
        collection_durations["total"] = f"{time.monotonic() - t0:.1f}s"

    # ── Phase 2: Parse ────────────────────────────────────────────────────────
    with progress_section("Parsing data"):
        data = parse_all(raw, config)
        success(f"Compute: {len(data.vms)} VMs, {len(data.disks)} disks")
        success(f"Storage: {len(data.storage_accounts)} accounts")
        success(f"Database: {len(data.databases)} instances")
        success(f"Networking: {len(data.vnets)} VNets, {len(data.nsgs)} NSGs")
        if not skip_security:
            success(f"Security: {len(data.secure_scores)} scores, {len(data.alerts)} alerts")
        if not skip_cost:
            data_avail = sum(1 for s in data.cost_summaries if s.data_available)
            success(f"Cost: {data_avail}/{len(data.cost_summaries)} subscriptions with data")

    # ── Phase 3: Analyze ──────────────────────────────────────────────────────
    with progress_section("Analyzing findings"):
        result = analyze_all(data, config)
        result.collection_errors = errors
        health = result.overall_health
        console.print(
            f"  Critical: [red]{health.critical_count}[/red]  "
            f"Warning: [yellow]{health.warning_count}[/yellow]  "
            f"Info: [blue]{health.info_count}[/blue]"
        )
        console.print(f"  Health Score: [bold]{health.score:.0f}/100[/bold] ({health.label})")

    # ── Phase 4: Render ───────────────────────────────────────────────────────
    if output:
        output_path = Path(output)
    else:
        slug = slugify(config.customer_name)
        filename = f"{slug}_{date.today().isoformat()}.pptx"
        output_path = get_default_report_dir() / filename

    with progress_section("Rendering report"):
        metadata = ReportMetadata(config, az_version=az_version,
                                  collection_durations=collection_durations)
        renderer = ReportRenderer(data, result, config, metadata)
        renderer.render(output_path)
        success(f"Report saved to: {output_path}")

    # ── Done ─────────────────────────────────────────────────────────────────
    console.print(f"\n[green bold]Report saved to:[/green bold] {output_path}")

    if errors:
        console.print(f"\n[yellow]⚠ {len(errors)} collection error(s) recorded in Appendix A3.[/yellow]")

    if open_after:
        try:
            open_file(output_path)
        except Exception as exc:
            warning(f"Could not open report automatically: {exc}")
