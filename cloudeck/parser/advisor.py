"""Parser for Azure Advisor recommendations."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from cloudeck.utils.paths import get_processed_data_dir

_CATEGORY_ALIASES = {
    "cost": "Cost",
    "security": "Security",
    "reliability": "Reliability",
    "highavailability": "Reliability",
    "performance": "Performance",
    "operationalexcellence": "OperationalExcellence",
}

_IMPACT_ALIASES = {
    "high": "High",
    "medium": "Medium",
    "low": "Low",
}


@dataclass
class AdvisorRecommendation:
    id: str
    subscription_id: str
    subscription_name: str
    category: str
    impact: str
    short_description: str
    resource_id: str
    estimated_annual_savings_usd: float


def parse_advisor(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> list[AdvisorRecommendation]:
    recs: list[AdvisorRecommendation] = []
    for item in raw:
        sub_id = item.get("subscriptionId", "")
        props = item.get("properties") or {}
        category_raw = props.get("category", "").lower()
        impact_raw = props.get("impact", "").lower()
        desc = props.get("shortDescription") or {}
        resource_meta = props.get("resourceMetadata") or {}
        ext = props.get("extendedProperties") or {}

        savings_str = ext.get("annualSavingsAmount", "0") or "0"
        try:
            savings = float(savings_str)
        except (ValueError, TypeError):
            savings = 0.0

        recs.append(AdvisorRecommendation(
            id=item.get("id", ""),
            subscription_id=sub_id,
            subscription_name=subscription_name_by_id.get(sub_id, sub_id),
            category=_CATEGORY_ALIASES.get(category_raw, "OperationalExcellence"),
            impact=_IMPACT_ALIASES.get(impact_raw, "Low"),
            short_description=desc.get("problem") or desc.get("solution") or "",
            resource_id=resource_meta.get("resourceId", ""),
            estimated_annual_savings_usd=savings,
        ))

    return recs


def parse_and_save(
    raw: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> list[AdvisorRecommendation]:
    recs = parse_advisor(raw, subscription_name_by_id)
    out_dir = get_processed_data_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "advisor.json").write_text(
        json.dumps([vars(r) for r in recs], indent=2), encoding="utf-8"
    )
    return recs
