"""Cost slide renderer."""
from __future__ import annotations

from pptx.util import Inches, Pt

from cloudeck.analyzer.models import Finding
from cloudeck.parser import ProcessedData
from cloudeck.renderer.charts import add_bar_chart
from cloudeck.renderer.theme import FONT_NAME


def render_cost(slide, data: ProcessedData, findings: list[Finding]) -> None:
    summaries = data.cost_summaries
    entries = data.cost_entries

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Cost & Spend"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            if not summaries or not any(s.data_available for s in summaries):
                run.text = "Cost data not available for this subscription type."
                continue
            lines = []
            total_current = sum(s.current_month_usd for s in summaries if s.data_available)
            total_prev = sum(s.previous_month_usd for s in summaries if s.data_available)
            if total_prev > 0:
                mom = (total_current - total_prev) / total_prev * 100
            else:
                mom = 0.0
            lines.append(f"Current Month: ${total_current:,.2f}")
            lines.append(f"Previous Month: ${total_prev:,.2f}")
            lines.append(f"MoM Change: {mom:+.1f}%")
            lines.append("")
            cost_findings = [f for f in findings if f.category == "cost"]
            lines.append(f"Cost Findings: {len(cost_findings)}")
            tf.text = "\n".join(lines)

    # Bar: top 10 resources by cost (current period)
    current_entries = [e for e in entries if e.period == "current"]
    sorted_entries = sorted(current_entries, key=lambda e: e.cost_usd, reverse=True)[:10]
    if sorted_entries:
        names = [e.resource_name or e.service_name or "Unknown" for e in sorted_entries]
        costs = [e.cost_usd for e in sorted_entries]
        try:
            add_bar_chart(
                slide, x=Inches(0.3), y=Inches(4), cx=Inches(9), cy=Inches(2.5),
                categories=names, series_data=[("Cost (USD)", costs)],
            )
        except Exception:
            pass
