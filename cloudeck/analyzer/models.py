"""Analysis domain models: Finding, HealthScore, FindingCounter."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Finding:
    instance_id: str
    rule_id: str
    severity: str          # "critical" | "warning" | "info"
    category: str          # "compute" | "storage" | "database" | "networking" | "security" | "cost"
    subscription_id: str
    subscription_name: str
    resource_id: str
    resource_name: str
    resource_type: str
    title: str
    message: str
    recommendation: str
    effort: str            # "low" | "medium" | "high"
    estimated_savings_usd: float = 0.0


@dataclass
class HealthScore:
    score: float
    label: str             # "Good" | "Fair" | "At Risk"
    critical_count: int
    warning_count: int
    info_count: int
    subscription_id: str | None = None   # None = overall environment score


class FindingCounter:
    """Global monotonic sequence generator for Finding instance IDs."""

    def __init__(self) -> None:
        self._seq = 0

    def next(self, rule_id: str) -> str:
        """Return next instance_id in the form '{rule_id}-{seq:04d}'."""
        self._seq += 1
        return f"{rule_id}-{self._seq:04d}"


def compute_health_score(
    findings: list[Finding],
    subscription_id: str | None = None,
) -> HealthScore:
    """Compute a HealthScore from a list of findings.

    Score = 100 - (critical×10) - (warning×3) - (info×0.5), clamped to [0, 100].
    """
    scoped = (
        [f for f in findings if f.subscription_id == subscription_id]
        if subscription_id is not None
        else findings
    )
    critical = sum(1 for f in scoped if f.severity == "critical")
    warning = sum(1 for f in scoped if f.severity == "warning")
    info = sum(1 for f in scoped if f.severity == "info")

    raw = 100.0 - (critical * 10) - (warning * 3) - (info * 0.5)
    score = max(0.0, min(100.0, raw))

    if score >= 80:
        label = "Good"
    elif score >= 60:
        label = "Fair"
    else:
        label = "At Risk"

    return HealthScore(
        score=round(score, 1),
        label=label,
        critical_count=critical,
        warning_count=warning,
        info_count=info,
        subscription_id=subscription_id,
    )
