"""Recommendations slide renderer."""
from __future__ import annotations

from collections import Counter

from pptx.util import Inches, Pt

from cloudeck.analyzer.models import Finding
from cloudeck.renderer.charts import add_column_chart
from cloudeck.renderer.theme import FONT_NAME, CRITICAL, WARNING, PRIMARY


def render_recommendations(slide, findings: list[Finding]) -> None:
    """Render prioritized findings table and category bar chart."""
    # Sort: critical → warning → info
    severity_order = {"critical": 0, "warning": 1, "info": 2}
    sorted_findings = sorted(findings, key=lambda f: severity_order.get(f.severity, 3))

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Recommendations"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            lines = [
                f"Total Findings: {len(findings)}",
                f"  Critical: {sum(1 for f in findings if f.severity == 'critical')}",
                f"  Warning: {sum(1 for f in findings if f.severity == 'warning')}",
                f"  Info: {sum(1 for f in findings if f.severity == 'info')}",
                "",
                "Immediate Actions:",
            ]
            for f in sorted_findings[:6]:
                savings = f" (${f.estimated_savings_usd:,.0f}/yr)" if f.estimated_savings_usd else ""
                lines.append(
                    f"  [{f.rule_id}] {f.title} — {f.resource_name} "
                    f"[{f.effort} effort]{savings}"
                )
            tf.text = "\n".join(lines)

    # Bar: findings by category and severity
    categories = list(set(f.category for f in findings))
    severities = ["critical", "warning", "info"]
    if categories:
        series = [
            (sev.capitalize(), [float(sum(1 for f in findings if f.category == c and f.severity == sev)) for c in categories])
            for sev in severities
        ]
        try:
            add_column_chart(
                slide, x=Inches(0.3), y=Inches(4), cx=Inches(8.5), cy=Inches(2.5),
                categories=categories, series_data=series,
            )
        except Exception:
            pass
