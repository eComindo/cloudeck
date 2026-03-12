"""ARI (Azure Resource Inventory) subprocess wrapper."""

from __future__ import annotations

import subprocess
from pathlib import Path

from rich.console import Console

from report.utils.logger import get_logger

logger = get_logger(__name__)


def run_ari(
    tenant_id: str,
    subscription_id: str,
    output_dir: Path,
    report_name: str,
    options: dict,
    timeout: int = 600,
) -> tuple[bool, str]:
    """
    Invoke ARI for a single subscription via PowerShell subprocess.

    Returns (success, error_message).
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    ps_command_parts = [
        "Import-Module AzureResourceInventory -ErrorAction Stop;",
        "Invoke-ARI",
        f"-TenantID '{tenant_id}'",
        f"-SubscriptionID '{subscription_id}'",
        f"-ReportDir '{output_dir.as_posix()}'",
        f"-ReportName '{report_name}'",
    ]

    if options.get("include_security"):
        ps_command_parts.append("-SecurityCenter")
    if options.get("include_costs"):
        ps_command_parts.append("-IncludeCosts")
    if options.get("skip_diagram"):
        ps_command_parts.append("-SkipDiagram")

    cmd = ["pwsh", "-NonInteractive", "-Command", " ".join(ps_command_parts)]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
        )
        if result.returncode != 0:
            return False, (result.stderr or result.stdout).strip()
        return True, ""
    except subprocess.TimeoutExpired:
        return False, f"ARI timed out after {timeout}s for subscription {subscription_id}"
    except FileNotFoundError:
        return False, "pwsh not found. Install PowerShell 7+ from https://aka.ms/powershell"


def collect_all(
    tenant_id: str,
    subscriptions: list[dict],
    raw_dir: Path,
    options: dict,
    timeout: int,
    console: Console,
) -> None:
    """
    Run ARI for every subscription sequentially.

    Logs errors per subscription but continues to the next.
    Raises SystemExit if ALL subscriptions fail.
    """
    failures: list[str] = []

    for sub in subscriptions:
        sub_id: str = sub["id"]
        sub_name: str = sub.get("name", sub_id)
        report_name = f"ari-{sub_id[:8]}"

        console.print(f"  Collecting [bold]{sub_name}[/bold] ({sub_id[:8]}…)")

        success, err = run_ari(
            tenant_id=tenant_id,
            subscription_id=sub_id,
            output_dir=raw_dir,
            report_name=report_name,
            options=options,
            timeout=timeout,
        )

        if success:
            console.print(f"    [green]✓[/green] Done")
        else:
            console.print(f"    [red]✗[/red] Failed: {err}")
            logger.error("ARI failed for %s: %s", sub_id, err)
            failures.append(sub_id)

    if len(failures) == len(subscriptions):
        console.print("[bold red]All subscriptions failed. Aborting.[/bold red]")
        import sys
        sys.exit(1)

    if failures:
        console.print(f"[yellow]Warning: {len(failures)} subscription(s) failed and will be skipped.[/yellow]")
