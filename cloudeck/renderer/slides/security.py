"""Security slide renderer."""
from __future__ import annotations

from collections import Counter

from pptx.util import Inches, Pt

from cloudeck.analyzer.models import Finding
from cloudeck.parser import ProcessedData
from cloudeck.renderer.charts import add_bar_chart
from cloudeck.renderer.theme import FONT_NAME


def render_security(slide, data: ProcessedData, findings: list[Finding]) -> None:
    scores = data.secure_scores
    assessments = data.assessments
    alerts = data.alerts

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Security"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            lines = []
            for score in scores:
                lines.append(f"{score.subscription_name}: {score.percentage:.1f}%")
            lines.append("")
            lines.append(f"Unhealthy Assessments: {len([a for a in assessments if a.status == 'Unhealthy'])}")
            lines.append(f"Active Alerts — High: {len([a for a in alerts if a.severity == 'High' and a.status == 'Active'])}")
            lines.append(f"Active Alerts — Medium: {len([a for a in alerts if a.severity == 'Medium' and a.status == 'Active'])}")

            sec_findings = [f for f in findings if f.category == "security"]
            if sec_findings:
                lines.append("")
                lines.append(f"Findings: {len(sec_findings)} issues")
            tf.text = "\n".join(lines)

    # Bar: unhealthy assessments by category
    category_counts = Counter(a.category for a in assessments if a.status == "Unhealthy")
    if category_counts:
        cats = list(category_counts.keys())
        vals = [float(category_counts[c]) for c in cats]
        try:
            add_bar_chart(
                slide, x=Inches(0.3), y=Inches(4), cx=Inches(9), cy=Inches(2.5),
                categories=cats, series_data=[("Unhealthy", vals)],
            )
        except Exception:
            pass
