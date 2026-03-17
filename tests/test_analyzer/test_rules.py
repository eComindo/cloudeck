"""Parametrized unit tests for the analyzer rule modules.

Each test uses direct dataclass instances (no fixture file I/O needed) so the
tests are fast and self-contained. The fixture JSON files were used to derive
realistic field values.
"""
from __future__ import annotations

import pytest

from cloudeck.analyzer.models import FindingCounter
from cloudeck.analyzer.rules_compute import analyze_compute
from cloudeck.analyzer.rules_storage import analyze_storage
from cloudeck.analyzer.rules_networking import analyze_networking
from cloudeck.analyzer.rules_security import analyze_security
from cloudeck.analyzer.rules_cost import analyze_cost

from cloudeck.parser.compute import VirtualMachine, Disk
from cloudeck.parser.storage import StorageAccount
from cloudeck.parser.networking import (
    VirtualNetwork,
    NetworkSecurityGroup,
    NsgRule,
    PublicIpAddress,
)
from cloudeck.parser.security import SecureScore, SecurityAssessment, SecurityAlert
from cloudeck.parser.cost import CostSummary


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _counter() -> FindingCounter:
    return FindingCounter()


def _vm(
    name: str = "vm-test",
    vm_id: str = "/subscriptions/sub-001/resourceGroups/rg/providers/Microsoft.Compute/virtualMachines/vm-test",
    status: str = "running",
    tags: dict | None = None,
    vm_size: str = "Standard_D4s_v3",
    has_managed_disk: bool = True,
    os_disk_type: str = "Premium_LRS",
) -> VirtualMachine:
    return VirtualMachine(
        id=vm_id,
        name=name,
        subscription_id="sub-001",
        subscription_name="Production",
        resource_group="rg",
        location="eastus",
        status=status,
        vm_size=vm_size,
        os_type="Linux",
        os_disk_type=os_disk_type,
        has_managed_disk=has_managed_disk,
        tags=tags or {},
    )


# ---------------------------------------------------------------------------
# VM-001: Deallocated VM
# ---------------------------------------------------------------------------


class TestVM001:
    def test_deallocated_vm_produces_finding(self):
        vm = _vm(status="deallocated")
        findings = analyze_compute([vm], [], set(), _counter())
        vm001 = [f for f in findings if f.rule_id == "VM-001"]
        assert len(vm001) == 1
        assert vm001[0].severity == "warning"

    def test_running_vm_no_finding(self):
        vm = _vm(status="running")
        findings = analyze_compute([vm], [], set(), _counter())
        assert not any(f.rule_id == "VM-001" for f in findings)

    def test_instance_id_format(self):
        vm = _vm(status="deallocated")
        findings = analyze_compute([vm], [], set(), _counter())
        vm001 = [f for f in findings if f.rule_id == "VM-001"]
        # instance_id must be "{RULE_ID}-{seq:04d}"
        assert vm001[0].instance_id == "VM-001-0001"


# ---------------------------------------------------------------------------
# ST-001: Public blob access
# ---------------------------------------------------------------------------


def _storage_account(allow_public: bool = False, https_only: bool = True) -> StorageAccount:
    return StorageAccount(
        id="/subscriptions/sub-001/resourceGroups/rg/providers/Microsoft.Storage/storageAccounts/sttest01",
        name="sttest01",
        subscription_id="sub-001",
        subscription_name="Production",
        resource_group="rg",
        location="eastus",
        kind="StorageV2",
        sku_name="Standard_GRS",
        sku_tier="Standard",
        allow_blob_public_access=allow_public,
        https_only=https_only,
        encryption_enabled=True,
        has_lifecycle_policy=False,
        public_network_access="Enabled",
        tags={},
    )


class TestST001:
    def test_public_blob_access_produces_critical_finding(self):
        sa = _storage_account(allow_public=True)
        findings = analyze_storage([sa], _counter())
        st001 = [f for f in findings if f.rule_id == "ST-001"]
        assert len(st001) == 1
        assert st001[0].severity == "critical"

    def test_no_public_blob_no_finding(self):
        sa = _storage_account(allow_public=False)
        findings = analyze_storage([sa], _counter())
        assert not any(f.rule_id == "ST-001" for f in findings)

    def test_instance_id_format(self):
        sa = _storage_account(allow_public=True)
        findings = analyze_storage([sa], _counter())
        st001 = [f for f in findings if f.rule_id == "ST-001"]
        assert st001[0].instance_id == "ST-001-0001"


# ---------------------------------------------------------------------------
# NET-001: Open SSH to internet
# ---------------------------------------------------------------------------


def _nsg_with_rule(port: str, source: str = "*") -> NetworkSecurityGroup:
    rule = NsgRule(
        name="test-rule",
        direction="Inbound",
        access="Allow",
        protocol="Tcp",
        source_address=source,
        destination_port=port,
        priority=100,
    )
    return NetworkSecurityGroup(
        id="/subscriptions/sub-001/resourceGroups/rg/providers/Microsoft.Network/networkSecurityGroups/nsg-test",
        name="nsg-test",
        subscription_id="sub-001",
        subscription_name="Production",
        resource_group="rg",
        location="eastus",
        rules=[rule],
    )


class TestNET001:
    def test_ssh_open_produces_critical_finding(self):
        nsg = _nsg_with_rule(port="22", source="*")
        findings = analyze_networking([], [nsg], [], _counter())
        net001 = [f for f in findings if f.rule_id == "NET-001"]
        assert len(net001) == 1
        assert net001[0].severity == "critical"

    def test_rdp_open_also_triggers_net001(self):
        nsg = _nsg_with_rule(port="3389", source="0.0.0.0/0")
        findings = analyze_networking([], [nsg], [], _counter())
        net001 = [f for f in findings if f.rule_id == "NET-001"]
        assert len(net001) == 1

    def test_ssh_from_specific_ip_no_finding(self):
        nsg = _nsg_with_rule(port="22", source="10.0.0.0/8")
        findings = analyze_networking([], [nsg], [], _counter())
        assert not any(f.rule_id == "NET-001" for f in findings)

    def test_instance_id_format(self):
        nsg = _nsg_with_rule(port="22")
        findings = analyze_networking([], [nsg], [], _counter())
        net001 = [f for f in findings if f.rule_id == "NET-001"]
        assert net001[0].instance_id == "NET-001-0001"


# ---------------------------------------------------------------------------
# SEC-002: Secure score 50–70% → warning
# ---------------------------------------------------------------------------


def _secure_score(percentage: float) -> SecureScore:
    return SecureScore(
        subscription_id="sub-001",
        subscription_name="Production",
        score=percentage,
        max_score=100.0,
        percentage=percentage,
    )


class TestSEC001_002:
    def test_score_below_50_produces_sec001_critical(self):
        score = _secure_score(45.0)
        findings = analyze_security([score], [], [], _counter())
        sec001 = [f for f in findings if f.rule_id == "SEC-001"]
        assert len(sec001) == 1
        assert sec001[0].severity == "critical"

    def test_score_65_produces_sec002_warning(self):
        """Fixture sample_security.json score is 65% → SEC-002."""
        score = _secure_score(65.0)
        findings = analyze_security([score], [], [], _counter())
        sec002 = [f for f in findings if f.rule_id == "SEC-002"]
        assert len(sec002) == 1
        assert sec002[0].severity == "warning"

    def test_score_above_70_no_sec001_or_sec002(self):
        score = _secure_score(80.0)
        findings = analyze_security([score], [], [], _counter())
        assert not any(f.rule_id in ("SEC-001", "SEC-002") for f in findings)

    def test_instance_id_format_sec002(self):
        score = _secure_score(65.0)
        findings = analyze_security([score], [], [], _counter())
        sec002 = [f for f in findings if f.rule_id == "SEC-002"]
        assert sec002[0].instance_id == "SEC-002-0001"


# ---------------------------------------------------------------------------
# COST-001: No budget alert
# ---------------------------------------------------------------------------


def _cost_summary(has_budget: bool = False, data_available: bool = True) -> CostSummary:
    return CostSummary(
        subscription_id="sub-001",
        subscription_name="Production",
        current_month_usd=577.30,
        previous_month_usd=480.00,
        mom_change_pct=20.3,
        has_budget_alert=has_budget,
        data_available=data_available,
    )


class TestCOST001:
    def test_no_budget_alert_produces_warning(self):
        summary = _cost_summary(has_budget=False)
        findings = analyze_cost([summary], [], [], [], _counter())
        cost001 = [f for f in findings if f.rule_id == "COST-001"]
        assert len(cost001) == 1
        assert cost001[0].severity == "warning"

    def test_has_budget_alert_no_finding(self):
        summary = _cost_summary(has_budget=True)
        findings = analyze_cost([summary], [], [], [], _counter())
        assert not any(f.rule_id == "COST-001" for f in findings)

    def test_data_not_available_no_finding(self):
        summary = _cost_summary(has_budget=False, data_available=False)
        findings = analyze_cost([summary], [], [], [], _counter())
        assert not any(f.rule_id == "COST-001" for f in findings)

    def test_instance_id_format(self):
        summary = _cost_summary(has_budget=False)
        findings = analyze_cost([summary], [], [], [], _counter())
        cost001 = [f for f in findings if f.rule_id == "COST-001"]
        assert cost001[0].instance_id == "COST-001-0001"
