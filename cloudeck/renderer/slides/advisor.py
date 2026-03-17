"""Advisor slide renderer."""
from __future__ import annotations

from collections import Counter

from pptx.util import Inches, Pt

from cloudeck.analyzer.models import Finding
from cloudeck.parser import ProcessedData
from cloudeck.renderer.charts import add_pie_chart, add_column_chart
from cloudeck.renderer.theme import FONT_NAME, CHART_PALETTE


def render_advisor(slide, data: ProcessedData, findings: list[Finding]) -> None:
    recs = data.advisor_recs
    total_savings = sum(r.estimated_annual_savings_usd for r in recs)

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Azure Advisor Recommendations"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            lines = [
                f"Total Recommendations: {len(recs)}",
                f"  High Impact: {sum(1 for r in recs if r.impact == 'High')}",
                f"  Medium Impact: {sum(1 for r in recs if r.impact == 'Medium')}",
                f"  Low Impact: {sum(1 for r in recs if r.impact == 'Low')}",
                "",
                f"Estimated Annual Savings: ${total_savings:,.2f}",
                "",
                "Top High-Impact:",
            ]
            high_recs = [r for r in recs if r.impact == "High"][:5]
            for r in high_recs:
                lines.append(f"  [{r.category}] {r.short_description[:60]}")
            tf.text = "\n".join(lines)

    # Pie: recommendations by category
    cat_counts = Counter(r.category for r in recs)
    if cat_counts:
        cats = list(cat_counts.keys())
        vals = [float(cat_counts[c]) for c in cats]
        try:
            add_pie_chart(
                slide, x=Inches(5), y=Inches(1.5), cx=Inches(2.5), cy=Inches(2.5),
                categories=cats, values=vals, colors=CHART_PALETTE[:len(cats)],
            )
        except Exception:
            pass

    # Bar: count by impact per category
    impact_levels = ["High", "Medium", "Low"]
    cats_list = list(cat_counts.keys())
    if cats_list:
        series = [
            (impact, [float(sum(1 for r in recs if r.category == c and r.impact == impact)) for c in cats_list])
            for impact in impact_levels
        ]
        try:
            add_column_chart(
                slide, x=Inches(0.3), y=Inches(4), cx=Inches(9), cy=Inches(2.5),
                categories=cats_list, series_data=series,
            )
        except Exception:
            pass
