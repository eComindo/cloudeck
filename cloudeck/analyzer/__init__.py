"""Analyzer package — orchestrates rule engine and persists results."""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

from cloudeck.analyzer.engine import analyze
from cloudeck.analyzer.models import Finding, HealthScore, compute_health_score
from cloudeck.config import Config
from cloudeck.parser import ProcessedData
from cloudeck.utils.paths import _cloudeck_dir


@dataclass
class AnalysisResult:
    findings: list[Finding]
    health_scores: dict[str, HealthScore]
    overall_health: HealthScore
    collection_errors: list[Any] = field(default_factory=list)


def analyze_all(data: ProcessedData, config: Config) -> AnalysisResult:
    """Run analysis engine and persist findings/metrics to .cloudeck/."""
    findings, health_scores = analyze(data, config)
    overall = compute_health_score(findings, subscription_id=None)

    result = AnalysisResult(
        findings=findings,
        health_scores=health_scores,
        overall_health=overall,
    )

    # Persist findings and metrics
    cloudeck = _cloudeck_dir()
    cloudeck.mkdir(parents=True, exist_ok=True)

    findings_data = [asdict(f) for f in findings]
    (cloudeck / "findings.json").write_text(
        json.dumps(findings_data, indent=2), encoding="utf-8"
    )

    metrics_data = {
        "overall": asdict(overall),
        "by_subscription": {sid: asdict(hs) for sid, hs in health_scores.items()},
    }
    (cloudeck / "metrics.json").write_text(
        json.dumps(metrics_data, indent=2), encoding="utf-8"
    )

    return result
