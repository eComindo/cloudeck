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
    # Load .env early so envvars are available to Click option envvar lookups
    # and any subcommand logic.
    from cloudeck.utils.paths import load_dotenv
    load_dotenv()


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
@click.option("--no-markdown", is_flag=True, default=False,
              help="Skip Markdown report generation.")
@click.option("--gamma", "use_gamma", is_flag=True, default=False,
              help="Generate a Gamma presentation via the Gamma API (requires GAMMA_API_KEY in .env).")
@click.option("--gamma-theme-id", default=None, envvar="GAMMA_THEME_ID",
              help="Gamma theme ID to use (or set GAMMA_THEME_ID in .env).")
@click.option("--gamma-folder-id", "gamma_folder_ids", multiple=True, envvar="GAMMA_FOLDER_ID",
              help="Gamma folder ID(s) to store the deck in.")
@click.option("--gamma-language", default="en", envvar="GAMMA_LANGUAGE",
              show_default=True, help="Output language for the Gamma deck.")
@click.option("--gamma-export-pptx", is_flag=True, default=False,
              help="Request Gamma to export the deck as a .pptx download link.")
def run_cmd(
    output: str | None,
    open_after: bool,
    skip_cost: bool,
    skip_security: bool,
    no_cache: bool,
    no_markdown: bool,
    use_gamma: bool,
    gamma_theme_id: str | None,
    gamma_folder_ids: tuple[str, ...],
    gamma_language: str,
    gamma_export_pptx: bool,
) -> None:
    """Collect Azure data, analyze it, and generate a PowerPoint report."""
    asyncio.run(_run_async(
        output, open_after, skip_cost, skip_security, no_cache, no_markdown,
        use_gamma, gamma_theme_id, list(gamma_folder_ids), gamma_language, gamma_export_pptx,
    ))


async def _run_async(
    output: str | None,
    open_after: bool,
    skip_cost: bool,
    skip_security: bool,
    no_cache: bool,
    no_markdown: bool = False,
    use_gamma: bool = False,
    gamma_theme_id: str | None = None,
    gamma_folder_ids: list[str] | None = None,
    gamma_language: str = "en",
    gamma_export_pptx: bool = False,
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
    from cloudeck.renderer.markdown import MarkdownReportRenderer

    reset_section_counter(4)

    # ── Load config ───────────────────────────────────────────────────────────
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
        success(f"Kubernetes: {len(data.kubernetes_clusters)} AKS clusters")
        success(f"Middleware: {len(data.middleware_resources)} Service Bus/Redis resources")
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
        success(f"PowerPoint saved to: {output_path}")

        if not no_markdown:
            md_path = output_path.with_suffix(".md")
            md_renderer = MarkdownReportRenderer(data, result, config, metadata)
            md_renderer.render(md_path)
            success(f"Markdown saved to:   {md_path}")

    # ── Done ─────────────────────────────────────────────────────────────────
    console.print(f"\n[green bold]Report saved to:[/green bold] {output_path}")
    if not no_markdown:
        console.print(f"[green bold]Markdown saved to:[/green bold] {output_path.with_suffix('.md')}")

    # ── Phase 5: Gamma (optional) ─────────────────────────────────────────────
    if use_gamma:
        import os
        from cloudeck.renderer.gamma import GammaRenderer
        api_key = os.environ.get("GAMMA_API_KEY") or os.environ.get("API_KEY")
        # Fall back to .env values if not supplied via CLI flags
        resolved_theme_id = gamma_theme_id or os.environ.get("GAMMA_THEME_ID") or None
        env_folder = os.environ.get("GAMMA_FOLDER_ID", "")
        resolved_folder_ids = list(gamma_folder_ids or []) or ([env_folder] if env_folder else [])
        if not api_key:
            err_console.print(
                "[red]Error:[/red] Gamma API key not found. "
                "Set GAMMA_API_KEY (or API_KEY) in your .env file."
            )
        else:
            with progress_section("Generating Gamma presentation"):
                try:
                    gamma_renderer = GammaRenderer(
                        data, result, config, metadata,
                        api_key=api_key,
                        theme_id=resolved_theme_id,
                        folder_ids=resolved_folder_ids,
                        language=gamma_language,
                        export_pptx=gamma_export_pptx,
                    )
                    gamma_result = gamma_renderer.render(log_fn=info)
                    gamma_url = gamma_result.get("gammaUrl") or ""
                    export_url = gamma_result.get("exportUrl") or ""
                    credits = gamma_result.get("credits") or {}
                    success(f"Gamma deck URL: {gamma_url}")
                    if export_url:
                        success(f"PPTX download:  {export_url}")
                    if credits:
                        success(f"Credits used: {credits.get('deducted', '?')}  remaining: {credits.get('remaining', '?')}")
                    console.print(f"\n[green bold]Gamma deck:[/green bold] {gamma_url}")
                    if export_url:
                        console.print(f"[green bold]PPTX export:[/green bold] {export_url}")
                except Exception as exc:
                    warning(f"Gamma generation failed: {exc}")


    if errors:
        console.print(f"\n[yellow]⚠ {len(errors)} collection error(s) recorded in Appendix A3.[/yellow]")

    if open_after:
        try:
            open_file(output_path)
        except Exception as exc:
            warning(f"Could not open report automatically: {exc}")
