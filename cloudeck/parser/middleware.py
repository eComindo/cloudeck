"""Parser for middleware resources: Service Bus and Redis Cache."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from cloudeck.utils.paths import get_processed_data_dir

_TYPE_MAP = {
    "microsoft.servicebus/namespaces": "servicebus",
    "microsoft.cache/redis": "redis",
}


@dataclass
class MiddlewareResource:
    id: str
    name: str
    resource_type: str  # "servicebus" | "redis"
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    sku_name: str | None
    sku_tier: str | None
    public_network_access: bool
    minimum_tls_version: str | None
    tags: dict[str, str]


def parse_middleware(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> list[MiddlewareResource]:
    resources: list[MiddlewareResource] = []
    for item in raw:
        rt = item.get("type", "").lower()
        resource_type = _TYPE_MAP.get(rt, rt)
        sub_id = item.get("subscriptionId", "")
        props = item.get("properties") or {}
        sku = item.get("sku") or {}

        # Public network access
        public_net = props.get("publicNetworkAccess", "")
        if isinstance(public_net, str):
            public_net_enabled = public_net.lower() != "disabled"
        else:
            public_net_enabled = True  # default: assume public

        # Minimum TLS version
        tls_version = (
            props.get("minimumTlsVersion")
            or props.get("redisConfiguration", {}).get("aof-backup-enabled")  # fallback
            or None
        )
        # For Redis the field is directly minimumTlsVersion
        if resource_type == "redis":
            tls_version = props.get("minimumTlsVersion") or None

        resources.append(MiddlewareResource(
            id=item.get("id", ""),
            name=item.get("name", ""),
            resource_type=resource_type,
            subscription_id=sub_id,
            subscription_name=subscription_name_by_id.get(sub_id, sub_id),
            resource_group=item.get("resourceGroup", ""),
            location=item.get("location", ""),
            sku_name=sku.get("name") or None,
            sku_tier=sku.get("tier") or None,
            public_network_access=public_net_enabled,
            minimum_tls_version=str(tls_version) if tls_version is not None else None,
            tags={str(k): str(v) for k, v in (item.get("tags") or {}).items()},
        ))
    return resources


def parse_and_save(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> list[MiddlewareResource]:
    resources = parse_middleware(raw, subscription_name_by_id)
    out_dir = get_processed_data_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "middleware.json").write_text(
        json.dumps([vars(r) for r in resources], indent=2), encoding="utf-8"
    )
    return resources
