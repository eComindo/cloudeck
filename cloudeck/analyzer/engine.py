"""Rule engine — runs all domain rule modules and computes health scores."""
from __future__ import annotations

from cloudeck.analyzer.models import Finding, FindingCounter, HealthScore, compute_health_score
from cloudeck.analyzer.rules_compute import analyze_compute
from cloudeck.analyzer.rules_storage import analyze_storage
from cloudeck.analyzer.rules_database import analyze_database
from cloudeck.analyzer.rules_networking import analyze_networking
from cloudeck.analyzer.rules_security import analyze_security
from cloudeck.analyzer.rules_cost import analyze_cost
from cloudeck.analyzer.rules_kubernetes import analyze_kubernetes
from cloudeck.analyzer.rules_middleware import analyze_middleware
from cloudeck.config import Config
from cloudeck.parser import ProcessedData


def analyze(
    data: ProcessedData,
    config: Config,
) -> tuple[list[Finding], dict[str, HealthScore]]:
    """Run all rule modules and return findings + per-subscription health scores."""
    counter = FindingCounter()

    # Build advisor right-size resource IDs for VM-002
    right_size_ids = {
        r.resource_id
        for r in data.advisor_recs
        if r.category == "Cost" and "right-siz" in r.short_description.lower()
    }

    findings: list[Finding] = []
    findings.extend(analyze_compute(data.vms, data.disks, right_size_ids, counter))
    findings.extend(analyze_storage(data.storage_accounts, counter))
    findings.extend(analyze_database(data.databases, counter))
    findings.extend(analyze_networking(data.vnets, data.nsgs, data.public_ips, counter))
    findings.extend(analyze_kubernetes(data.kubernetes_clusters, counter))
    findings.extend(analyze_middleware(data.middleware_resources, counter))

    if not config.options.skip_security:
        findings.extend(analyze_security(data.secure_scores, data.assessments, data.alerts, counter))

    if not config.options.skip_cost:
        findings.extend(analyze_cost(
            data.cost_summaries,
            data.public_ips,
            data.disks,
            data.advisor_recs,
            counter,
        ))

    # Per-subscription health scores
    health_scores: dict[str, HealthScore] = {}
    for sub in config.subscriptions:
        health_scores[sub.id] = compute_health_score(findings, subscription_id=sub.id)

    return findings, health_scores
