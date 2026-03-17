"""Storage slide renderer."""
from __future__ import annotations

from collections import Counter

from pptx.util import Inches, Pt

from cloudeck.analyzer.models import Finding
from cloudeck.parser import ProcessedData
from cloudeck.renderer.charts import add_donut_chart, add_bar_chart
from cloudeck.renderer.theme import FONT_NAME, CHART_PALETTE


def render_storage(slide, data: ProcessedData, findings: list[Finding]) -> None:
    accounts = data.storage_accounts
    pub_access = sum(1 for a in accounts if a.allow_blob_public_access)

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Storage"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            st_findings = [f for f in findings if f.category == "storage"]
            lines = [
                f"Storage Accounts: {len(accounts)}",
                f"  Public blob access: {pub_access}",
                f"  HTTPS not enforced: {sum(1 for a in accounts if not a.https_only)}",
                "",
                f"Findings: {len(st_findings)} issues",
            ]
            for f in st_findings[:3]:
                lines.append(f"  [{f.severity.upper()}] {f.title}")
            tf.text = "\n".join(lines)

    sku_counts = Counter(a.sku_name.split("_")[-1] for a in accounts)
    if sku_counts:
        cats = list(sku_counts.keys())
        vals = [float(sku_counts[c]) for c in cats]
        try:
            add_donut_chart(
                slide, x=Inches(5.5), y=Inches(1.5), cx=Inches(2.5), cy=Inches(2.5),
                categories=cats, values=vals, colors=CHART_PALETTE[:len(cats)],
            )
        except Exception:
            pass

    kind_by_sub: dict[str, dict[str, int]] = {}
    for a in accounts:
        kind_by_sub.setdefault(a.subscription_name, {})
        kind_by_sub[a.subscription_name][a.kind] = kind_by_sub[a.subscription_name].get(a.kind, 0) + 1

    subs = list(kind_by_sub.keys())
    kinds = list({k for sub in kind_by_sub.values() for k in sub})
    if subs and kinds:
        series = [(k, [float(kind_by_sub.get(s, {}).get(k, 0)) for s in subs]) for k in kinds]
        try:
            add_bar_chart(
                slide, x=Inches(0.3), y=Inches(4), cx=Inches(9), cy=Inches(2.5),
                categories=subs, series_data=series,
            )
        except Exception:
            pass
