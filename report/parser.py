"""Parse ARI Excel outputs into structured JSON per domain."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from rich.console import Console

from report.utils.logger import get_logger

logger = get_logger(__name__)

# Maps ARI sheet names → output JSON file names
SHEET_MAP: dict[str, str] = {
    "VirtualMachines": "compute",
    "Disks": "compute",          # merged into compute.json
    "StorageAccounts": "storage",
    "SQLDatabases": "database",
    "CosmosDB": "database",
    "PostgreSQL": "database",
    "VirtualNetworks": "networking",
    "Subnets": "networking",
    "NetworkSecurityGroups": "networking",
    "Advisor": "advisor",
    "Overview": "overview",
    "SecurityCenter": "security",
    "Costs": "costs",
}


def _read_sheet(xlsx_path: Path, sheet_name: str, sub_id: str, sub_name: str) -> pd.DataFrame | None:
    """Read one sheet from an ARI xlsx; return None if sheet is absent or empty."""
    try:
        df = pd.read_excel(xlsx_path, sheet_name=sheet_name, engine="openpyxl")
        if df.empty:
            return None
        df["subscription_id"] = sub_id
        df["subscription_name"] = sub_name
        return df
    except Exception as exc:
        logger.debug("Sheet '%s' not found in %s: %s", sheet_name, xlsx_path.name, exc)
        return None


def _find_xlsx(raw_dir: Path, sub_id: str) -> Path | None:
    prefix = f"ari-{sub_id[:8]}"
    matches = sorted(raw_dir.glob(f"{prefix}*.xlsx"))
    return matches[-1] if matches else None


def parse_all(
    raw_dir: Path,
    processed_dir: Path,
    subscriptions: list[dict],
    options: dict,
    console: Console,
) -> None:
    """
    Read all ARI xlsx files, merge per domain, write JSON to processed_dir.
    """
    # Accumulate frames per domain
    domain_frames: dict[str, list[pd.DataFrame]] = {}

    for sub in subscriptions:
        sub_id = sub["id"]
        sub_name = sub.get("name", sub_id)
        xlsx_path = _find_xlsx(raw_dir, sub_id)

        if xlsx_path is None:
            console.print(f"  [yellow]No ARI output for {sub_name} ({sub_id[:8]}…) — skipping[/yellow]")
            continue

        console.print(f"  Parsing [bold]{sub_name}[/bold] ← {xlsx_path.name}")

        for sheet_name, domain in SHEET_MAP.items():
            # Skip conditional sheets
            if sheet_name == "SecurityCenter" and not options.get("include_security"):
                continue
            if sheet_name == "Costs" and not options.get("include_costs"):
                continue

            df = _read_sheet(xlsx_path, sheet_name, sub_id, sub_name)
            if df is not None:
                domain_frames.setdefault(domain, []).append(df)

    # Merge and write JSON
    for domain, frames in domain_frames.items():
        merged = pd.concat(frames, ignore_index=True)
        out_path = processed_dir / f"{domain}.json"
        records = merged.where(pd.notnull(merged), None).to_dict(orient="records")
        out_path.write_text(json.dumps(records, indent=2, default=str), encoding="utf-8")
        console.print(f"  [green]✓[/green] {domain}.json ({len(records)} rows)")
