"""Middleware slide renderer (Service Bus + Redis)."""
from __future__ import annotations

from collections import Counter

from pptx.util import Inches, Pt

from cloudeck.analyzer.models import Finding
from cloudeck.parser import ProcessedData
from cloudeck.renderer.charts import add_column_chart
from cloudeck.renderer.theme import FONT_NAME


def render_middleware(slide, data: ProcessedData, findings: list[Finding]) -> None:
    resources = data.middleware_resources
    public_count = sum(1 for r in resources if r.public_network_access)
    weak_tls = sum(1 for r in resources if r.minimum_tls_version in ("1.0", "1.1"))
    by_type: Counter = Counter(r.resource_type for r in resources)

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Middleware (Service Bus & Redis)"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            lines = [
                f"Service Bus namespaces: {by_type.get('servicebus', 0)}",
                f"Redis Cache instances:  {by_type.get('redis', 0)}",
                f"  Public network access: {public_count}",
                f"  Weak TLS (<1.2):       {weak_tls}",
                "",
                f"Findings: {len(findings)} issues",
            ]
            for f in findings[:3]:
                lines.append(f"  [{f.severity.upper()}] {f.title}")
            tf.text = "\n".join(lines)

    # Column chart: count by type per subscription
    types = list(set(r.resource_type for r in resources))
    subs = list(set(r.subscription_name for r in resources))
    if types and subs:
        type_by_sub: dict[str, Counter] = {}
        for r in resources:
            type_by_sub.setdefault(r.subscription_name, Counter())
            type_by_sub[r.subscription_name][r.resource_type] += 1
        series = [
            (t, [float(type_by_sub.get(s, Counter()).get(t, 0)) for s in subs])
            for t in types
        ]
        try:
            add_column_chart(
                slide, x=Inches(0.3), y=Inches(3.5), cx=Inches(8.5), cy=Inches(3),
                categories=subs, series_data=series,
            )
        except Exception:
            pass
