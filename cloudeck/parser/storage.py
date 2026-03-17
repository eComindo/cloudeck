"""Parser for storage accounts."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from cloudeck.utils.paths import get_processed_data_dir


@dataclass
class StorageAccount:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    kind: str
    sku_name: str
    sku_tier: str
    allow_blob_public_access: bool
    https_only: bool
    encryption_enabled: bool
    has_lifecycle_policy: bool
    public_network_access: str
    tags: dict[str, str]


def parse_storage(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> list[StorageAccount]:
    accounts: list[StorageAccount] = []
    for item in raw:
        if item.get("type", "").lower() != "microsoft.storage/storageaccounts":
            continue
        sub_id = item.get("subscriptionId", "")
        props = item.get("properties") or {}
        sku = item.get("sku") or {}
        encryption = props.get("encryption") or {}
        services = encryption.get("services") or {}
        blob_enc = services.get("blob") or {}
        lifecycle = item.get("lifecyclePolicy")

        accounts.append(StorageAccount(
            id=item.get("id", ""),
            name=item.get("name", ""),
            subscription_id=sub_id,
            subscription_name=subscription_name_by_id.get(sub_id, sub_id),
            resource_group=item.get("resourceGroup", ""),
            location=item.get("location", ""),
            kind=item.get("kind", "Unknown"),
            sku_name=sku.get("name", "Unknown"),
            sku_tier=sku.get("tier", "Unknown"),
            allow_blob_public_access=bool(props.get("allowBlobPublicAccess", False)),
            https_only=bool(props.get("supportsHttpsTrafficOnly", True)),
            encryption_enabled=bool(blob_enc.get("enabled", True)),
            has_lifecycle_policy=lifecycle is not None and bool(lifecycle.get("rules")),
            public_network_access=props.get("publicNetworkAccess", "Enabled"),
            tags={str(k): str(v) for k, v in (item.get("tags") or {}).items()},
        ))

    return accounts


def parse_and_save(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> list[StorageAccount]:
    accounts = parse_storage(raw, subscription_name_by_id)
    out_dir = get_processed_data_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "storage.json").write_text(
        json.dumps([vars(a) for a in accounts], indent=2), encoding="utf-8"
    )
    return accounts
