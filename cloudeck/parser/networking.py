"""Parser for networking resources (VNets, NSGs, Public IPs)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from cloudeck.utils.paths import get_processed_data_dir


@dataclass
class NsgRule:
    name: str
    direction: str
    access: str
    protocol: str
    source_address: str
    destination_port: str
    priority: int


@dataclass
class NetworkSecurityGroup:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    rules: list[NsgRule] = field(default_factory=list)


@dataclass
class VirtualNetwork:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    subnet_count: int
    has_nsg_on_all_subnets: bool


@dataclass
class PublicIpAddress:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    is_attached: bool
    tags: dict[str, str]


def parse_networking(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> tuple[list[VirtualNetwork], list[NetworkSecurityGroup], list[PublicIpAddress]]:
    vnets: list[VirtualNetwork] = []
    nsgs: list[NetworkSecurityGroup] = []
    pips: list[PublicIpAddress] = []

    for item in raw:
        rt = item.get("type", "").lower()
        sub_id = item.get("subscriptionId", "")
        sub_name = subscription_name_by_id.get(sub_id, sub_id)
        props = item.get("properties") or {}
        tags = {str(k): str(v) for k, v in (item.get("tags") or {}).items()}

        if rt == "microsoft.network/virtualnetworks":
            subnets = props.get("subnets") or []
            nsg_count = sum(
                1 for s in subnets
                if (s.get("properties") or {}).get("networkSecurityGroup")
            )
            vnets.append(VirtualNetwork(
                id=item.get("id", ""),
                name=item.get("name", ""),
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_group=item.get("resourceGroup", ""),
                location=item.get("location", ""),
                subnet_count=len(subnets),
                has_nsg_on_all_subnets=len(subnets) > 0 and nsg_count == len(subnets),
            ))

        elif rt == "microsoft.network/networksecuritygroups":
            rules_raw = props.get("securityRules") or []
            rules = [
                NsgRule(
                    name=r.get("name", ""),
                    direction=(r.get("properties") or {}).get("direction", ""),
                    access=(r.get("properties") or {}).get("access", ""),
                    protocol=(r.get("properties") or {}).get("protocol", "*"),
                    source_address=(r.get("properties") or {}).get("sourceAddressPrefix", "*"),
                    destination_port=(r.get("properties") or {}).get("destinationPortRange", "*"),
                    priority=int((r.get("properties") or {}).get("priority", 0)),
                )
                for r in rules_raw
            ]
            nsgs.append(NetworkSecurityGroup(
                id=item.get("id", ""),
                name=item.get("name", ""),
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_group=item.get("resourceGroup", ""),
                location=item.get("location", ""),
                rules=rules,
            ))

        elif rt == "microsoft.network/publicipaddresses":
            ip_config = props.get("ipConfiguration")
            pips.append(PublicIpAddress(
                id=item.get("id", ""),
                name=item.get("name", ""),
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_group=item.get("resourceGroup", ""),
                location=item.get("location", ""),
                is_attached=ip_config is not None,
                tags=tags,
            ))

    return vnets, nsgs, pips


def parse_and_save(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> tuple[list[VirtualNetwork], list[NetworkSecurityGroup], list[PublicIpAddress]]:
    vnets, nsgs, pips = parse_networking(raw, subscription_name_by_id)
    out_dir = get_processed_data_dir()
    out_dir.mkdir(parents=True, exist_ok=True)

    def _nsg_rule_dict(r: NsgRule) -> dict:
        return vars(r)

    def _nsg_dict(n: NetworkSecurityGroup) -> dict:
        d = vars(n).copy()
        d["rules"] = [_nsg_rule_dict(r) for r in n.rules]
        return d

    payload = {
        "vnets": [vars(v) for v in vnets],
        "nsgs": [_nsg_dict(n) for n in nsgs],
        "public_ips": [vars(p) for p in pips],
    }
    (out_dir / "networking.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return vnets, nsgs, pips
