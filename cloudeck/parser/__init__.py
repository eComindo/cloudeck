"""Orchestrates all domain parsers and builds ProcessedData."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from cloudeck.config import Config
from cloudeck.parser.compute import VirtualMachine, Disk, parse_compute
from cloudeck.parser.storage import StorageAccount, parse_storage
from cloudeck.parser.database import DatabaseInstance, parse_database
from cloudeck.parser.networking import VirtualNetwork, NetworkSecurityGroup, PublicIpAddress, parse_networking
from cloudeck.parser.security import SecureScore, SecurityAssessment, SecurityAlert, parse_security
from cloudeck.parser.advisor import AdvisorRecommendation, parse_advisor
from cloudeck.parser.cost import CostEntry, CostSummary, parse_cost
from cloudeck.parser.kubernetes import KubernetesCluster, parse_kubernetes
from cloudeck.parser.middleware import MiddlewareResource, parse_middleware
from cloudeck.utils.paths import get_processed_data_dir

import json
import dataclasses


@dataclass
class ProcessedData:
    vms: list[VirtualMachine] = field(default_factory=list)
    disks: list[Disk] = field(default_factory=list)
    storage_accounts: list[StorageAccount] = field(default_factory=list)
    databases: list[DatabaseInstance] = field(default_factory=list)
    vnets: list[VirtualNetwork] = field(default_factory=list)
    nsgs: list[NetworkSecurityGroup] = field(default_factory=list)
    public_ips: list[PublicIpAddress] = field(default_factory=list)
    secure_scores: list[SecureScore] = field(default_factory=list)
    assessments: list[SecurityAssessment] = field(default_factory=list)
    alerts: list[SecurityAlert] = field(default_factory=list)
    advisor_recs: list[AdvisorRecommendation] = field(default_factory=list)
    cost_entries: list[CostEntry] = field(default_factory=list)
    cost_summaries: list[CostSummary] = field(default_factory=list)
    kubernetes_clusters: list[KubernetesCluster] = field(default_factory=list)
    middleware_resources: list[MiddlewareResource] = field(default_factory=list)


def parse_all(raw: dict[str, Any], config: Config) -> ProcessedData:
    """Parse all raw domain data and return a ProcessedData aggregate."""
    sub_name_by_id = {s.id: s.name for s in config.subscriptions}

    vms, disks = parse_compute(
        raw.get("resources_compute") or [], sub_name_by_id
    )
    storage_accounts = parse_storage(
        raw.get("resources_storage") or [], sub_name_by_id
    )
    databases = parse_database(
        raw.get("resources_database") or [], sub_name_by_id
    )
    vnets, nsgs, public_ips = parse_networking(
        raw.get("resources_networking") or [], sub_name_by_id
    )
    kubernetes_clusters = parse_kubernetes(
        raw.get("resources_kubernetes") or [], sub_name_by_id
    )
    middleware_resources = parse_middleware(
        raw.get("resources_middleware") or [], sub_name_by_id
    )
    scores, assessments, alerts = parse_security(
        raw.get("security_score") or [],
        raw.get("security_assessments") or [],
        raw.get("security_alerts") or [],
        sub_name_by_id,
    )
    advisor_recs = parse_advisor(
        raw.get("advisor_recommendations") or [], sub_name_by_id
    )
    cost_entries, cost_summaries = parse_cost(
        raw.get("cost_current"),
        raw.get("cost_previous"),
        sub_name_by_id,
    )

    data = ProcessedData(
        vms=vms,
        disks=disks,
        storage_accounts=storage_accounts,
        databases=databases,
        vnets=vnets,
        nsgs=nsgs,
        public_ips=public_ips,
        secure_scores=scores,
        assessments=assessments,
        alerts=alerts,
        advisor_recs=advisor_recs,
        cost_entries=cost_entries,
        cost_summaries=cost_summaries,
        kubernetes_clusters=kubernetes_clusters,
        middleware_resources=middleware_resources,
    )

    # Persist all processed files
    _save_all(data)
    return data


def _save_all(data: ProcessedData) -> None:
    out_dir = get_processed_data_dir()
    out_dir.mkdir(parents=True, exist_ok=True)

    def _serialize(obj: Any) -> Any:
        if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            return dataclasses.asdict(obj)
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

    def _write(name: str, payload: Any) -> None:
        (out_dir / f"{name}.json").write_text(
            json.dumps(payload, indent=2, default=_serialize), encoding="utf-8"
        )

    _write("compute", {"vms": data.vms, "disks": data.disks})
    _write("storage", data.storage_accounts)
    _write("database", data.databases)

    from cloudeck.parser.networking import NsgRule
    def _nsg_dict(n: NetworkSecurityGroup) -> dict:
        d = dataclasses.asdict(n)
        return d

    _write("networking", {
        "vnets": data.vnets,
        "nsgs": data.nsgs,
        "public_ips": data.public_ips,
    })
    _write("security", {
        "scores": data.secure_scores,
        "assessments": data.assessments,
        "alerts": data.alerts,
    })
    _write("advisor", data.advisor_recs)
    _write("cost", {"entries": data.cost_entries, "summaries": data.cost_summaries})
    _write("kubernetes", data.kubernetes_clusters)
    _write("middleware", data.middleware_resources)
