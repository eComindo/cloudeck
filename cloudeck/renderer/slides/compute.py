"""Compute slide renderer."""
from __future__ import annotations

from collections import Counter

from pptx.util import Inches, Pt

from cloudeck.analyzer.models import Finding
from cloudeck.parser import ProcessedData
from cloudeck.renderer.charts import add_donut_chart, add_bar_chart
from cloudeck.renderer.theme import FONT_NAME, GOOD, WARNING, NEUTRAL, CRITICAL


def render_compute(slide, data: ProcessedData, findings: list[Finding]) -> None:
    """Render compute slide: callouts, donut, bar, findings."""
    vms = data.vms
    running = sum(1 for v in vms if v.status == "running")
    deallocated = sum(1 for v in vms if v.status == "deallocated")
    total_vcpus = 0  # Not available from Resource Graph without per-VM API call

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Compute"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            compute_findings = [f for f in findings if f.category == "compute"]
            lines = [
                f"Virtual Machines: {len(vms)}",
                f"  Running: {running}",
                f"  Deallocated: {deallocated}",
                f"Unattached Disks: {len([d for d in data.disks if d.disk_state == 'Unattached'])}",
                "",
                f"Findings: {len(compute_findings)} issues",
            ]
            for f in compute_findings[:3]:
                lines.append(f"  [{f.severity.upper()}] {f.title}")
            tf.text = "\n".join(lines)

    # Donut: VM status distribution
    status_counts = Counter(v.status for v in vms)
    cats = list(status_counts.keys())
    vals = [float(status_counts[c]) for c in cats]
    colors = [GOOD if c == "running" else WARNING if c == "deallocated" else NEUTRAL for c in cats]
    if cats:
        try:
            add_donut_chart(
                slide, x=Inches(5), y=Inches(1.5), cx=Inches(2.5), cy=Inches(2.5),
                categories=cats, values=vals, colors=colors,
            )
        except Exception:
            pass

    # Bar: VMs per region
    region_counts = Counter(v.location for v in vms)
    top_regions = region_counts.most_common(8)
    if top_regions:
        r_cats = [r for r, _ in top_regions]
        r_vals = [float(n) for _, n in top_regions]
        try:
            add_bar_chart(
                slide, x=Inches(0.3), y=Inches(4), cx=Inches(9), cy=Inches(2.5),
                categories=r_cats, series_data=[("VMs", r_vals)],
            )
        except Exception:
            pass
