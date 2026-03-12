"""Unit tests for renderer.py."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest


def test_render_creates_pptx(tmp_path):
    """render() should create a .pptx file at the specified output path."""
    pytest.importorskip("pptx")

    from report.renderer import render

    processed_dir = tmp_path / "processed"
    processed_dir.mkdir()
    findings_path = tmp_path / "findings.json"

    # Write minimal processed data
    (processed_dir / "compute.json").write_text(json.dumps([]), encoding="utf-8")
    (processed_dir / "storage.json").write_text(json.dumps([]), encoding="utf-8")
    (processed_dir / "database.json").write_text(json.dumps([]), encoding="utf-8")
    (processed_dir / "networking.json").write_text(json.dumps([]), encoding="utf-8")
    findings_path.write_text(json.dumps([]), encoding="utf-8")

    output_path = tmp_path / "test-report.pptx"

    render(
        processed_dir=processed_dir,
        findings_path=findings_path,
        template_path=tmp_path / "nonexistent-template.pptx",
        output_path=output_path,
        config={"customer_name": "Test Corp", "subscriptions": [{"id": "sub-1", "name": "Prod"}]},
        options={"include_costs": False, "include_security": False},
        console=MagicMock(),
    )

    assert output_path.exists()
    assert output_path.suffix == ".pptx"


def test_render_with_findings(tmp_path):
    """render() should succeed with non-empty findings."""
    pytest.importorskip("pptx")

    from report.renderer import render

    processed_dir = tmp_path / "processed"
    processed_dir.mkdir()
    findings_path = tmp_path / "findings.json"

    (processed_dir / "compute.json").write_text(json.dumps([
        {"subscription_id": "s1", "subscription_name": "Prod", "name": "vm-1", "PowerState": "Running", "Location": "eastus"},
    ]), encoding="utf-8")
    (processed_dir / "storage.json").write_text(json.dumps([]), encoding="utf-8")
    (processed_dir / "database.json").write_text(json.dumps([]), encoding="utf-8")
    (processed_dir / "networking.json").write_text(json.dumps([]), encoding="utf-8")
    findings_path.write_text(json.dumps([
        {
            "id": "VM-001", "severity": "warning",
            "subscription_id": "s1", "subscription_name": "Prod",
            "resource_id": "vm-id", "resource_name": "vm-idle",
            "resource_type": "VirtualMachine",
            "title": "Idle VM", "message": "VM is deallocated.", "recommendation": "Delete it.", "category": "compute",
        }
    ]), encoding="utf-8")

    output_path = tmp_path / "report-with-findings.pptx"

    render(
        processed_dir=processed_dir,
        findings_path=findings_path,
        template_path=tmp_path / "no-template.pptx",
        output_path=output_path,
        config={"customer_name": "Demo Corp", "subscriptions": [{"id": "s1", "name": "Prod"}]},
        options={"include_costs": False, "include_security": False},
        console=MagicMock(),
    )

    assert output_path.exists()
