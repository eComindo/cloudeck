"""Database analysis rules (DB-001 through DB-005)."""
from __future__ import annotations

from cloudeck.analyzer.models import Finding, FindingCounter
from cloudeck.parser.database import DatabaseInstance


def analyze_database(
    instances: list[DatabaseInstance],
    counter: FindingCounter,
) -> list[Finding]:
    findings: list[Finding] = []

    _OLD_VERSIONS = {
        "sql_database": {"11", "12"},
        "postgresql": {"9.5", "9.6", "10", "11"},
        "postgresql_flexible": {"11", "12"},
        "mysql": {"5.6", "5.7"},
        "mysql_flexible": {"5.7"},
    }

    for db in instances:
        # DB-001: DTU-based SQL
        if db.sku_model == "DTU":
            findings.append(Finding(
                instance_id=counter.next("DB-001"),
                rule_id="DB-001",
                severity="info",
                category="database",
                subscription_id=db.subscription_id,
                subscription_name=db.subscription_name,
                resource_id=db.id,
                resource_name=db.name,
                resource_type="SQLDatabase",
                title="DTU-based SQL database",
                message=f"Database '{db.name}' uses the legacy DTU purchasing model.",
                recommendation="Migrate to vCore model for more flexibility, reserved capacity savings, and Azure Hybrid Benefit.",
                effort="high",
            ))

        # DB-002: Old engine version
        old_vs = _OLD_VERSIONS.get(db.db_type, set())
        if db.version and db.version in old_vs:
            findings.append(Finding(
                instance_id=counter.next("DB-002"),
                rule_id="DB-002",
                severity="critical",
                category="database",
                subscription_id=db.subscription_id,
                subscription_name=db.subscription_name,
                resource_id=db.id,
                resource_name=db.name,
                resource_type="DatabaseInstance",
                title="End-of-life engine version",
                message=f"Database '{db.name}' runs version {db.version} which is outdated or approaching end-of-support.",
                recommendation="Upgrade to the latest supported version to avoid security vulnerabilities and support gaps.",
                effort="high",
            ))

        # DB-003: Public endpoint
        if db.public_endpoint_enabled:
            findings.append(Finding(
                instance_id=counter.next("DB-003"),
                rule_id="DB-003",
                severity="critical",
                category="database",
                subscription_id=db.subscription_id,
                subscription_name=db.subscription_name,
                resource_id=db.id,
                resource_name=db.name,
                resource_type="DatabaseInstance",
                title="Database public endpoint enabled",
                message=f"Database '{db.name}' is accessible over the public internet.",
                recommendation="Disable public endpoint and use Private Endpoint or VNet service endpoints.",
                effort="high",
            ))

        # DB-004: No backup policy
        if not db.backup_policy_configured:
            findings.append(Finding(
                instance_id=counter.next("DB-004"),
                rule_id="DB-004",
                severity="warning",
                category="database",
                subscription_id=db.subscription_id,
                subscription_name=db.subscription_name,
                resource_id=db.id,
                resource_name=db.name,
                resource_type="DatabaseInstance",
                title="No backup retention policy configured",
                message=f"Database '{db.name}' has no explicit backup retention policy.",
                recommendation="Configure a backup retention policy (minimum 7 days for production).",
                effort="low",
            ))

        # DB-005: Missing owner tag
        if not db.tags.get("owner"):
            findings.append(Finding(
                instance_id=counter.next("DB-005"),
                rule_id="DB-005",
                severity="info",
                category="database",
                subscription_id=db.subscription_id,
                subscription_name=db.subscription_name,
                resource_id=db.id,
                resource_name=db.name,
                resource_type="DatabaseInstance",
                title="Missing 'owner' tag on database",
                message=f"Database '{db.name}' has no 'owner' tag.",
                recommendation="Add an 'owner' tag with the responsible team or person.",
                effort="low",
            ))

    return findings
