"""Prerequisite checks for cloudeck."""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass


@dataclass
class CheckResult:
    item: str
    passed: bool
    detail: str
    fix_instruction: str = ""


def _run_sync(args: list[str], timeout: int = 15) -> tuple[int, str, str]:
    """Run a subprocess synchronously. Returns (returncode, stdout, stderr)."""
    try:
        result = subprocess.run(
            args, capture_output=True, text=True, timeout=timeout
        )
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        return 1, "", str(exc)


def run_checks() -> list[CheckResult]:
    results: list[CheckResult] = []
    az = shutil.which("az") or shutil.which("az.cmd")

    # 1. Az CLI on PATH
    if az:
        results.append(CheckResult(item="Az CLI", passed=True, detail=az))
    else:
        results.append(CheckResult(
            item="Az CLI", passed=False,
            detail="not found on PATH",
            fix_instruction="Install from https://aka.ms/install-azure-cli",
        ))

    # 2. Az CLI version >= 2.40.0
    if az:
        rc, out, _ = _run_sync([az, "version", "-o", "json"])
        if rc == 0:
            try:
                data = json.loads(out)
                ver_str = data.get("azure-cli", "0.0.0")
                parts = [int(x) for x in ver_str.split(".")[:3]]
                ok = tuple(parts) >= (2, 40, 0)
                results.append(CheckResult(
                    item="Az CLI version",
                    passed=ok,
                    detail=ver_str if ok else f"{ver_str} (need ≥ 2.40.0)",
                    fix_instruction="" if ok else "Run: az upgrade",
                ))
            except Exception:
                results.append(CheckResult(
                    item="Az CLI version", passed=False,
                    detail="could not parse version",
                    fix_instruction="Run: az upgrade",
                ))
        else:
            results.append(CheckResult(
                item="Az CLI version", passed=False,
                detail="az version failed",
                fix_instruction="Run: az upgrade",
            ))
    else:
        results.append(CheckResult(item="Az CLI version", passed=False,
                                   detail="skipped (az not found)"))

    # 3. resource-graph extension
    if az:
        rc, out, _ = _run_sync([az, "extension", "show", "--name", "resource-graph", "-o", "json"])
        if rc == 0:
            results.append(CheckResult(item="resource-graph", passed=True, detail="extension installed"))
        else:
            results.append(CheckResult(
                item="resource-graph", passed=False,
                detail="extension not installed",
                fix_instruction="Run: az extension add --name resource-graph",
            ))
    else:
        results.append(CheckResult(item="resource-graph", passed=False,
                                   detail="skipped (az not found)"))

    # 4. Azure authentication
    if az:
        rc, out, _ = _run_sync([az, "account", "show", "-o", "json"])
        if rc == 0:
            try:
                data = json.loads(out)
                user = (data.get("user") or {}).get("name", "unknown")
                results.append(CheckResult(item="Authentication", passed=True,
                                           detail=f"logged in as {user}"))
            except Exception:
                results.append(CheckResult(item="Authentication", passed=True, detail="logged in"))
        else:
            results.append(CheckResult(
                item="Authentication", passed=False,
                detail="not logged in or session expired",
                fix_instruction="Run: az login",
            ))
    else:
        results.append(CheckResult(item="Authentication", passed=False,
                                   detail="skipped (az not found)"))

    # 5. Python version >= 3.11
    ver = sys.version_info
    ok = ver >= (3, 11)
    results.append(CheckResult(
        item="Python",
        passed=ok,
        detail=f"{ver.major}.{ver.minor}.{ver.micro}" + ("" if ok else " (need ≥ 3.11)"),
        fix_instruction="" if ok else "Install Python 3.11+ from https://python.org",
    ))

    # 6-8. Package checks
    for pkg, mod in [("python-pptx", "pptx"), ("pandas", "pandas"), ("rich", "rich")]:
        spec = importlib.util.find_spec(mod)
        if spec is not None:
            try:
                import importlib
                m = importlib.import_module(mod)
                ver_str = getattr(m, "__version__", "installed")
            except Exception:
                ver_str = "installed"
            results.append(CheckResult(item=pkg, passed=True, detail=ver_str))
        else:
            results.append(CheckResult(
                item=pkg, passed=False,
                detail="not installed",
                fix_instruction=f"Run: pip install {pkg}",
            ))

    # 9. Subscription access
    if az:
        rc, out, _ = _run_sync([az, "account", "list", "-o", "json"])
        if rc == 0:
            try:
                subs = json.loads(out)
                count = len(subs) if isinstance(subs, list) else 0
                ok = count > 0
                results.append(CheckResult(
                    item="Subscriptions",
                    passed=ok,
                    detail=f"{count} accessible subscription(s)" if ok else "no accessible subscriptions found",
                    fix_instruction="" if ok else "Run: az login and check your account permissions",
                ))
            except Exception:
                results.append(CheckResult(item="Subscriptions", passed=False,
                                           detail="could not parse account list"))
        else:
            results.append(CheckResult(
                item="Subscriptions", passed=False,
                detail="az account list failed",
                fix_instruction="Run: az login",
            ))
    else:
        results.append(CheckResult(item="Subscriptions", passed=False,
                                   detail="skipped (az not found)"))

    return results
