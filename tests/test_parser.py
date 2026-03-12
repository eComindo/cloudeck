"""Unit tests for parser.py."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from report.parser import parse_all, _find_xlsx


@pytest.fixture
def tmp_dirs(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    processed_dir = tmp_path / "processed"
    processed_dir.mkdir()
    return raw_dir, processed_dir


def _make_xlsx(path: Path, sheets: dict[str, pd.DataFrame]) -> None:
    with pd.ExcelWriter(str(path), engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)


def test_find_xlsx_returns_latest(tmp_dirs):
    raw_dir, _ = tmp_dirs
    sub_id = "aabbccdd-0000-0000-0000-000000000000"
    prefix = f"ari-{sub_id[:8]}"
    (raw_dir / f"{prefix}_2026-01-01.xlsx").touch()
    later = raw_dir / f"{prefix}_2026-02-01.xlsx"
    later.touch()
    result = _find_xlsx(raw_dir, sub_id)
    assert result == later


def test_find_xlsx_returns_none_when_missing(tmp_dirs):
    raw_dir, _ = tmp_dirs
    assert _find_xlsx(raw_dir, "nonexistent-id") is None


def test_parse_all_produces_compute_json(tmp_dirs):
    raw_dir, processed_dir = tmp_dirs
    sub_id = "aabbccdd-0000-0000-0000-000000000000"
    xlsx_path = raw_dir / f"ari-{sub_id[:8]}_2026-01-01.xlsx"

    df = pd.DataFrame({"VMName": ["vm-01"], "PowerState": ["Running"], "Location": ["eastus"]})
    _make_xlsx(xlsx_path, {"VirtualMachines": df})

    parse_all(
        raw_dir=raw_dir,
        processed_dir=processed_dir,
        subscriptions=[{"id": sub_id, "name": "Production"}],
        options={},
        console=MagicMock(),
    )

    out = processed_dir / "compute.json"
    assert out.exists()
    records = json.loads(out.read_text())
    assert len(records) == 1
    assert records[0]["VMName"] == "vm-01"
    assert records[0]["subscription_id"] == sub_id


def test_parse_all_skips_missing_xlsx(tmp_dirs):
    raw_dir, processed_dir = tmp_dirs
    console = MagicMock()
    parse_all(
        raw_dir=raw_dir,
        processed_dir=processed_dir,
        subscriptions=[{"id": "nonexistent-id-0000-0000", "name": "Test"}],
        options={},
        console=console,
    )
    # Should not raise, should print warning
    assert not (processed_dir / "compute.json").exists()
