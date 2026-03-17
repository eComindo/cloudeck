"""Parser for cost/consumption data."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from cloudeck.utils.paths import get_processed_data_dir


@dataclass
class CostEntry:
    subscription_id: str
    subscription_name: str
    resource_id: str
    resource_name: str
    service_name: str
    cost_usd: float
    period: str  # "current" | "previous"


@dataclass
class CostSummary:
    subscription_id: str
    subscription_name: str
    current_month_usd: float
    previous_month_usd: float
    mom_change_pct: float
    has_budget_alert: bool
    data_available: bool


def parse_cost(
    raw_current: list[dict[str, Any]] | None,
    raw_previous: list[dict[str, Any]] | None,
    subscription_name_by_id: dict[str, str],
) -> tuple[list[CostEntry], list[CostSummary]]:
    entries: list[CostEntry] = []
    summaries: list[CostSummary] = []

    data_available = bool(raw_current) or bool(raw_previous)

    if not data_available:
        for sub_id, sub_name in subscription_name_by_id.items():
            summaries.append(CostSummary(
                subscription_id=sub_id,
                subscription_name=sub_name,
                current_month_usd=0.0,
                previous_month_usd=0.0,
                mom_change_pct=0.0,
                has_budget_alert=False,
                data_available=False,
            ))
        return entries, summaries

    def _parse_period(raw: list[dict[str, Any]], period: str) -> dict[str, float]:
        totals: dict[str, float] = {}
        for item in raw or []:
            sub_id = item.get("subscriptionId", "")
            cost = float(item.get("pretaxCost", 0) or 0)
            totals[sub_id] = totals.get(sub_id, 0.0) + cost
            entries.append(CostEntry(
                subscription_id=sub_id,
                subscription_name=item.get("subscriptionName") or subscription_name_by_id.get(sub_id, sub_id),
                resource_id=item.get("instanceId", ""),
                resource_name=item.get("instanceName", ""),
                service_name=item.get("meterCategory", ""),
                cost_usd=cost,
                period=period,
            ))
        return totals

    current_totals = _parse_period(raw_current or [], "current")
    previous_totals = _parse_period(raw_previous or [], "previous")

    all_subs = set(current_totals) | set(previous_totals) | set(subscription_name_by_id)
    for sub_id in all_subs:
        current = current_totals.get(sub_id, 0.0)
        previous = previous_totals.get(sub_id, 0.0)
        if previous > 0:
            mom = (current - previous) / previous * 100
        else:
            mom = 0.0
        summaries.append(CostSummary(
            subscription_id=sub_id,
            subscription_name=subscription_name_by_id.get(sub_id, sub_id),
            current_month_usd=round(current, 2),
            previous_month_usd=round(previous, 2),
            mom_change_pct=round(mom, 1),
            has_budget_alert=False,  # Budget alerts not collected in MVP
            data_available=True,
        ))

    return entries, summaries


def parse_and_save(
    raw_current: list[dict[str, Any]] | None,
    raw_previous: list[dict[str, Any]] | None,
    subscription_name_by_id: dict[str, str],
) -> tuple[list[CostEntry], list[CostSummary]]:
    entries, summaries = parse_cost(raw_current, raw_previous, subscription_name_by_id)
    out_dir = get_processed_data_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "entries": [vars(e) for e in entries],
        "summaries": [vars(s) for s in summaries],
    }
    (out_dir / "cost.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return entries, summaries
