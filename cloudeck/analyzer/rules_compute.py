"""Compute analysis rules (VM-001 through VM-006, DISK-001)."""
from __future__ import annotations

from cloudeck.analyzer.models import Finding, FindingCounter
from cloudeck.parser.compute import VirtualMachine, Disk


def analyze_compute(
    vms: list[VirtualMachine],
    disks: list[Disk],
    advisor_right_size_ids: set[str],
    counter: FindingCounter,
) -> list[Finding]:
    findings: list[Finding] = []

    for vm in vms:
        # VM-001: Deallocated/stopped VM
        if vm.status in ("deallocated", "stopped"):
            findings.append(Finding(
                instance_id=counter.next("VM-001"),
                rule_id="VM-001",
                severity="warning",
                category="compute",
                subscription_id=vm.subscription_id,
                subscription_name=vm.subscription_name,
                resource_id=vm.id,
                resource_name=vm.name,
                resource_type="VirtualMachine",
                title="Deallocated or stopped VM",
                message=f"VM '{vm.name}' has status '{vm.status}'. If unused, consider deleting it to avoid storage costs.",
                recommendation="Review usage and delete or resize the VM if it is no longer needed.",
                effort="low",
                estimated_savings_usd=0.0,
            ))

        # VM-002: Advisor right-size candidate
        if vm.id in advisor_right_size_ids:
            findings.append(Finding(
                instance_id=counter.next("VM-002"),
                rule_id="VM-002",
                severity="warning",
                category="compute",
                subscription_id=vm.subscription_id,
                subscription_name=vm.subscription_name,
                resource_id=vm.id,
                resource_name=vm.name,
                resource_type="VirtualMachine",
                title="VM right-size candidate (Advisor)",
                message=f"Azure Advisor recommends right-sizing VM '{vm.name}'.",
                recommendation="Review Advisor recommendation and resize or schedule VM accordingly.",
                effort="medium",
                estimated_savings_usd=0.0,
            ))

        # VM-003: Missing owner tag
        if not vm.tags.get("owner"):
            findings.append(Finding(
                instance_id=counter.next("VM-003"),
                rule_id="VM-003",
                severity="info",
                category="compute",
                subscription_id=vm.subscription_id,
                subscription_name=vm.subscription_name,
                resource_id=vm.id,
                resource_name=vm.name,
                resource_type="VirtualMachine",
                title="Missing 'owner' tag",
                message=f"VM '{vm.name}' has no 'owner' tag.",
                recommendation="Add an 'owner' tag with the responsible team or person.",
                effort="low",
            ))

        # VM-004: Missing environment tag
        if not vm.tags.get("environment"):
            findings.append(Finding(
                instance_id=counter.next("VM-004"),
                rule_id="VM-004",
                severity="info",
                category="compute",
                subscription_id=vm.subscription_id,
                subscription_name=vm.subscription_name,
                resource_id=vm.id,
                resource_name=vm.name,
                resource_type="VirtualMachine",
                title="Missing 'environment' tag",
                message=f"VM '{vm.name}' has no 'environment' tag.",
                recommendation="Add an 'environment' tag (e.g., production, dev, staging).",
                effort="low",
            ))

        # VM-005: Unmanaged disk
        if not vm.has_managed_disk:
            findings.append(Finding(
                instance_id=counter.next("VM-005"),
                rule_id="VM-005",
                severity="warning",
                category="compute",
                subscription_id=vm.subscription_id,
                subscription_name=vm.subscription_name,
                resource_id=vm.id,
                resource_name=vm.name,
                resource_type="VirtualMachine",
                title="VM uses unmanaged disk",
                message=f"VM '{vm.name}' uses an unmanaged OS disk.",
                recommendation="Migrate to managed disks for improved reliability and easier management.",
                effort="medium",
            ))

        # VM-006: Basic/A-series SKU
        if vm.vm_size.startswith("Basic_") or vm.vm_size.startswith("Standard_A"):
            findings.append(Finding(
                instance_id=counter.next("VM-006"),
                rule_id="VM-006",
                severity="info",
                category="compute",
                subscription_id=vm.subscription_id,
                subscription_name=vm.subscription_name,
                resource_id=vm.id,
                resource_name=vm.name,
                resource_type="VirtualMachine",
                title="Legacy VM SKU (Basic/A-series)",
                message=f"VM '{vm.name}' uses SKU '{vm.vm_size}', which is a legacy series.",
                recommendation="Upgrade to a modern VM series (D/E/F-series) for better price-performance.",
                effort="medium",
            ))

    for disk in disks:
        # DISK-001: Unattached disk
        if disk.disk_state == "Unattached":
            findings.append(Finding(
                instance_id=counter.next("DISK-001"),
                rule_id="DISK-001",
                severity="warning",
                category="compute",
                subscription_id=disk.subscription_id,
                subscription_name=disk.subscription_name,
                resource_id=disk.id,
                resource_name=disk.name,
                resource_type="Disk",
                title="Unattached managed disk",
                message=f"Disk '{disk.name}' ({disk.disk_size_gb} GB, {disk.sku_name}) is not attached to any VM.",
                recommendation="Delete the disk if it is no longer needed, or snapshot it and delete.",
                effort="low",
                estimated_savings_usd=0.0,
            ))

    return findings
