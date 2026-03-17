"""Kubernetes (AKS) slide renderer."""
from __future__ import annotations

from collections import Counter

from pptx.util import Inches, Pt

from cloudeck.analyzer.models import Finding
from cloudeck.parser import ProcessedData
from cloudeck.renderer.charts import add_column_chart
from cloudeck.renderer.theme import FONT_NAME


def render_kubernetes(slide, data: ProcessedData, findings: list[Finding]) -> None:
    clusters = data.kubernetes_clusters
    no_rbac = sum(1 for c in clusters if not c.rbac_enabled)
    no_netpol = sum(1 for c in clusters if not c.network_policy)
    public_api = sum(1 for c in clusters if not c.private_cluster)

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Kubernetes (AKS)"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            lines = [
                f"AKS Clusters: {len(clusters)}",
                f"  RBAC disabled: {no_rbac}",
                f"  No network policy: {no_netpol}",
                f"  Public API server: {public_api}",
                "",
                f"Findings: {len(findings)} issues",
            ]
            for f in findings[:3]:
                lines.append(f"  [{f.severity.upper()}] {f.title}")
            tf.text = "\n".join(lines)

    # Column chart: node count per cluster
    if clusters:
        categories = [c.name for c in clusters]
        series = [("Node Count", [float(c.node_count) for c in clusters])]
        try:
            add_column_chart(
                slide, x=Inches(0.3), y=Inches(3.5), cx=Inches(8.5), cy=Inches(3),
                categories=categories, series_data=series,
            )
        except Exception:
            pass
