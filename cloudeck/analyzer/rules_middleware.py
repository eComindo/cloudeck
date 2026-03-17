"""Middleware analysis rules for Service Bus and Redis (MW-001 through MW-004)."""
from __future__ import annotations

from cloudeck.analyzer.models import Finding, FindingCounter
from cloudeck.parser.middleware import MiddlewareResource

# TLS versions considered weak
_WEAK_TLS = {"1.0", "1.1"}


def analyze_middleware(
    resources: list[MiddlewareResource],
    counter: FindingCounter,
) -> list[Finding]:
    findings: list[Finding] = []

    for res in resources:
        friendly_type = "Service Bus" if res.resource_type == "servicebus" else "Redis Cache"

        # MW-001: Public network access enabled
        if res.public_network_access:
            findings.append(Finding(
                instance_id=counter.next("MW-001"),
                rule_id="MW-001",
                severity="critical",
                category="middleware",
                subscription_id=res.subscription_id,
                subscription_name=res.subscription_name,
                resource_id=res.id,
                resource_name=res.name,
                resource_type=friendly_type,
                title=f"{friendly_type} public network access enabled",
                message=f"'{res.name}' allows public network access.",
                recommendation="Disable public network access and connect via Private Endpoint.",
                effort="high",
            ))

        # MW-002: Weak TLS version
        if res.minimum_tls_version and res.minimum_tls_version in _WEAK_TLS:
            findings.append(Finding(
                instance_id=counter.next("MW-002"),
                rule_id="MW-002",
                severity="critical",
                category="middleware",
                subscription_id=res.subscription_id,
                subscription_name=res.subscription_name,
                resource_id=res.id,
                resource_name=res.name,
                resource_type=friendly_type,
                title=f"{friendly_type} allows weak TLS version",
                message=f"'{res.name}' minimum TLS version is {res.minimum_tls_version}.",
                recommendation="Set minimum TLS version to 1.2 or higher.",
                effort="low",
            ))

        # MW-003: Basic / Free SKU in production context
        if res.sku_tier and res.sku_tier.lower() in {"basic", "free"}:
            findings.append(Finding(
                instance_id=counter.next("MW-003"),
                rule_id="MW-003",
                severity="warning",
                category="middleware",
                subscription_id=res.subscription_id,
                subscription_name=res.subscription_name,
                resource_id=res.id,
                resource_name=res.name,
                resource_type=friendly_type,
                title=f"{friendly_type} uses Basic/Free tier",
                message=f"'{res.name}' is on the {res.sku_tier} tier which lacks SLA and advanced features.",
                recommendation="Upgrade to Standard or Premium tier for production workloads.",
                effort="medium",
            ))

        # MW-004: Missing owner tag
        if not res.tags.get("owner"):
            findings.append(Finding(
                instance_id=counter.next("MW-004"),
                rule_id="MW-004",
                severity="info",
                category="middleware",
                subscription_id=res.subscription_id,
                subscription_name=res.subscription_name,
                resource_id=res.id,
                resource_name=res.name,
                resource_type=friendly_type,
                title=f"Missing 'owner' tag on {friendly_type}",
                message=f"'{res.name}' has no 'owner' tag.",
                recommendation="Add an 'owner' tag with the responsible team or person.",
                effort="low",
            ))

    return findings
