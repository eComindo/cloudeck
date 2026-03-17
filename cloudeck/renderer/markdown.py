"""MarkdownReportRenderer — generates a Markdown (.md) report."""
from __future__ import annotations

from collections import Counter
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cloudeck.analyzer import AnalysisResult
    from cloudeck.config import Config
    from cloudeck.parser import ProcessedData
    from cloudeck.renderer.base import ReportMetadata


_SEV_BADGE = {
    "critical": "🔴 Critical",
    "warning":  "🟡 Warning",
    "info":     "🔵 Info",
}

_EFFORT_BADGE = {
    "low":    "Low",
    "medium": "Medium",
    "high":   "High",
}


def _health_bar(score: float) -> str:
    filled = round(score / 10)
    return "█" * filled + "░" * (10 - filled)


def _section(title: str, level: int = 2) -> str:
    return f"\n{'#' * level} {title}\n"


def _table(headers: list[str], rows: list[list[str]]) -> str:
    col_widths = [max(len(h), max((len(str(r[i])) for r in rows), default=0)) for i, h in enumerate(headers)]
    sep = "| " + " | ".join("-" * w for w in col_widths) + " |"
    header_row = "| " + " | ".join(h.ljust(col_widths[i]) for i, h in enumerate(headers)) + " |"
    data_rows = [
        "| " + " | ".join(str(r[i]).ljust(col_widths[i]) for i in range(len(headers))) + " |"
        for r in rows
    ]
    return "\n".join([header_row, sep] + data_rows)


class MarkdownReportRenderer:
    def __init__(
        self,
        data: "ProcessedData",
        result: "AnalysisResult",
        config: "Config",
        metadata: "ReportMetadata",
    ) -> None:
        self.data = data
        self.result = result
        self.config = config
        self.metadata = metadata

    def render(self, output_path: Path) -> None:
        sections: list[str] = []
        sections.append(self._cover())
        sections.append(self._executive_summary())
        if len(self.config.subscriptions) > 1:
            sections.append(self._subscription_overview())
        sections.append(self._compute())
        sections.append(self._storage())
        sections.append(self._database())
        sections.append(self._networking())
        sections.append(self._kubernetes())
        sections.append(self._middleware())
        if not self.config.options.skip_security:
            sections.append(self._security())
        if not self.config.options.skip_cost:
            sections.append(self._cost())
        sections.append(self._advisor())
        sections.append(self._recommendations())
        sections.append(self._appendix())

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(sections), encoding="utf-8")

    # ─────────────────────────────────────────────────────────────────────────
    # Sections
    # ─────────────────────────────────────────────────────────────────────────

    def _cover(self) -> str:
        m = self.metadata
        cfg = self.config
        advisor_line = f"| **Advisor** | {cfg.advisor_name} ({cfg.advisor_company}) |" if cfg.advisor_name else "| **Advisor** | — |"
        lines = [
            f"# Azure Cloud Health Report — {cfg.customer_name}",
            "",
            f"| | |",
            f"|---|---|",
            f"| **Customer** | {cfg.customer_name} |",
            f"| **Date** | {m.generated_at} |",
            advisor_line,
            f"| **Tool** | cloudeck {m.tool_version} |",
            f"| **Az CLI** | {m.az_version} |",
            f"| **Subscriptions** | {m.subscription_count} |",
        ]
        return "\n".join(lines)

    def _executive_summary(self) -> str:
        data, result = self.data, self.result
        health = result.overall_health
        total_resources = (
            len(data.vms) + len(data.disks) + len(data.storage_accounts)
            + len(data.databases) + len(data.vnets) + len(data.nsgs)
            + len(data.public_ips) + len(data.kubernetes_clusters)
            + len(data.middleware_resources)
        )
        lines = [
            _section("Executive Summary"),
            f"**Health Score: {health.score:.0f}/100 — {health.label}**  `{_health_bar(health.score)}`",
            "",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Total Resources | {total_resources} |",
            f"| 🔴 Critical findings | {health.critical_count} |",
            f"| 🟡 Warning findings | {health.warning_count} |",
            f"| 🔵 Info findings | {health.info_count} |",
            f"| Regions | {len({vm.location for vm in data.vms} | {sa.location for sa in data.storage_accounts})} |",
            f"| Resource Groups | {len({vm.resource_group for vm in data.vms} | {sa.resource_group for sa in data.storage_accounts})} |",
        ]
        return "\n".join(lines)

    def _subscription_overview(self) -> str:
        lines = [_section("Subscription Overview")]
        rows = []
        for sub in self.config.subscriptions:
            hs = self.result.health_scores.get(sub.id)
            score = f"{hs.score:.0f}/100 ({hs.label})" if hs else "—"
            critical = hs.critical_count if hs else 0
            warning = hs.warning_count if hs else 0
            rows.append([sub.name, sub.id, score, str(critical), str(warning)])
        lines.append(_table(["Subscription", "ID", "Health Score", "Critical", "Warning"], rows))
        return "\n".join(lines)

    def _compute(self) -> str:
        vms, disks = self.data.vms, self.data.disks
        findings = [f for f in self.result.findings if f.category == "compute"]
        lines = [
            _section("Compute"),
            f"- **VMs:** {len(vms)}  |  Running: {sum(1 for v in vms if v.status == 'running')}  |  Deallocated: {sum(1 for v in vms if v.status == 'deallocated')}",
            f"- **Disks:** {len(disks)}  |  Unattached: {sum(1 for d in disks if d.disk_state.lower() == 'unattached')}",
            f"- **Findings:** {len(findings)}",
        ]
        if vms:
            vm_rows = [[v.name, v.subscription_name, v.location, v.vm_size, v.status] for v in vms[:20]]
            lines.append("\n" + _table(["Name", "Subscription", "Location", "Size", "Status"], vm_rows))
            if len(vms) > 20:
                lines.append(f"\n_…and {len(vms) - 20} more VMs_")
        return "\n".join(lines)

    def _storage(self) -> str:
        accounts = self.data.storage_accounts
        findings = [f for f in self.result.findings if f.category == "storage"]
        public_count = sum(1 for a in accounts if getattr(a, "public_access_enabled", False))
        lines = [
            _section("Storage"),
            f"- **Storage Accounts:** {len(accounts)}  |  Public access: {public_count}",
            f"- **Findings:** {len(findings)}",
        ]
        if accounts:
            rows = [[a.name, a.subscription_name, a.location, getattr(a, "kind", "—"), getattr(a, "sku_name", "—")] for a in accounts[:20]]
            lines.append("\n" + _table(["Name", "Subscription", "Location", "Kind", "SKU"], rows))
            if len(accounts) > 20:
                lines.append(f"\n_…and {len(accounts) - 20} more accounts_")
        return "\n".join(lines)

    def _database(self) -> str:
        dbs = self.data.databases
        findings = [f for f in self.result.findings if f.category == "database"]
        type_counts: Counter = Counter(d.db_type for d in dbs)
        lines = [
            _section("Databases"),
            f"- **Total instances:** {len(dbs)}",
        ]
        for db_type, count in type_counts.most_common():
            lines.append(f"  - {db_type}: {count}")
        lines.append(f"- **Public endpoint enabled:** {sum(1 for d in dbs if d.public_endpoint_enabled)}")
        lines.append(f"- **No backup policy:** {sum(1 for d in dbs if not d.backup_policy_configured)}")
        lines.append(f"- **Findings:** {len(findings)}")
        if dbs:
            rows = [[d.name, d.subscription_name, d.db_type, d.version or "—", "Yes" if d.public_endpoint_enabled else "No"] for d in dbs[:20]]
            lines.append("\n" + _table(["Name", "Subscription", "Type", "Version", "Public Endpoint"], rows))
            if len(dbs) > 20:
                lines.append(f"\n_…and {len(dbs) - 20} more instances_")
        return "\n".join(lines)

    def _networking(self) -> str:
        vnets, nsgs, pips = self.data.vnets, self.data.nsgs, self.data.public_ips
        findings = [f for f in self.result.findings if f.category == "networking"]
        lines = [
            _section("Networking"),
            f"- **VNets:** {len(vnets)}  |  **NSGs:** {len(nsgs)}  |  **Public IPs:** {len(pips)}",
            f"- **Findings:** {len(findings)}",
        ]
        if pips:
            rows = [[p.name, p.subscription_name, p.location, getattr(p, "ip_address", "—"), "Yes" if getattr(p, "associated", False) else "No"] for p in pips[:20]]
            lines.append("\n" + _table(["Name", "Subscription", "Location", "IP", "Associated"], rows))
        return "\n".join(lines)

    def _kubernetes(self) -> str:
        clusters = self.data.kubernetes_clusters
        findings = [f for f in self.result.findings if f.category == "kubernetes"]
        lines = [
            _section("Kubernetes (AKS)"),
            f"- **Clusters:** {len(clusters)}",
            f"- **RBAC disabled:** {sum(1 for c in clusters if not c.rbac_enabled)}",
            f"- **No network policy:** {sum(1 for c in clusters if not c.network_policy)}",
            f"- **Public API server:** {sum(1 for c in clusters if not c.private_cluster)}",
            f"- **Findings:** {len(findings)}",
        ]
        if clusters:
            rows = [
                [c.name, c.subscription_name, c.location, c.kubernetes_version or "—",
                 str(c.node_count), "Yes" if c.rbac_enabled else "No",
                 "Private" if c.private_cluster else "Public"]
                for c in clusters
            ]
            lines.append("\n" + _table(["Name", "Subscription", "Location", "K8s Version", "Nodes", "RBAC", "API Access"], rows))
        return "\n".join(lines)

    def _middleware(self) -> str:
        resources = self.data.middleware_resources
        findings = [f for f in self.result.findings if f.category == "middleware"]
        by_type: Counter = Counter(r.resource_type for r in resources)
        lines = [
            _section("Middleware (Service Bus & Redis)"),
            f"- **Service Bus namespaces:** {by_type.get('servicebus', 0)}",
            f"- **Redis Cache instances:** {by_type.get('redis', 0)}",
            f"- **Public network access:** {sum(1 for r in resources if r.public_network_access)}",
            f"- **Weak TLS (<1.2):** {sum(1 for r in resources if r.minimum_tls_version in ('1.0', '1.1'))}",
            f"- **Findings:** {len(findings)}",
        ]
        if resources:
            rows = [
                [r.name, r.subscription_name, r.resource_type, r.sku_tier or "—",
                 "Yes" if r.public_network_access else "No",
                 r.minimum_tls_version or "—"]
                for r in resources
            ]
            lines.append("\n" + _table(["Name", "Subscription", "Type", "SKU Tier", "Public Access", "Min TLS"], rows))
        return "\n".join(lines)

    def _security(self) -> str:
        scores = self.data.secure_scores
        assessments = self.data.assessments
        alerts = self.data.alerts
        findings = [f for f in self.result.findings if f.category == "security"]
        lines = [
            _section("Security"),
            f"- **Secure Scores:** {len(scores)}",
            f"- **Unhealthy Assessments:** {len(assessments)}",
            f"- **Active Alerts:** {len(alerts)}",
            f"- **Findings:** {len(findings)}",
        ]
        if scores:
            rows = []
            for s in scores:
                score_val = getattr(s, "current_score", None)
                max_val = getattr(s, "max_score", None)
                pct = f"{score_val}/{max_val}" if score_val is not None else "—"
                rows.append([getattr(s, "subscription_name", "—"), pct])
            if rows:
                lines.append("\n" + _table(["Subscription", "Score"], rows))
        return "\n".join(lines)

    def _cost(self) -> str:
        summaries = self.data.cost_summaries
        findings = [f for f in self.result.findings if f.category == "cost"]
        lines = [
            _section("Cost"),
            f"- **Findings:** {len(findings)}",
        ]
        if summaries:
            rows = [
                [s.subscription_name,
                 f"${s.current_month_usd:,.2f}",
                 f"${s.previous_month_usd:,.2f}",
                 f"{s.mom_change_pct:+.1f}%"]
                for s in summaries if s.data_available
            ]
            if rows:
                lines.append("\n" + _table(["Subscription", "Current Month", "Previous Month", "MoM Change"], rows))
        return "\n".join(lines)

    def _advisor(self) -> str:
        recs = self.data.advisor_recs
        by_cat: Counter = Counter(getattr(r, "category", "Other") for r in recs)
        lines = [
            _section("Azure Advisor Recommendations"),
            f"- **Total recommendations:** {len(recs)}",
        ]
        for cat, count in by_cat.most_common():
            lines.append(f"  - {cat}: {count}")
        if recs:
            rows = [
                [getattr(r, "short_description", r.category)[:60],
                 r.category,
                 getattr(r, "impact", "—"),
                 getattr(r, "subscription_name", "—")]
                for r in recs[:20]
            ]
            lines.append("\n" + _table(["Recommendation", "Category", "Impact", "Subscription"], rows))
            if len(recs) > 20:
                lines.append(f"\n_…and {len(recs) - 20} more recommendations_")
        return "\n".join(lines)

    def _recommendations(self) -> str:
        findings = self.result.findings
        # Group by rule_id and take the first occurrence as representative
        seen: dict[str, "Finding"] = {}
        for f in findings:
            if f.rule_id not in seen:
                seen[f.rule_id] = f

        lines = [_section("Prioritised Recommendations")]
        for sev in ("critical", "warning", "info"):
            group = [f for f in seen.values() if f.severity == sev]
            if not group:
                continue
            lines.append(_section(f"{_SEV_BADGE[sev]} ({len(group)})", level=3))
            for f in group:
                count = sum(1 for ff in findings if ff.rule_id == f.rule_id)
                lines.append(f"**[{f.rule_id}] {f.title}** ×{count}  ")
                lines.append(f"> {f.recommendation}  ")
                lines.append(f"> Effort: {_EFFORT_BADGE.get(f.effort, f.effort)}")
                lines.append("")
        return "\n".join(lines)

    def _appendix(self) -> str:
        findings = self.result.findings
        lines = [
            _section("Appendix — All Findings"),
        ]
        if not findings:
            lines.append("_No findings._")
            return "\n".join(lines)
        rows = [
            [f.rule_id, _SEV_BADGE.get(f.severity, f.severity), f.resource_name,
             f.resource_type, f.subscription_name, f.title[:60]]
            for f in findings
        ]
        lines.append(_table(["Rule", "Severity", "Resource", "Type", "Subscription", "Title"], rows))

        # Metadata footer
        m = self.metadata
        lines += [
            "",
            "---",
            f"_Generated by cloudeck {m.tool_version} on {m.generated_at}. Az CLI {m.az_version}._",
        ]
        if self.result.collection_errors:
            lines.append("\n" + _section("Collection Errors", level=3))
            for err in self.result.collection_errors:
                lines.append(f"- **{err.worker}**: {err.detail}")
        return "\n".join(lines)
