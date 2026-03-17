"""Parser for Azure Kubernetes Service (AKS) clusters."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from cloudeck.utils.paths import get_processed_data_dir


@dataclass
class KubernetesCluster:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    kubernetes_version: str | None
    node_count: int
    rbac_enabled: bool
    network_policy: str | None
    private_cluster: bool
    tags: dict[str, str]


def parse_kubernetes(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> list[KubernetesCluster]:
    clusters: list[KubernetesCluster] = []
    for item in raw:
        sub_id = item.get("subscriptionId", "")
        props = item.get("properties") or {}

        # Node count: sum across all agent pool profiles
        agent_pools = props.get("agentPoolProfiles") or []
        node_count = sum(int(p.get("count", 0)) for p in agent_pools)

        # Network policy
        net_profile = props.get("networkProfile") or {}
        network_policy = net_profile.get("networkPolicy")

        # Private cluster
        api_server = props.get("apiServerAccessProfile") or {}
        private_cluster = bool(api_server.get("enablePrivateCluster", False))

        clusters.append(KubernetesCluster(
            id=item.get("id", ""),
            name=item.get("name", ""),
            subscription_id=sub_id,
            subscription_name=subscription_name_by_id.get(sub_id, sub_id),
            resource_group=item.get("resourceGroup", ""),
            location=item.get("location", ""),
            kubernetes_version=props.get("kubernetesVersion") or None,
            node_count=node_count,
            rbac_enabled=bool(props.get("enableRBAC", True)),
            network_policy=network_policy,
            private_cluster=private_cluster,
            tags={str(k): str(v) for k, v in (item.get("tags") or {}).items()},
        ))
    return clusters


def parse_and_save(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> list[KubernetesCluster]:
    clusters = parse_kubernetes(raw, subscription_name_by_id)
    out_dir = get_processed_data_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "kubernetes.json").write_text(
        json.dumps([vars(c) for c in clusters], indent=2), encoding="utf-8"
    )
    return clusters
