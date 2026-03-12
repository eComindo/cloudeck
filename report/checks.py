"""Prerequisite checker for azure-report-kit."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass

from rich.console import Console
from rich.table import Table


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str
    fix_hint: str


def _run(cmd: list[str]) -> tuple[bool, str]:
    """Run a command silently; return (success, stdout+stderr)."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )
        return result.returncode == 0, (result.stdout + result.stderr).strip()
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)


def check_pwsh() -> CheckResult:
    ok, out = _run(["pwsh", "--version"])
    return CheckResult(
        name="PowerShell 7+ (pwsh)",
        passed=ok,
        detail=out.splitlines()[0] if out else "Not found",
        fix_hint="Download from https://aka.ms/powershell",
    )


def check_az_module() -> CheckResult:
    ok, out = _run(["pwsh", "-NonInteractive", "-Command", "Get-Module Az -ListAvailable | Select-Object -First 1 -ExpandProperty Version | Write-Output"])
    return CheckResult(
        name="Az PowerShell module",
        passed=ok and bool(out),
        detail=f"Version {out}" if ok and out else "Not installed",
        fix_hint="pwsh -Command \"Install-Module Az -Scope CurrentUser -Force\"",
    )


def check_ari_module() -> CheckResult:
    ok, out = _run(["pwsh", "-NonInteractive", "-Command", "Get-Module AzureResourceInventory -ListAvailable | Select-Object -First 1 -ExpandProperty Version | Write-Output"])
    return CheckResult(
        name="AzureResourceInventory module",
        passed=ok and bool(out),
        detail=f"Version {out}" if ok and out else "Not installed",
        fix_hint="pwsh -Command \"Install-Module AzureResourceInventory -Scope CurrentUser -Force\"",
    )


def check_python() -> CheckResult:
    import sys
    version = sys.version_info
    ok = version >= (3, 11)
    return CheckResult(
        name="Python 3.11+",
        passed=ok,
        detail=f"{version.major}.{version.minor}.{version.micro}",
        fix_hint="Download from https://python.org",
    )


def check_pip_deps() -> CheckResult:
    packages = ["pptx", "pandas", "click", "openpyxl", "rich"]
    missing = []
    for pkg in packages:
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)
    ok = len(missing) == 0
    return CheckResult(
        name="Python pip dependencies",
        passed=ok,
        detail="All installed" if ok else f"Missing: {', '.join(missing)}",
        fix_hint="pip install -r requirements.txt",
    )


def check_azure_login() -> CheckResult:
    ok, out = _run(["pwsh", "-NonInteractive", "-Command", "(Get-AzContext).Account.Id"])
    logged_in = ok and bool(out) and "null" not in out.lower()
    return CheckResult(
        name="Azure login (Get-AzContext)",
        passed=logged_in,
        detail=out.strip() if logged_in else "Not logged in",
        fix_hint='pwsh -Command "Connect-AzAccount"',
    )


def run_all_checks(console: Console) -> bool:
    results = [
        check_python(),
        check_pip_deps(),
        check_pwsh(),
        check_az_module(),
        check_ari_module(),
        check_azure_login(),
    ]

    table = Table(show_header=True, header_style="bold")
    table.add_column("Prerequisite")
    table.add_column("Status", justify="center")
    table.add_column("Detail")

    all_passed = True
    for r in results:
        status = "[green]✓ OK[/green]" if r.passed else "[red]✗ MISSING[/red]"
        table.add_row(r.name, status, r.detail)
        if not r.passed:
            all_passed = False

    console.print(table)

    failed = [r for r in results if not r.passed]
    if failed:
        console.print("\n[bold]Fix instructions:[/bold]")
        for r in failed:
            console.print(f"  [yellow]{r.name}[/yellow]: {r.fix_hint}")

    return all_passed
