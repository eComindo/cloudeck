"""CLI entry point for azure-report-kit."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel

from report.checks import run_all_checks
from report.collector import collect_all
from report.parser import parse_all
from report.analyzer import analyze
from report.renderer import render
from report.utils.paths import get_report_dir, get_config_path
from report.utils.logger import get_logger

console = Console()
logger = get_logger(__name__)


@click.group()
@click.version_option(package_name="azure-report-kit")
def main() -> None:
    """azure-report-kit — Azure Cloud Usage Report Generator."""


# ---------------------------------------------------------------------------
# report check
# ---------------------------------------------------------------------------

@main.command("check")
def cmd_check() -> None:
    """Verify all prerequisites are installed and configured."""
    console.print(Panel("[bold]Checking prerequisites…[/bold]", expand=False))
    passed = run_all_checks(console)
    if not passed:
        console.print("\n[bold red]Some prerequisites are missing. Please fix them before running reports.[/bold red]")
        sys.exit(1)
    console.print("\n[bold green]All prerequisites met.[/bold green]")


# ---------------------------------------------------------------------------
# report init
# ---------------------------------------------------------------------------

@main.command("init")
@click.option("--tenant", required=True, help="Azure Tenant ID.")
@click.option(
    "--subscription",
    "subscriptions",
    multiple=True,
    required=True,
    help="Azure Subscription ID (repeat for multiple).",
)
@click.option(
    "--subscription-name",
    "subscription_names",
    multiple=True,
    default=[],
    help="Friendly name for each subscription (positional, same order as --subscription).",
)
@click.option("--customer", required=True, help="Customer name (used in report title).")
@click.option(
    "--report-dir",
    default="./reports",
    show_default=True,
    help="Directory to store generated reports.",
)
@click.option(
    "--template",
    default="./templates/azure-report.pptx",
    show_default=True,
    help="Path to the PPT template file.",
)
def cmd_init(
    tenant: str,
    subscriptions: tuple[str, ...],
    subscription_names: tuple[str, ...],
    customer: str,
    report_dir: str,
    template: str,
) -> None:
    """Initialize configuration for a customer engagement."""
    sub_list = []
    for idx, sub_id in enumerate(subscriptions):
        name = subscription_names[idx] if idx < len(subscription_names) else f"Subscription-{idx + 1}"
        sub_list.append({"id": sub_id, "name": name})

    config = {
        "customer_name": customer,
        "tenant_id": tenant,
        "subscriptions": sub_list,
        "options": {
            "include_costs": False,
            "include_security": False,
            "skip_diagram": True,
        },
        "report_dir": report_dir,
        "template_path": template,
    }

    config_path = get_config_path()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")

    console.print(f"[green]Configuration saved to[/green] [bold]{config_path}[/bold]")
    console.print(f"  Customer  : {customer}")
    console.print(f"  Tenant    : {tenant}")
    for s in sub_list:
        console.print(f"  Sub       : {s['name']} ({s['id']})")


# ---------------------------------------------------------------------------
# report run
# ---------------------------------------------------------------------------

@main.command("run")
@click.option("--output", default=None, help="Override output .pptx path.")
@click.option("--include-costs", is_flag=True, default=False, help="Include cost analysis slide.")
@click.option("--include-security", is_flag=True, default=False, help="Include security slide.")
@click.option("--skip-diagram", is_flag=True, default=False, help="Skip ARI network diagram generation.")
@click.option("--open", "open_after", is_flag=True, default=False, help="Open the report after generation.")
@click.option(
    "--timeout",
    default=600,
    show_default=True,
    help="Timeout (seconds) per subscription ARI run.",
)
def cmd_run(
    output: str | None,
    include_costs: bool,
    include_security: bool,
    skip_diagram: bool,
    open_after: bool,
    timeout: int,
) -> None:
    """Run full report generation pipeline (COLLECT → PARSE → ANALYZE → RENDER)."""
    config_path = get_config_path()
    if not config_path.exists():
        console.print("[bold red]No configuration found. Run `report init` first.[/bold red]")
        sys.exit(1)

    config: dict = json.loads(config_path.read_text(encoding="utf-8"))

    # Apply env-var overrides
    import os
    if os.environ.get("REPORT_TENANT_ID"):
        config["tenant_id"] = os.environ["REPORT_TENANT_ID"]
    if os.environ.get("REPORT_CUSTOMER_NAME"):
        config["customer_name"] = os.environ["REPORT_CUSTOMER_NAME"]
    if os.environ.get("REPORT_SUBSCRIPTION_IDS"):
        ids = os.environ["REPORT_SUBSCRIPTION_IDS"].split(",")
        config["subscriptions"] = [{"id": s.strip(), "name": s.strip()} for s in ids]
    if os.environ.get("REPORT_OUTPUT_DIR"):
        config["report_dir"] = os.environ["REPORT_OUTPUT_DIR"]

    # Apply CLI flag overrides
    if include_costs:
        config["options"]["include_costs"] = True
    if include_security:
        config["options"]["include_security"] = True
    if skip_diagram:
        config["options"]["skip_diagram"] = True

    options = config["options"]

    report_dir: Path = get_report_dir()
    raw_dir = report_dir / "data" / "raw"
    processed_dir = report_dir / "data" / "processed"
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    # ---- COLLECT ----
    console.rule("[bold blue]Phase 1: COLLECT[/bold blue]")
    collect_all(
        tenant_id=config["tenant_id"],
        subscriptions=config["subscriptions"],
        raw_dir=raw_dir,
        options=options,
        timeout=timeout,
        console=console,
    )

    # ---- PARSE ----
    console.rule("[bold blue]Phase 2: PARSE[/bold blue]")
    parse_all(raw_dir=raw_dir, processed_dir=processed_dir, subscriptions=config["subscriptions"], options=options, console=console)

    # ---- ANALYZE ----
    console.rule("[bold blue]Phase 3: ANALYZE[/bold blue]")
    findings_path = report_dir / "findings.json"
    analyze(processed_dir=processed_dir, findings_path=findings_path, options=options, console=console)

    # ---- RENDER ----
    console.rule("[bold blue]Phase 4: RENDER[/bold blue]")
    from datetime import date
    safe_customer = config["customer_name"].replace(" ", "-").lower()
    default_output = Path(config.get("report_dir", "./reports")) / f"{safe_customer}_{date.today().isoformat()}.pptx"
    output_path = Path(output) if output else default_output
    output_path.parent.mkdir(parents=True, exist_ok=True)

    template_path_str = config.get("template_path", "./templates/azure-report.pptx")
    template_path = Path(template_path_str)

    render(
        processed_dir=processed_dir,
        findings_path=findings_path,
        template_path=template_path,
        output_path=output_path,
        config=config,
        options=options,
        console=console,
    )

    console.print(Panel(f"[bold green]Report generated:[/bold green] {output_path}", expand=False))

    if open_after:
        _open_file(output_path)


def _open_file(path: Path) -> None:
    import platform
    import subprocess
    system = platform.system()
    if system == "Windows":
        import os
        os.startfile(str(path))
    elif system == "Darwin":
        subprocess.run(["open", str(path)], check=False)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)
