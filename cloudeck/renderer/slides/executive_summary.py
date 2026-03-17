"""Executive Summary slide renderer."""
from __future__ import annotations

from pptx.util import Inches, Pt

from cloudeck.analyzer import AnalysisResult
from cloudeck.parser import ProcessedData
from cloudeck.renderer.charts import add_donut_chart
from cloudeck.renderer.theme import CHART_PALETTE, CRITICAL, WARNING, PRIMARY, FONT_NAME


def render_executive_summary(slide, data: ProcessedData, result: AnalysisResult) -> None:
    """Render executive summary metrics, health score, and donut chart."""
    total_resources = (
        len(data.vms) + len(data.disks) + len(data.storage_accounts)
        + len(data.databases) + len(data.vnets) + len(data.nsgs)
        + len(data.public_ips)
    )

    health = result.overall_health
    critical = health.critical_count
    warning = health.warning_count
    info = health.info_count

    sub_count = len({f.subscription_id for f in result.findings} or
                    {s.subscription_id for s in data.secure_scores})
    region_count = len({vm.location for vm in data.vms} |
                       {sa.location for sa in data.storage_accounts})
    rg_count = len({vm.resource_group for vm in data.vms} |
                   {sa.resource_group for sa in data.storage_accounts})

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Executive Summary"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            lines = [
                f"Total Resources: {total_resources}",
                f"Regions: {region_count}",
                f"Resource Groups: {rg_count}",
                f"Subscriptions: {sub_count}",
                "",
                f"Health Score: {health.score:.0f}/100 ({health.label})",
                f"Critical: {critical}  |  Warning: {warning}  |  Info: {info}",
            ]
            tf.text = "\n".join(lines)

    # Add a donut chart for VM statuses
    from pptx.util import Inches
    categories = ["Critical", "Warning", "Info"]
    values = [float(critical or 1), float(warning or 1), float(info or 1)]
    colors = [CRITICAL, WARNING, PRIMARY]
    try:
        add_donut_chart(
            slide,
            x=Inches(6), y=Inches(1.5), cx=Inches(3), cy=Inches(3),
            categories=categories,
            values=values,
            colors=colors,
        )
    except Exception:
        pass  # Chart optional if slide layout doesn't have room
