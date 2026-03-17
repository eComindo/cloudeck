"""Networking analysis rules (NET-001 through NET-006)."""
from __future__ import annotations

from cloudeck.analyzer.models import Finding, FindingCounter
from cloudeck.parser.networking import VirtualNetwork, NetworkSecurityGroup, NsgRule, PublicIpAddress

_INTERNET_SOURCES = {"*", "0.0.0.0/0", "internet", "any"}
_SSH_RDP_PORTS = {"22", "3389", "*"}
_DB_PORTS = {"1433", "3306", "5432", "1521", "27017", "*"}


def _is_internet_source(src: str) -> bool:
    return src.lower() in _INTERNET_SOURCES


def _rule_opens_internet(rule: NsgRule) -> bool:
    return (
        rule.direction == "Inbound"
        and rule.access == "Allow"
        and _is_internet_source(rule.source_address)
    )


def analyze_networking(
    vnets: list[VirtualNetwork],
    nsgs: list[NetworkSecurityGroup],
    pips: list[PublicIpAddress],
    counter: FindingCounter,
) -> list[Finding]:
    findings: list[Finding] = []

    for nsg in nsgs:
        for rule in nsg.rules:
            if not _rule_opens_internet(rule):
                continue

            port = rule.destination_port
            # NET-001: Open SSH/RDP to internet
            if port in _SSH_RDP_PORTS and port != "*":
                findings.append(Finding(
                    instance_id=counter.next("NET-001"),
                    rule_id="NET-001",
                    severity="critical",
                    category="networking",
                    subscription_id=nsg.subscription_id,
                    subscription_name=nsg.subscription_name,
                    resource_id=nsg.id,
                    resource_name=nsg.name,
                    resource_type="NetworkSecurityGroup",
                    title=f"SSH/RDP open to internet (port {port})",
                    message=f"NSG '{nsg.name}' rule '{rule.name}' allows inbound port {port} from the internet.",
                    recommendation="Restrict SSH/RDP access to specific IP ranges or use Azure Bastion.",
                    effort="low",
                ))

            # NET-002: Open DB ports to internet
            elif port in _DB_PORTS and port not in _SSH_RDP_PORTS:
                findings.append(Finding(
                    instance_id=counter.next("NET-002"),
                    rule_id="NET-002",
                    severity="critical",
                    category="networking",
                    subscription_id=nsg.subscription_id,
                    subscription_name=nsg.subscription_name,
                    resource_id=nsg.id,
                    resource_name=nsg.name,
                    resource_type="NetworkSecurityGroup",
                    title=f"Database port {port} open to internet",
                    message=f"NSG '{nsg.name}' rule '{rule.name}' exposes database port {port} to the internet.",
                    recommendation="Restrict database port access to private networks only.",
                    effort="low",
                ))

            # NET-003: Any port open to internet
            elif port == "*":
                findings.append(Finding(
                    instance_id=counter.next("NET-003"),
                    rule_id="NET-003",
                    severity="critical",
                    category="networking",
                    subscription_id=nsg.subscription_id,
                    subscription_name=nsg.subscription_name,
                    resource_id=nsg.id,
                    resource_name=nsg.name,
                    resource_type="NetworkSecurityGroup",
                    title="All ports open to internet",
                    message=f"NSG '{nsg.name}' rule '{rule.name}' allows all inbound ports from the internet.",
                    recommendation="Replace the catch-all rule with specific port allowances per required service.",
                    effort="medium",
                ))

    for vnet in vnets:
        # NET-004: Subnet without NSG
        if not vnet.has_nsg_on_all_subnets and vnet.subnet_count > 0:
            findings.append(Finding(
                instance_id=counter.next("NET-004"),
                rule_id="NET-004",
                severity="warning",
                category="networking",
                subscription_id=vnet.subscription_id,
                subscription_name=vnet.subscription_name,
                resource_id=vnet.id,
                resource_name=vnet.name,
                resource_type="VirtualNetwork",
                title="Subnet(s) without NSG",
                message=f"VNet '{vnet.name}' has subnets without a Network Security Group.",
                recommendation="Attach an NSG to every subnet to enforce network traffic controls.",
                effort="medium",
            ))

        # NET-006: VNet with single subnet
        if vnet.subnet_count <= 1:
            findings.append(Finding(
                instance_id=counter.next("NET-006"),
                rule_id="NET-006",
                severity="info",
                category="networking",
                subscription_id=vnet.subscription_id,
                subscription_name=vnet.subscription_name,
                resource_id=vnet.id,
                resource_name=vnet.name,
                resource_type="VirtualNetwork",
                title="VNet with a single subnet",
                message=f"VNet '{vnet.name}' has only {vnet.subnet_count} subnet(s). Consider segmenting tiers.",
                recommendation="Separate application, data, and management tiers into distinct subnets.",
                effort="high",
            ))

    for pip in pips:
        # NET-005: Orphaned public IP
        if not pip.is_attached:
            findings.append(Finding(
                instance_id=counter.next("NET-005"),
                rule_id="NET-005",
                severity="warning",
                category="networking",
                subscription_id=pip.subscription_id,
                subscription_name=pip.subscription_name,
                resource_id=pip.id,
                resource_name=pip.name,
                resource_type="PublicIPAddress",
                title="Orphaned public IP address",
                message=f"Public IP '{pip.name}' is not attached to any resource.",
                recommendation="Delete the IP address if no longer needed to eliminate idle charges.",
                effort="low",
                estimated_savings_usd=87.6,  # ~$0.004/hr * 8760 hrs
            ))

    return findings
