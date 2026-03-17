"""Database slide renderer."""
from __future__ import annotations

from collections import Counter

from pptx.util import Inches, Pt

from cloudeck.analyzer.models import Finding
from cloudeck.parser import ProcessedData
from cloudeck.renderer.charts import add_column_chart
from cloudeck.renderer.theme import FONT_NAME


def render_database(slide, data: ProcessedData, findings: list[Finding]) -> None:
    dbs = data.databases
    public_ep = sum(1 for d in dbs if d.public_endpoint_enabled)

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Database"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            db_findings = [f for f in findings if f.category == "database"]
            lines = [
                f"Database Instances: {len(dbs)}",
                f"  Public endpoint: {public_ep}",
                f"  No backup policy: {sum(1 for d in dbs if not d.backup_policy_configured)}",
                "",
                f"Findings: {len(db_findings)} issues",
            ]
            for f in db_findings[:3]:
                lines.append(f"  [{f.severity.upper()}] {f.title}")
            tf.text = "\n".join(lines)

    # Clustered column: DB count by type per subscription
    types = list(set(d.db_type for d in dbs))
    subs = list(set(d.subscription_name for d in dbs))
    if types and subs:
        type_by_sub: dict[str, Counter] = {}
        for d in dbs:
            type_by_sub.setdefault(d.subscription_name, Counter())
            type_by_sub[d.subscription_name][d.db_type] += 1
        series = [(t, [float(type_by_sub.get(s, Counter()).get(t, 0)) for s in subs]) for t in types]
        try:
            add_column_chart(
                slide, x=Inches(0.3), y=Inches(3.5), cx=Inches(8.5), cy=Inches(3),
                categories=subs, series_data=series,
            )
        except Exception:
            pass
