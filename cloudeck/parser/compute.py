"""Parser for compute resources (VMs and disks)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cloudeck.utils.paths import get_processed_data_dir


@dataclass
class VirtualMachine:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    status: str        # "running" | "deallocated" | "stopped" | "unknown"
    vm_size: str
    os_type: str
    os_disk_type: str
    has_managed_disk: bool
    tags: dict[str, str]


@dataclass
class Disk:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    disk_state: str
    disk_size_gb: int
    sku_name: str
    tags: dict[str, str]


_POWER_STATE_MAP = {
    "powerstate/running": "running",
    "powerstate/deallocated": "deallocated",
    "powerstate/stopped": "stopped",
}


def _normalize_power_state(code: str | None) -> str:
    if not code:
        return "unknown"
    return _POWER_STATE_MAP.get(code.lower(), "unknown")


def parse_compute(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> tuple[list[VirtualMachine], list[Disk]]:
    vms: list[VirtualMachine] = []
    disks: list[Disk] = []

    for item in raw:
        resource_type = item.get("type", "").lower()
        sub_id = item.get("subscriptionId", "")
        sub_name = subscription_name_by_id.get(sub_id, sub_id)
        tags = {str(k): str(v) for k, v in (item.get("tags") or {}).items()}
        props = item.get("properties") or {}

        if resource_type == "microsoft.compute/virtualmachines":
            # Power state may come from Resource Graph extended or be absent
            power_code = (
                props.get("extended", {})
                .get("instanceView", {})
                .get("powerState", {})
                .get("code")
            )
            hw = props.get("hardwareProfile", {})
            storage = props.get("storageProfile", {})
            os_disk = storage.get("osDisk", {})
            managed = os_disk.get("managedDisk")
            os_disk_type = (managed or {}).get("storageAccountType", "Unknown") if managed else "Unmanaged"

            vms.append(VirtualMachine(
                id=item.get("id", ""),
                name=item.get("name", ""),
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_group=item.get("resourceGroup", ""),
                location=item.get("location", ""),
                status=_normalize_power_state(power_code),
                vm_size=hw.get("vmSize", "Unknown"),
                os_type=os_disk.get("osType", "Unknown"),
                os_disk_type=os_disk_type,
                has_managed_disk=managed is not None,
                tags=tags,
            ))

        elif resource_type == "microsoft.compute/disks":
            sku = props.get("sku") or item.get("sku") or {}
            disks.append(Disk(
                id=item.get("id", ""),
                name=item.get("name", ""),
                subscription_id=sub_id,
                subscription_name=sub_name,
                resource_group=item.get("resourceGroup", ""),
                location=item.get("location", ""),
                disk_state=props.get("diskState", "Unknown"),
                disk_size_gb=int(props.get("diskSizeGB", 0)),
                sku_name=sku.get("name", "Unknown"),
                tags=tags,
            ))

    return vms, disks


def parse_and_save(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> tuple[list[VirtualMachine], list[Disk]]:
    vms, disks = parse_compute(raw, subscription_name_by_id)
    out_dir = get_processed_data_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "vms": [vars(v) for v in vms],
        "disks": [vars(d) for d in disks],
    }
    (out_dir / "compute.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return vms, disks
