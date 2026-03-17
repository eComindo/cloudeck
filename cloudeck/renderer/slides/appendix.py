"""Appendix slides renderer (A1: full findings, A2: resource counts, A3: metadata)."""
from __future__ import annotations

from datetime import datetime

from pptx.util import Pt
import pptx

from cloudeck.analyzer import AnalysisResult
from cloudeck.parser import ProcessedData
from cloudeck.renderer.theme import FONT_NAME


def _add_hidden_slide(prs, layout_idx: int = 0):
    """Add a slide and mark it hidden."""
    try:
        layout = prs.slide_layouts[layout_idx]
    except IndexError:
        layout = prs.slide_layouts[0]
    slide = prs.slides.add_slide(layout)
    # Mark as hidden via XML
    from pptx.oxml.ns import qn
    sp_tree = slide.shapes._spTree
    sp_pr = slide.element.find(qn("p:cSld")).find(qn("p:bg"))
    slide_elem = slide.element
    # Set show attribute to 0 to hide
    try:
        slide_elem.set("show", "0")
    except Exception:
        pass
    return slide


def render_appendix(prs, data: ProcessedData, result: AnalysisResult, metadata: dict) -> None:
    """Render three hidden appendix slides."""
    # A1: Full findings table
    slide_a1 = _add_hidden_slide(prs)
    _render_a1(slide_a1, result)

    # A2: Resource count per type per subscription
    slide_a2 = _add_hidden_slide(prs)
    _render_a2(slide_a2, data)

    # A3: Generation metadata
    slide_a3 = _add_hidden_slide(prs)
    _render_a3(slide_a3, metadata, result)


def _set_placeholder_text(slide, idx: int, text: str) -> None:
    for ph in slide.placeholders:
        if ph.placeholder_format.idx == idx:
            tf = ph.text_frame
            tf.clear()
            p = tf.paragraphs[0]
            run = p.add_run()
            run.text = text
            run.font.name = FONT_NAME
            run.font.size = Pt(9)
            return
    # Fallback: add a textbox
    from pptx.util import Inches
    txBox = slide.shapes.add_textbox(Inches(0.3), Inches(0.5), Inches(9), Inches(6))
    tf = txBox.text_frame
    tf.word_wrap = True
    tf.text = text


def _render_a1(slide, result: AnalysisResult) -> None:
    lines = ["APPENDIX A1 — Full Findings\n"]
    for f in result.findings:
        lines.append(
            f"[{f.rule_id}] [{f.severity.upper()}] {f.title}\n"
            f"  Resource: {f.resource_name} ({f.resource_type})\n"
            f"  Subscription: {f.subscription_name}\n"
            f"  {f.message}\n"
        )
    _set_placeholder_text(slide, 0, "Appendix A1 — Full Findings")
    _set_placeholder_text(slide, 1, "\n".join(lines[:200]))


def _render_a2(slide, data: ProcessedData) -> None:
    counts: dict[str, int] = {
        "Virtual Machines": len(data.vms),
        "Disks": len(data.disks),
        "Storage Accounts": len(data.storage_accounts),
        "Databases": len(data.databases),
        "Virtual Networks": len(data.vnets),
        "NSGs": len(data.nsgs),
        "Public IPs": len(data.public_ips),
        "Advisor Recommendations": len(data.advisor_recs),
    }
    lines = ["APPENDIX A2 — Resource Count by Type\n"]
    for resource_type, count in counts.items():
        lines.append(f"  {resource_type}: {count}")
    _set_placeholder_text(slide, 0, "Appendix A2 — Resource Count")
    _set_placeholder_text(slide, 1, "\n".join(lines))


def _render_a3(slide, metadata: dict, result: AnalysisResult) -> None:
    lines = [
        "APPENDIX A3 — Generation Metadata\n",
        f"Generated: {metadata.get('generated_at', datetime.utcnow().isoformat())}",
        f"Tool Version: {metadata.get('tool_version', 'unknown')}",
        f"Az CLI Version: {metadata.get('az_version', 'unknown')}",
        f"Subscriptions Processed: {metadata.get('subscription_count', '?')}",
        "",
        "Collection Duration:",
    ]
    for domain, duration in metadata.get("collection_durations", {}).items():
        lines.append(f"  {domain}: {duration}")

    if result.collection_errors:
        lines.append("\nCollection Errors:")
        for err in result.collection_errors:
            lines.append(f"  [{err.worker}] {err.detail}")

    _set_placeholder_text(slide, 0, "Appendix A3 — Metadata")
    _set_placeholder_text(slide, 1, "\n".join(lines))
