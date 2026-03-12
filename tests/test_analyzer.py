"""Unit tests for analyzer.py."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from report.analyzer import analyze, _analyze_compute, _analyze_storage, _analyze_networking


# ---------------------------------------------------------------------------
# Compute rules
# ---------------------------------------------------------------------------

def test_vm001_deallocated():
    records = [
        {
            "subscription_id": "sub-1",
            "subscription_name": "Production",
            "id": "/subscriptions/sub-1/resourceGroups/rg/providers/Microsoft.Compute/virtualMachines/vm-idle",
            "name": "vm-idle",
            "PowerState": "Deallocated",
        }
    ]
    findings = _analyze_compute(records)
    vm001 = [f for f in findings if f.id == "VM-001"]
    assert len(vm001) == 1
    assert vm001[0].severity == "warning"


def test_vm003_missing_tags():
    records = [
        {
            "subscription_id": "sub-1",
            "subscription_name": "Production",
            "id": "/subs/sub-1/vm/no-tags",
            "name": "no-tags",
            "PowerState": "Running",
            "Tags": {},
        }
    ]
    findings = _analyze_compute(records)
    vm003 = [f for f in findings if f.id == "VM-003"]
    assert len(vm003) == 1
    assert vm003[0].severity == "info"


# ---------------------------------------------------------------------------
# Storage rules
# ---------------------------------------------------------------------------

def test_st001_public_blob():
    records = [
        {
            "subscription_id": "sub-1",
            "subscription_name": "Production",
            "id": "/subs/sub-1/storage/my-sa",
            "name": "my-sa",
            "AllowBlobPublicAccess": "true",
        }
    ]
    findings = _analyze_storage(records)
    st001 = [f for f in findings if f.id == "ST-001"]
    assert len(st001) == 1
    assert st001[0].severity == "critical"


def test_st004_lrs_in_prod():
    records = [
        {
            "subscription_id": "sub-1",
            "subscription_name": "Production",
            "id": "/subs/sub-1/storage/sa-lrs",
            "name": "sa-lrs",
            "Replication": "LRS",
        }
    ]
    findings = _analyze_storage(records)
    st004 = [f for f in findings if f.id == "ST-004"]
    assert len(st004) == 1


# ---------------------------------------------------------------------------
# Networking rules
# ---------------------------------------------------------------------------

def test_net001_open_ssh():
    records = [
        {
            "subscription_id": "sub-1",
            "subscription_name": "Production",
            "id": "/subs/sub-1/nsg/nsg-open",
            "name": "nsg-open",
            "Type": "Microsoft.Network/networkSecurityGroups/securityRules",
            "Direction": "Inbound",
            "Access": "Allow",
            "SourceAddressPrefix": "*",
            "DestinationPortRange": "22",
        }
    ]
    findings = _analyze_networking(records)
    net001 = [f for f in findings if f.id == "NET-001"]
    assert len(net001) == 1
    assert net001[0].severity == "critical"


def test_net003_subnet_no_nsg():
    records = [
        {
            "subscription_id": "sub-1",
            "subscription_name": "Production",
            "id": "/subs/sub-1/subnet/snet-app",
            "name": "snet-app",
            "Type": "Microsoft.Network/virtualNetworks/subnets",
            "NSG": None,
        }
    ]
    findings = _analyze_networking(records)
    net003 = [f for f in findings if f.id == "NET-003"]
    assert len(net003) == 1


# ---------------------------------------------------------------------------
# Full analyze() integration
# ---------------------------------------------------------------------------

def test_analyze_writes_findings_json(tmp_path):
    processed_dir = tmp_path / "processed"
    processed_dir.mkdir()
    findings_path = tmp_path / "findings.json"

    (processed_dir / "compute.json").write_text(json.dumps([
        {
            "subscription_id": "sub-1",
            "subscription_name": "Prod",
            "id": "vm-1",
            "name": "vm-idle",
            "PowerState": "Deallocated",
        }
    ]), encoding="utf-8")

    analyze(
        processed_dir=processed_dir,
        findings_path=findings_path,
        options={},
        console=MagicMock(),
    )

    assert findings_path.exists()
    findings = json.loads(findings_path.read_text())
    assert any(f["id"] == "VM-001" for f in findings)


def test_analyze_sorted_by_severity(tmp_path):
    processed_dir = tmp_path / "processed"
    processed_dir.mkdir()
    findings_path = tmp_path / "findings.json"

    (processed_dir / "storage.json").write_text(json.dumps([
        {"subscription_id": "s1", "subscription_name": "Prod", "id": "sa-1", "name": "sa-1", "AllowBlobPublicAccess": "true"},
        {"subscription_id": "s1", "subscription_name": "Prod", "id": "sa-2", "name": "sa-2", "Replication": "LRS"},
    ]), encoding="utf-8")

    analyze(
        processed_dir=processed_dir,
        findings_path=findings_path,
        options={},
        console=MagicMock(),
    )

    findings = json.loads(findings_path.read_text())
    severities = [f["severity"] for f in findings]
    order = {"critical": 0, "warning": 1, "info": 2}
    assert severities == sorted(severities, key=lambda s: order.get(s, 99))
