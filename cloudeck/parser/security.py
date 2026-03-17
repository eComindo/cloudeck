"""Parser for security data (secure scores, assessments, alerts)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from cloudeck.utils.paths import get_processed_data_dir

_CATEGORY_MAP = {
    "identityandaccess": "Identity",
    "compute": "Compute",
    "data": "Data",
    "networking": "Network",
    "network": "Network",
    "appservices": "AppServices",
}


@dataclass
class SecureScore:
    subscription_id: str
    subscription_name: str
    score: float
    max_score: float
    percentage: float


@dataclass
class SecurityAssessment:
    id: str
    subscription_id: str
    subscription_name: str
    display_name: str
    status: str
    category: str


@dataclass
class SecurityAlert:
    id: str
    subscription_id: str
    subscription_name: str
    alert_name: str
    severity: str
    status: str
    resource_id: str


def parse_security(
    raw_scores: list[dict[str, Any]],
    raw_assessments: list[dict[str, Any]],
    raw_alerts: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> tuple[list[SecureScore], list[SecurityAssessment], list[SecurityAlert]]:
    scores: list[SecureScore] = []
    assessments: list[SecurityAssessment] = []
    alerts: list[SecurityAlert] = []

    for item in raw_scores:
        sub_id = item.get("subscriptionId", "")
        props = item.get("properties") or {}
        score_data = props.get("score") or {}
        current = float(score_data.get("current", 0))
        maximum = float(score_data.get("max", 100))
        pct = (current / maximum * 100) if maximum else 0.0
        scores.append(SecureScore(
            subscription_id=sub_id,
            subscription_name=subscription_name_by_id.get(sub_id, sub_id),
            score=current,
            max_score=maximum,
            percentage=round(pct, 1),
        ))

    for item in raw_assessments:
        sub_id = item.get("subscriptionId", "")
        props = item.get("properties") or {}
        meta = props.get("metadata") or {}
        cats = meta.get("categories") or ["Other"]
        raw_cat = (cats[0] if cats else "Other").lower()
        category = _CATEGORY_MAP.get(raw_cat, "Other")
        status_obj = props.get("status") or {}
        assessments.append(SecurityAssessment(
            id=item.get("id", ""),
            subscription_id=sub_id,
            subscription_name=subscription_name_by_id.get(sub_id, sub_id),
            display_name=props.get("displayName", ""),
            status=status_obj.get("code", "Unknown"),
            category=category,
        ))

    for item in raw_alerts:
        sub_id = item.get("subscriptionId", "")
        props = item.get("properties") or {}
        alerts.append(SecurityAlert(
            id=item.get("id", ""),
            subscription_id=sub_id,
            subscription_name=subscription_name_by_id.get(sub_id, sub_id),
            alert_name=props.get("alertDisplayName", item.get("name", "")),
            severity=props.get("severity", "Informational"),
            status=props.get("status", "Active"),
            resource_id=props.get("compromisedEntity", ""),
        ))

    return scores, assessments, alerts


def parse_and_save(
    raw_scores: list[dict[str, Any]],
    raw_assessments: list[dict[str, Any]],
    raw_alerts: list[dict[str, Any]],
    subscription_name_by_id: dict[str, str],
) -> tuple[list[SecureScore], list[SecurityAssessment], list[SecurityAlert]]:
    scores, assessments, alerts = parse_security(
        raw_scores, raw_assessments, raw_alerts, subscription_name_by_id
    )
    out_dir = get_processed_data_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "scores": [vars(s) for s in scores],
        "assessments": [vars(a) for a in assessments],
        "alerts": [vars(a) for a in alerts],
    }
    (out_dir / "security.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return scores, assessments, alerts
