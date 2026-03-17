"""Unit tests for all 7 parser modules.

Tests use the fixture JSON files in tests/fixtures/ to verify:
- Normalized field names
- Correct type detection
- subscription_name enrichment
- data_available detection in cost parser
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent.parent / "fixtures"

SUB_NAMES = {"sub-001": "Production", "sub-002": "Non-Production"}


# ---------------------------------------------------------------------------
# compute parser
# ---------------------------------------------------------------------------


class TestComputeParser:
    @pytest.fixture(autouse=True)
    def _load_fixture(self):
        raw = json.loads((FIXTURES / "sample_compute.json").read_text())
        self.raw = raw["data"]

    def test_parses_two_vms(self):
        from cloudeck.parser.compute import parse_compute
        vms, _ = parse_compute(self.raw, SUB_NAMES)
        assert len(vms) == 2

    def test_parses_one_disk(self):
        from cloudeck.parser.compute import parse_compute
        _, disks = parse_compute(self.raw, SUB_NAMES)
        assert len(disks) == 1

    def test_running_vm_status_normalized(self):
        from cloudeck.parser.compute import parse_compute
        vms, _ = parse_compute(self.raw, SUB_NAMES)
        running = [vm for vm in vms if vm.name == "vm-web-01"]
        assert len(running) == 1
        assert running[0].status == "running"

    def test_deallocated_vm_status_normalized(self):
        from cloudeck.parser.compute import parse_compute
        vms, _ = parse_compute(self.raw, SUB_NAMES)
        deallocated = [vm for vm in vms if vm.name == "vm-db-01"]
        assert len(deallocated) == 1
        assert deallocated[0].status == "deallocated"

    def test_subscription_name_enriched(self):
        from cloudeck.parser.compute import parse_compute
        vms, _ = parse_compute(self.raw, SUB_NAMES)
        assert all(vm.subscription_name == "Production" for vm in vms)

    def test_unmanaged_disk_detected(self):
        from cloudeck.parser.compute import parse_compute
        vms, _ = parse_compute(self.raw, SUB_NAMES)
        db_vm = next(vm for vm in vms if vm.name == "vm-db-01")
        assert db_vm.has_managed_disk is False
        assert db_vm.os_disk_type == "Unmanaged"

    def test_orphaned_disk_state(self):
        from cloudeck.parser.compute import parse_compute
        _, disks = parse_compute(self.raw, SUB_NAMES)
        assert disks[0].disk_state == "Unattached"


# ---------------------------------------------------------------------------
# storage parser
# ---------------------------------------------------------------------------


class TestStorageParser:
    @pytest.fixture(autouse=True)
    def _load_fixture(self):
        raw = json.loads((FIXTURES / "sample_storage.json").read_text())
        self.raw = raw["data"]

    def test_parses_two_accounts(self):
        from cloudeck.parser.storage import parse_storage
        accounts = parse_storage(self.raw, SUB_NAMES)
        assert len(accounts) == 2

    def test_public_access_normalized(self):
        from cloudeck.parser.storage import parse_storage
        accounts = parse_storage(self.raw, SUB_NAMES)
        prod = next(a for a in accounts if a.name == "stproddata01")
        assert prod.allow_blob_public_access is True

    def test_https_only_field(self):
        from cloudeck.parser.storage import parse_storage
        accounts = parse_storage(self.raw, SUB_NAMES)
        dev = next(a for a in accounts if a.name == "stdevlogs01")
        assert dev.https_only is False

    def test_lifecycle_policy_detected(self):
        from cloudeck.parser.storage import parse_storage
        accounts = parse_storage(self.raw, SUB_NAMES)
        dev = next(a for a in accounts if a.name == "stdevlogs01")
        assert dev.has_lifecycle_policy is True

    def test_subscription_name_enriched(self):
        from cloudeck.parser.storage import parse_storage
        accounts = parse_storage(self.raw, SUB_NAMES)
        assert all(a.subscription_name == "Production" for a in accounts)


# ---------------------------------------------------------------------------
# database parser
# ---------------------------------------------------------------------------


class TestDatabaseParser:
    @pytest.fixture(autouse=True)
    def _load_fixture(self):
        raw = json.loads((FIXTURES / "sample_database.json").read_text())
        self.raw = raw["data"]

    def test_parses_databases(self):
        from cloudeck.parser.database import parse_database
        databases = parse_database(self.raw, SUB_NAMES)
        assert len(databases) >= 1

    def test_subscription_name_enriched(self):
        from cloudeck.parser.database import parse_database
        databases = parse_database(self.raw, SUB_NAMES)
        assert all(db.subscription_name == "Production" for db in databases)


# ---------------------------------------------------------------------------
# networking parser
# ---------------------------------------------------------------------------


class TestNetworkingParser:
    @pytest.fixture(autouse=True)
    def _load_fixture(self):
        raw = json.loads((FIXTURES / "sample_networking.json").read_text())
        self.raw = raw["data"]

    def test_parses_vnet(self):
        from cloudeck.parser.networking import parse_networking
        vnets, _, _ = parse_networking(self.raw, SUB_NAMES)
        assert len(vnets) == 1
        assert vnets[0].name == "vnet-prod-01"

    def test_parses_nsg_with_rules(self):
        from cloudeck.parser.networking import parse_networking
        _, nsgs, _ = parse_networking(self.raw, SUB_NAMES)
        nsg = next(n for n in nsgs if n.name == "nsg-web")
        # Fixture contains allow-ssh + allow-https rules
        assert len(nsg.rules) >= 2

    def test_orphaned_pip_detected(self):
        from cloudeck.parser.networking import parse_networking
        _, _, pips = parse_networking(self.raw, SUB_NAMES)
        orphan = next((p for p in pips if p.name == "pip-orphan-01"), None)
        assert orphan is not None
        assert orphan.is_attached is False

    def test_nsg_rule_fields_normalized(self):
        from cloudeck.parser.networking import parse_networking
        _, nsgs, _ = parse_networking(self.raw, SUB_NAMES)
        nsg = next(n for n in nsgs if n.name == "nsg-web")
        ssh_rule = next(r for r in nsg.rules if r.destination_port == "22")
        assert ssh_rule.direction == "Inbound"
        assert ssh_rule.access == "Allow"
        assert ssh_rule.source_address == "*"

    def test_subscription_name_enriched(self):
        from cloudeck.parser.networking import parse_networking
        vnets, nsgs, pips = parse_networking(self.raw, SUB_NAMES)
        for vnet in vnets:
            assert vnet.subscription_name == "Production"


# ---------------------------------------------------------------------------
# security parser
# ---------------------------------------------------------------------------


class TestSecurityParser:
    @pytest.fixture(autouse=True)
    def _load_fixture(self):
        raw = json.loads((FIXTURES / "sample_security.json").read_text())
        self.raw_scores = raw["secure_scores"]
        self.raw_assessments = raw["assessments"]
        self.raw_alerts = raw["alerts"]

    def test_parses_secure_score(self):
        from cloudeck.parser.security import parse_security
        scores, _, _ = parse_security(self.raw_scores, self.raw_assessments, self.raw_alerts, SUB_NAMES)
        assert len(scores) == 1
        assert scores[0].percentage == 65.0

    def test_parses_assessments(self):
        from cloudeck.parser.security import parse_security
        _, assessments, _ = parse_security(self.raw_scores, self.raw_assessments, self.raw_alerts, SUB_NAMES)
        assert len(assessments) == 2

    def test_parses_high_alert(self):
        from cloudeck.parser.security import parse_security
        _, _, alerts = parse_security(self.raw_scores, self.raw_assessments, self.raw_alerts, SUB_NAMES)
        assert len(alerts) == 1
        assert alerts[0].severity == "High"
        assert alerts[0].status == "Active"


# ---------------------------------------------------------------------------
# advisor parser
# ---------------------------------------------------------------------------


class TestAdvisorParser:
    @pytest.fixture(autouse=True)
    def _load_fixture(self):
        raw = json.loads((FIXTURES / "sample_advisor.json").read_text())
        # Advisor fixture may be a list or dict with a "data" key
        self.raw = raw if isinstance(raw, list) else raw.get("data", [])

    def test_parses_recommendations(self):
        from cloudeck.parser.advisor import parse_advisor
        recs = parse_advisor(self.raw, SUB_NAMES)
        assert len(recs) >= 1

    def test_category_normalized(self):
        from cloudeck.parser.advisor import parse_advisor
        recs = parse_advisor(self.raw, SUB_NAMES)
        for rec in recs:
            assert rec.category  # non-empty string


# ---------------------------------------------------------------------------
# cost parser
# ---------------------------------------------------------------------------


class TestCostParser:
    @pytest.fixture(autouse=True)
    def _load_fixture(self):
        raw = json.loads((FIXTURES / "sample_cost.json").read_text())
        self.raw_current = raw["current"]
        self.raw_previous = raw["previous"]

    def test_parses_cost_entries(self):
        from cloudeck.parser.cost import parse_cost
        entries, _ = parse_cost(self.raw_current, self.raw_previous, SUB_NAMES)
        assert len(entries) > 0

    def test_data_available_true_when_data_present(self):
        from cloudeck.parser.cost import parse_cost
        _, summaries = parse_cost(self.raw_current, self.raw_previous, SUB_NAMES)
        assert any(s.data_available for s in summaries)

    def test_data_not_available_when_both_none(self):
        from cloudeck.parser.cost import parse_cost
        sub_names_single = {"sub-001": "Production"}
        _, summaries = parse_cost(None, None, sub_names_single)
        assert all(not s.data_available for s in summaries)

    def test_mom_change_computed(self):
        from cloudeck.parser.cost import parse_cost
        _, summaries = parse_cost(self.raw_current, self.raw_previous, SUB_NAMES)
        sub_summary = next(s for s in summaries if s.subscription_id == "sub-001")
        # current = 450+120+7.30 = 577.30, previous = 380+100 = 480
        # MoM = (577.30 - 480) / 480 * 100 ≈ 20.3%
        assert sub_summary.current_month_usd == pytest.approx(577.30)
        assert sub_summary.previous_month_usd == pytest.approx(480.00)
        assert sub_summary.mom_change_pct == pytest.approx(20.3, abs=0.5)

    def test_entries_have_period_field(self):
        from cloudeck.parser.cost import parse_cost
        entries, _ = parse_cost(self.raw_current, self.raw_previous, SUB_NAMES)
        current_entries = [e for e in entries if e.period == "current"]
        previous_entries = [e for e in entries if e.period == "previous"]
        assert len(current_entries) > 0
        assert len(previous_entries) > 0
