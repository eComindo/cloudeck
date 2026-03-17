"""Networking slide renderer."""
from __future__ import annotations

from pptx.util import Inches, Pt

from cloudeck.analyzer.models import Finding
from cloudeck.parser import ProcessedData
from cloudeck.renderer.charts import add_column_chart
from cloudeck.renderer.theme import FONT_NAME


def render_networking(slide, data: ProcessedData, findings: list[Finding]) -> None:
    vnets = data.vnets
    nsgs = data.nsgs
    pips = data.public_ips
    orphan_pips = sum(1 for p in pips if not p.is_attached)

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Networking"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            net_findings = [f for f in findings if f.category == "networking"]
            critical_rules = [
                f for f in net_findings if f.rule_id in ("NET-001", "NET-002", "NET-003")
            ]
            lines = [
                f"Virtual Networks: {len(vnets)}",
                f"NSGs: {len(nsgs)}",
                f"Public IPs: {len(pips)}  (orphaned: {orphan_pips})",
                "",
                f"Findings: {len(net_findings)} issues",
                f"Critical NSG rules: {len(critical_rules)}",
            ]
            for f in critical_rules[:5]:
                lines.append(f"  [{f.severity.upper()}] {f.title} — {f.resource_name}")
            tf.text = "\n".join(lines)

    # Column chart: VNets/Subnets/NSGs per subscription
    subs = list(set(v.subscription_name for v in vnets) | set(n.subscription_name for n in nsgs))
    if subs:
        vnet_by_sub = {s: sum(1 for v in vnets if v.subscription_name == s) for s in subs}
        nsg_by_sub = {s: sum(1 for n in nsgs if n.subscription_name == s) for s in subs}
        series = [
            ("VNets", [float(vnet_by_sub.get(s, 0)) for s in subs]),
            ("NSGs", [float(nsg_by_sub.get(s, 0)) for s in subs]),
        ]
        try:
            add_column_chart(
                slide, x=Inches(0.3), y=Inches(4), cx=Inches(8.5), cy=Inches(2.5),
                categories=subs, series_data=series,
            )
        except Exception:
            pass
