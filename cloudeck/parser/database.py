"""Parser for database instances."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from cloudeck.utils.paths import get_processed_data_dir

_TYPE_MAP = {
    "microsoft.sql/servers/databases": "sql_database",
    "microsoft.dbforpostgresql/flexibleservers": "postgresql_flexible",
    "microsoft.dbforpostgresql/servers": "postgresql",
    "microsoft.documentdb/databaseaccounts": "cosmosdb",
    "microsoft.dbformysql/flexibleservers": "mysql_flexible",
    "microsoft.dbformysql/servers": "mysql",
}


@dataclass
class DatabaseInstance:
    id: str
    name: str
    db_type: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    version: str | None
    sku_model: str | None
    public_endpoint_enabled: bool
    backup_policy_configured: bool
    tags: dict[str, str]


def _detect_sku_model(resource_type: str, props: dict[str, Any]) -> str | None:
    """Detect DTU vs vCore model for SQL databases only."""
    if resource_type != "microsoft.sql/servers/databases":
        return None
    sku = props.get("currentSku") or {}
    name = sku.get("name", "")
    tier = sku.get("tier", "")
    # DTU tiers: Basic, Standard, Premium; vCore: GeneralPurpose, BusinessCritical, Hyperscale
    dtu_tiers = {"basic", "standard", "premium"}
    if tier.lower() in dtu_tiers or name.lower() in ("s0","s1","s2","s3","p1","p2","p4"):
        return "DTU"
    return "vCore"


def parse_database(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> list[DatabaseInstance]:
    instances: list[DatabaseInstance] = []
    for item in raw:
        rt = item.get("type", "").lower()
        db_type = _TYPE_MAP.get(rt, rt)
        sub_id = item.get("subscriptionId", "")
        props = item.get("properties") or {}
        server_props = item.get("serverProperties") or {}

        # Version
        version = (
            props.get("version")
            or server_props.get("version")
            or None
        )

        # Public endpoint
        public_ep = (
            server_props.get("publicNetworkAccess", "").lower() == "enabled"
            or (props.get("network") or {}).get("publicNetworkAccess", "").lower() == "enabled"
            or props.get("publicNetworkAccess", "").lower() == "enabled"
        )

        # Backup policy
        backup_days = (
            server_props.get("backupShortTermRetentionPolicies")
            or (props.get("backup") or {}).get("backupRetentionDays")
        )
        backup_configured = backup_days is not None and backup_days != 0

        instances.append(DatabaseInstance(
            id=item.get("id", ""),
            name=item.get("name", ""),
            db_type=db_type,
            subscription_id=sub_id,
            subscription_name=subscription_name_by_id.get(sub_id, sub_id),
            resource_group=item.get("resourceGroup", ""),
            location=item.get("location", ""),
            version=str(version) if version is not None else None,
            sku_model=_detect_sku_model(rt, props),
            public_endpoint_enabled=public_ep,
            backup_policy_configured=backup_configured,
            tags={str(k): str(v) for k, v in (item.get("tags") or {}).items()},
        ))

    return instances


def parse_and_save(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> list[DatabaseInstance]:
    instances = parse_database(raw, subscription_name_by_id)
    out_dir = get_processed_data_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "database.json").write_text(
        json.dumps([vars(i) for i in instances], indent=2), encoding="utf-8"
    )
    return instances
