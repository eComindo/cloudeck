"""Cost analysis rules (COST-001 through COST-005)."""
from __future__ import annotations

from cloudeck.analyzer.models import Finding, FindingCounter
from cloudeck.parser.cost import CostSummary
from cloudeck.parser.networking import PublicIpAddress
from cloudeck.parser.compute import Disk
from cloudeck.parser.advisor import AdvisorRecommendation


def analyze_cost(
    summaries: list[CostSummary],
    public_ips: list[PublicIpAddress],
    disks: list[Disk],
    advisor_recs: list[AdvisorRecommendation],
    counter: FindingCounter,
) -> list[Finding]:
    findings: list[Finding] = []

    for summary in summaries:
        if not summary.data_available:
            continue

        # COST-001: No budget alert
        if not summary.has_budget_alert:
            findings.append(Finding(
                instance_id=counter.next("COST-001"),
                rule_id="COST-001",
                severity="warning",
                category="cost",
                subscription_id=summary.subscription_id,
                subscription_name=summary.subscription_name,
                resource_id=f"/subscriptions/{summary.subscription_id}",
                resource_name=summary.subscription_name,
                resource_type="Subscription",
                title="No budget alert configured",
                message=f"Subscription '{summary.subscription_name}' has no Azure Budget alert configured.",
                recommendation="Create a budget alert in Azure Cost Management to track spend and get notified on thresholds.",
                effort="low",
            ))

        # COST-002: Month-over-month increase > 20%
        if summary.mom_change_pct > 20:
            findings.append(Finding(
                instance_id=counter.next("COST-002"),
                rule_id="COST-002",
                severity="warning",
                category="cost",
                subscription_id=summary.subscription_id,
                subscription_name=summary.subscription_name,
                resource_id=f"/subscriptions/{summary.subscription_id}",
                resource_name=summary.subscription_name,
                resource_type="Subscription",
                title=f"MoM cost increase of {summary.mom_change_pct:.1f}%",
                message=(
                    f"Subscription '{summary.subscription_name}' increased by "
                    f"{summary.mom_change_pct:.1f}% from ${summary.previous_month_usd:,.2f} "
                    f"to ${summary.current_month_usd:,.2f}."
                ),
                recommendation="Review cost breakdown in Azure Cost Management to identify the source of the increase.",
                effort="low",
            ))

    # COST-003: Orphaned public IPs
    orphan_pips = [p for p in public_ips if not p.is_attached]
    if orphan_pips:
        for pip in orphan_pips:
            findings.append(Finding(
                instance_id=counter.next("COST-003"),
                rule_id="COST-003",
                severity="info",
                category="cost",
                subscription_id=pip.subscription_id,
                subscription_name=pip.subscription_name,
                resource_id=pip.id,
                resource_name=pip.name,
                resource_type="PublicIPAddress",
                title="Idle public IP address incurring cost",
                message=f"Public IP '{pip.name}' is not attached and incurs idle charges.",
                recommendation="Delete the public IP if it is no longer needed.",
                effort="low",
                estimated_savings_usd=87.6,
            ))

    # COST-004: Unattached disks cost
    unattached_disks = [d for d in disks if d.disk_state == "Unattached"]
    for disk in unattached_disks:
        monthly_estimate = disk.disk_size_gb * 0.04  # rough Standard_LRS rate
        findings.append(Finding(
            instance_id=counter.next("COST-004"),
            rule_id="COST-004",
            severity="info",
            category="cost",
            subscription_id=disk.subscription_id,
            subscription_name=disk.subscription_name,
            resource_id=disk.id,
            resource_name=disk.name,
            resource_type="Disk",
            title="Unattached disk incurring storage cost",
            message=f"Disk '{disk.name}' ({disk.disk_size_gb} GB, {disk.sku_name}) is unused.",
            recommendation="Delete or snapshot the disk to eliminate idle storage costs.",
            effort="low",
            estimated_savings_usd=round(monthly_estimate * 12, 2),
        ))

    # COST-005: High-impact Advisor cost recommendation
    high_cost_recs = [
        r for r in advisor_recs
        if r.category == "Cost" and r.impact == "High"
    ]
    for rec in high_cost_recs:
        findings.append(Finding(
            instance_id=counter.next("COST-005"),
            rule_id="COST-005",
            severity="warning",
            category="cost",
            subscription_id=rec.subscription_id,
            subscription_name=rec.subscription_name,
            resource_id=rec.resource_id,
            resource_name=rec.short_description[:80],
            resource_type="AdvisorRecommendation",
            title="High-impact cost recommendation (Advisor)",
            message=rec.short_description,
            recommendation="Review and act on this Azure Advisor cost recommendation.",
            effort="medium",
            estimated_savings_usd=rec.estimated_annual_savings_usd,
        ))

    return findings
