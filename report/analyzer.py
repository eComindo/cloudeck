"""Rule-based analyzer that produces findings.json from processed data."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

from rich.console import Console

from report.utils.logger import get_logger

logger = get_logger(__name__)

Severity = Literal["critical", "warning", "info"]


@dataclass
class Finding:
    id: str
    severity: Severity
    subscription_id: str
    subscription_name: str
    resource_id: str
    resource_name: str
    resource_type: str
    title: str
    message: str
    recommendation: str
    category: str


def _load(processed_dir: Path, domain: str) -> list[dict]:
    p = processed_dir / f"{domain}.json"
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Compute rules
# ---------------------------------------------------------------------------

def _analyze_compute(records: list[dict]) -> list[Finding]:
    findings: list[Finding] = []
    for r in records:
        sub_id = str(r.get("subscription_id", ""))
        sub_name = str(r.get("subscription_name", ""))
        resource_id = str(r.get("id", r.get("ResourceID", "")))
        resource_name = str(r.get("name", r.get("VMName", resource_id)))

        # VM-001: Deallocated VM
        if str(r.get("PowerState", r.get("Status", ""))).lower() in ("deallocated", "stopped (deallocated)"):
            findings.append(Finding(
                id="VM-001",
                severity="warning",
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_id=resource_id,
                resource_name=resource_name,
                resource_type="VirtualMachine",
                title="Idle VM Detected",
                message=f"VM '{resource_name}' is currently deallocated.",
                recommendation="Review if this VM is still needed. If not, delete to avoid disk costs.",
                category="compute",
            ))

        # VM-003: Missing tags
        tags = r.get("Tags", r.get("Tag", {})) or {}
        if isinstance(tags, str):
            try:
                tags = json.loads(tags)
            except Exception:
                tags = {}
        missing_tags = [t for t in ("owner", "environment") if t not in (str(k).lower() for k in tags)]
        if missing_tags:
            findings.append(Finding(
                id="VM-003",
                severity="info",
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_id=resource_id,
                resource_name=resource_name,
                resource_type="VirtualMachine",
                title="Missing Required Tags",
                message=f"VM '{resource_name}' is missing tags: {', '.join(missing_tags)}.",
                recommendation="Add a tagging policy to enforce 'owner' and 'environment' tags.",
                category="compute",
            ))

        # VM-004: Unmanaged disk
        if str(r.get("OSDiskType", r.get("OsDiskType", ""))).lower() == "unmanaged":
            findings.append(Finding(
                id="VM-004",
                severity="warning",
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_id=resource_id,
                resource_name=resource_name,
                resource_type="VirtualMachine",
                title="Unmanaged Disk Detected",
                message=f"VM '{resource_name}' uses an unmanaged OS disk.",
                recommendation="Migrate to Managed Disks for improved reliability and snapshot support.",
                category="compute",
            ))

    return findings


# ---------------------------------------------------------------------------
# Storage rules
# ---------------------------------------------------------------------------

def _analyze_storage(records: list[dict]) -> list[Finding]:
    findings: list[Finding] = []
    for r in records:
        sub_id = str(r.get("subscription_id", ""))
        sub_name = str(r.get("subscription_name", ""))
        resource_id = str(r.get("id", r.get("ResourceID", "")))
        resource_name = str(r.get("name", r.get("StorageAccountName", resource_id)))

        # ST-001: Public blob access
        if str(r.get("AllowBlobPublicAccess", r.get("PublicAccess", "false"))).lower() in ("true", "yes", "1", "enabled"):
            findings.append(Finding(
                id="ST-001",
                severity="critical",
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_id=resource_id,
                resource_name=resource_name,
                resource_type="StorageAccount",
                title="Public Blob Access Enabled",
                message=f"Storage account '{resource_name}' allows public blob access.",
                recommendation="Disable public blob access unless explicitly required.",
                category="storage",
            ))

        # ST-004: LRS in production
        redundancy = str(r.get("Replication", r.get("SkuName", ""))).upper()
        if redundancy == "LRS" and "prod" in sub_name.lower():
            findings.append(Finding(
                id="ST-004",
                severity="warning",
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_id=resource_id,
                resource_name=resource_name,
                resource_type="StorageAccount",
                title="LRS Redundancy in Production",
                message=f"Storage account '{resource_name}' uses LRS in a production subscription.",
                recommendation="Consider ZRS or GRS for higher resiliency in production environments.",
                category="storage",
            ))

    return findings


# ---------------------------------------------------------------------------
# Networking rules
# ---------------------------------------------------------------------------

def _analyze_networking(records: list[dict]) -> list[Finding]:
    findings: list[Finding] = []
    sensitive_ports = {"22", "3389", "1433"}

    for r in records:
        sub_id = str(r.get("subscription_id", ""))
        sub_name = str(r.get("subscription_name", ""))
        resource_id = str(r.get("id", r.get("ResourceID", "")))
        resource_name = str(r.get("name", r.get("NSGName", resource_id)))
        resource_type = str(r.get("Type", r.get("ResourceType", ""))).lower()

        # NET-001: Open NSG inbound rules on sensitive ports
        if "networksecurity" in resource_type or "nsg" in resource_type or str(r.get("SourcePortRange", "")) or str(r.get("DestinationPortRange", "")):
            src = str(r.get("SourceAddressPrefix", r.get("Source", ""))).strip()
            dest_port = str(r.get("DestinationPortRange", r.get("DestPort", ""))).strip()
            direction = str(r.get("Direction", "")).lower()
            access = str(r.get("Access", r.get("Action", ""))).lower()

            if (
                direction == "inbound"
                and access == "allow"
                and src in ("*", "0.0.0.0/0", "internet", "any")
                and dest_port in sensitive_ports
            ):
                findings.append(Finding(
                    id="NET-001",
                    severity="critical",
                    subscription_id=sub_id,
                    subscription_name=sub_name,
                    resource_id=resource_id,
                    resource_name=resource_name,
                    resource_type="NetworkSecurityGroup",
                    title="Open Inbound Rule on Sensitive Port",
                    message=f"NSG '{resource_name}' allows inbound traffic from any IP on port {dest_port}.",
                    recommendation="Restrict source IP or use Azure Bastion / Just-in-Time access.",
                    category="networking",
                ))

        # NET-003: Subnet without NSG
        if "subnet" in resource_type:
            nsg = r.get("NSG", r.get("NetworkSecurityGroup", r.get("NSGName", "")))
            if not nsg:
                findings.append(Finding(
                    id="NET-003",
                    severity="warning",
                    subscription_id=sub_id,
                    subscription_name=sub_name,
                    resource_id=resource_id,
                    resource_name=resource_name,
                    resource_type="Subnet",
                    title="Subnet Without NSG",
                    message=f"Subnet '{resource_name}' has no NSG attached.",
                    recommendation="Attach an NSG to all subnets to enforce network segmentation.",
                    category="networking",
                ))

    return findings


# ---------------------------------------------------------------------------
# Advisor rules
# ---------------------------------------------------------------------------

def _analyze_advisor(records: list[dict]) -> list[Finding]:
    findings: list[Finding] = []
    for r in records:
        sub_id = str(r.get("subscription_id", ""))
        sub_name = str(r.get("subscription_name", ""))
        resource_id = str(r.get("ResourceID", r.get("id", "")))
        resource_name = str(r.get("ResourceName", r.get("name", resource_id)))
        category_raw = str(r.get("Category", "")).lower()
        impact = str(r.get("Impact", r.get("Severity", "Medium"))).lower()

        severity: Severity = "info"
        if impact in ("high", "critical"):
            severity = "warning"

        # VM-002: Right-size recommendation from Advisor
        if "right" in str(r.get("ShortDescription", r.get("Description", ""))).lower() or "underutilize" in str(r.get("ShortDescription", "")).lower():
            findings.append(Finding(
                id="VM-002",
                severity=severity,
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_id=resource_id,
                resource_name=resource_name,
                resource_type="VirtualMachine",
                title="Right-Size Candidate (Advisor)",
                message=str(r.get("ShortDescription", r.get("Description", "Underutilized VM detected by Azure Advisor."))),
                recommendation="Consider right-sizing to a smaller SKU to reduce costs.",
                category="compute",
            ))

    return findings


# ---------------------------------------------------------------------------
# Security rules
# ---------------------------------------------------------------------------

def _analyze_security(records: list[dict]) -> list[Finding]:
    findings: list[Finding] = []
    for r in records:
        sub_id = str(r.get("subscription_id", ""))
        sub_name = str(r.get("subscription_name", ""))
        resource_id = str(r.get("ResourceID", r.get("id", "")))
        resource_name = str(r.get("ResourceName", r.get("name", resource_id)))
        severity_raw = str(r.get("Severity", r.get("Impact", ""))).lower()

        if severity_raw in ("high", "critical"):
            findings.append(Finding(
                id="SEC-002",
                severity="critical",
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_id=resource_id,
                resource_name=resource_name,
                resource_type="SecurityCenter",
                title="High-Severity Security Finding",
                message=str(r.get("Description", r.get("Recommendation", "High severity finding in Security Center."))),
                recommendation="Resolve this finding immediately via Azure Security Center.",
                category="security",
            ))

    return findings


# ---------------------------------------------------------------------------
# Severity sort order
# ---------------------------------------------------------------------------

_SEVERITY_ORDER = {"critical": 0, "warning": 1, "info": 2}


def analyze(
    processed_dir: Path,
    findings_path: Path,
    options: dict,
    console: Console,
) -> None:
    """Run all applicable rules and write findings.json."""
    all_findings: list[Finding] = []

    compute_records = _load(processed_dir, "compute")
    all_findings.extend(_analyze_compute(compute_records))

    storage_records = _load(processed_dir, "storage")
    all_findings.extend(_analyze_storage(storage_records))

    networking_records = _load(processed_dir, "networking")
    all_findings.extend(_analyze_networking(networking_records))

    advisor_records = _load(processed_dir, "advisor")
    all_findings.extend(_analyze_advisor(advisor_records))

    if options.get("include_security"):
        security_records = _load(processed_dir, "security")
        all_findings.extend(_analyze_security(security_records))

    # Sort: critical → warning → info
    all_findings.sort(key=lambda f: _SEVERITY_ORDER.get(f.severity, 99))

    findings_path.parent.mkdir(parents=True, exist_ok=True)
    findings_path.write_text(
        json.dumps([asdict(f) for f in all_findings], indent=2),
        encoding="utf-8",
    )

    counts = {"critical": 0, "warning": 0, "info": 0}
    for f in all_findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1

    console.print(
        f"  [red]Critical: {counts['critical']}[/red]  "
        f"[yellow]Warning: {counts['warning']}[/yellow]  "
        f"[dim]Info: {counts['info']}[/dim]"
    )
    console.print(f"  [green]✓[/green] findings.json ({len(all_findings)} findings)")
