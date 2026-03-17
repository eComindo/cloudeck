"""Storage analysis rules (ST-001 through ST-006)."""
from __future__ import annotations

from cloudeck.analyzer.models import Finding, FindingCounter
from cloudeck.parser.storage import StorageAccount


def analyze_storage(
    accounts: list[StorageAccount],
    counter: FindingCounter,
) -> list[Finding]:
    findings: list[Finding] = []

    for sa in accounts:
        env = sa.tags.get("environment", "").lower()
        is_dev = env in ("dev", "development", "test", "staging")

        # ST-001: Public blob access
        if sa.allow_blob_public_access:
            findings.append(Finding(
                instance_id=counter.next("ST-001"),
                rule_id="ST-001",
                severity="critical",
                category="storage",
                subscription_id=sa.subscription_id,
                subscription_name=sa.subscription_name,
                resource_id=sa.id,
                resource_name=sa.name,
                resource_type="StorageAccount",
                title="Public blob access enabled",
                message=f"Storage account '{sa.name}' allows public blob access.",
                recommendation="Disable 'Allow Blob Public Access' unless required by a specific public-facing service.",
                effort="low",
            ))

        # ST-002: HTTPS not enforced
        if not sa.https_only:
            findings.append(Finding(
                instance_id=counter.next("ST-002"),
                rule_id="ST-002",
                severity="critical",
                category="storage",
                subscription_id=sa.subscription_id,
                subscription_name=sa.subscription_name,
                resource_id=sa.id,
                resource_name=sa.name,
                resource_type="StorageAccount",
                title="HTTPS traffic not enforced",
                message=f"Storage account '{sa.name}' allows HTTP (unencrypted) traffic.",
                recommendation="Enable 'Secure transfer required' to enforce HTTPS-only traffic.",
                effort="low",
            ))

        # ST-003: Encryption disabled
        if not sa.encryption_enabled:
            findings.append(Finding(
                instance_id=counter.next("ST-003"),
                rule_id="ST-003",
                severity="critical",
                category="storage",
                subscription_id=sa.subscription_id,
                subscription_name=sa.subscription_name,
                resource_id=sa.id,
                resource_name=sa.name,
                resource_type="StorageAccount",
                title="Blob encryption disabled",
                message=f"Storage account '{sa.name}' has blob service encryption disabled.",
                recommendation="Enable blob encryption — this is now a default and should always be on.",
                effort="low",
            ))

        # ST-004: No lifecycle policy
        if not sa.has_lifecycle_policy:
            findings.append(Finding(
                instance_id=counter.next("ST-004"),
                rule_id="ST-004",
                severity="info",
                category="storage",
                subscription_id=sa.subscription_id,
                subscription_name=sa.subscription_name,
                resource_id=sa.id,
                resource_name=sa.name,
                resource_type="StorageAccount",
                title="No lifecycle management policy",
                message=f"Storage account '{sa.name}' has no lifecycle management policy configured.",
                recommendation="Configure a lifecycle policy to tier or delete old blobs and reduce costs.",
                effort="low",
            ))

        # ST-005: LRS in non-dev
        if not is_dev and "LRS" in sa.sku_name:
            findings.append(Finding(
                instance_id=counter.next("ST-005"),
                rule_id="ST-005",
                severity="warning",
                category="storage",
                subscription_id=sa.subscription_id,
                subscription_name=sa.subscription_name,
                resource_id=sa.id,
                resource_name=sa.name,
                resource_type="StorageAccount",
                title="LRS redundancy in non-dev environment",
                message=f"Storage account '{sa.name}' uses LRS replication in a non-dev environment.",
                recommendation="Consider GRS or ZRS for production workloads requiring higher durability.",
                effort="medium",
            ))

        # ST-006: Public network access enabled
        if sa.public_network_access == "Enabled":
            findings.append(Finding(
                instance_id=counter.next("ST-006"),
                rule_id="ST-006",
                severity="warning",
                category="storage",
                subscription_id=sa.subscription_id,
                subscription_name=sa.subscription_name,
                resource_id=sa.id,
                resource_name=sa.name,
                resource_type="StorageAccount",
                title="Public network access enabled",
                message=f"Storage account '{sa.name}' is accessible over the public internet.",
                recommendation="Restrict access via Private Endpoint or selected virtual networks.",
                effort="high",
            ))

    return findings
