"""Subscription Overview slide renderer (shown only when >1 subscription)."""
from __future__ import annotations

from pptx.util import Inches, Pt

from cloudeck.analyzer import AnalysisResult
from cloudeck.parser import ProcessedData
from cloudeck.renderer.charts import add_stacked_column_chart
from cloudeck.renderer.theme import FONT_NAME


def render_subscription_overview(slide, data: ProcessedData, result: AnalysisResult) -> None:
    """Render stacked column chart of resource count per subscription by type."""
    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Subscription Overview"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            # Build summary text
            sub_counts: dict[str, dict[str, int]] = {}
            for vm in data.vms:
                sub_counts.setdefault(vm.subscription_name, {"VMs": 0, "Disks": 0, "Storage": 0, "DBs": 0})
                sub_counts[vm.subscription_name]["VMs"] += 1
            for disk in data.disks:
                sub_counts.setdefault(disk.subscription_name, {"VMs": 0, "Disks": 0, "Storage": 0, "DBs": 0})
                sub_counts[disk.subscription_name]["Disks"] += 1
            for sa in data.storage_accounts:
                sub_counts.setdefault(sa.subscription_name, {"VMs": 0, "Disks": 0, "Storage": 0, "DBs": 0})
                sub_counts[sa.subscription_name]["Storage"] += 1
            for db in data.databases:
                sub_counts.setdefault(db.subscription_name, {"VMs": 0, "Disks": 0, "Storage": 0, "DBs": 0})
                sub_counts[db.subscription_name]["DBs"] += 1

            lines = ["Resource Summary by Subscription", ""]
            for sub_name, counts in sub_counts.items():
                total = sum(counts.values())
                lines.append(f"{sub_name}: {total} resources")
            tf.text = "\n".join(lines)

    # Add stacked column chart
    categories = list({vm.subscription_name for vm in data.vms} |
                      {sa.subscription_name for sa in data.storage_accounts})
    if not categories:
        return

    sub_counts_chart: dict[str, dict[str, int]] = {c: {"VMs": 0, "Storage": 0, "DBs": 0} for c in categories}
    for vm in data.vms:
        if vm.subscription_name in sub_counts_chart:
            sub_counts_chart[vm.subscription_name]["VMs"] += 1
    for sa in data.storage_accounts:
        if sa.subscription_name in sub_counts_chart:
            sub_counts_chart[sa.subscription_name]["Storage"] += 1
    for db in data.databases:
        if db.subscription_name in sub_counts_chart:
            sub_counts_chart[db.subscription_name]["DBs"] += 1

    series_data = [
        ("VMs", [float(sub_counts_chart[c]["VMs"]) for c in categories]),
        ("Storage", [float(sub_counts_chart[c]["Storage"]) for c in categories]),
        ("DBs", [float(sub_counts_chart[c]["DBs"]) for c in categories]),
    ]
    try:
        add_stacked_column_chart(
            slide, x=Inches(0.5), y=Inches(2), cx=Inches(8), cy=Inches(4),
            categories=categories, series_data=series_data,
        )
    except Exception:
        pass
