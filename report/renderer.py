"""PowerPoint report renderer using python-pptx."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from rich.console import Console

from report.utils.logger import get_logger

logger = get_logger(__name__)

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.chart.data import ChartData
    from pptx.dml.color import RGBColor
    from pptx.util import Emu
    PPTX_AVAILABLE = True
except ImportError:
    PPTX_AVAILABLE = False


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_json(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _get_layout(prs: Any, name: str) -> Any:
    """Return a slide layout by name, falling back to index 0."""
    for layout in prs.slide_layouts:
        if layout.name == name:
            return layout
    return prs.slide_layouts[0]


def _add_text_placeholder(slide: Any, idx: int, text: str) -> None:
    try:
        slide.placeholders[idx].text = text
    except (KeyError, IndexError):
        logger.debug("Placeholder %d not found on slide", idx)


def _add_donut_chart(slide: Any, categories: list[str], values: list[float], left: float, top: float, width: float, height: float) -> None:
    chart_data = ChartData()
    chart_data.categories = categories
    chart_data.add_series("Value", values)
    slide.shapes.add_chart(
        XL_CHART_TYPE.DOUGHNUT,
        Inches(left), Inches(top), Inches(width), Inches(height),
        chart_data,
    )


def _add_bar_chart(slide: Any, categories: list[str], series: dict[str, list[float]], left: float, top: float, width: float, height: float) -> None:
    chart_data = ChartData()
    chart_data.categories = categories
    for name, vals in series.items():
        chart_data.add_series(name, vals)
    slide.shapes.add_chart(
        XL_CHART_TYPE.BAR_CLUSTERED,
        Inches(left), Inches(top), Inches(width), Inches(height),
        chart_data,
    )


def _add_column_chart(slide: Any, categories: list[str], series: dict[str, list[float]], left: float, top: float, width: float, height: float) -> None:
    chart_data = ChartData()
    chart_data.categories = categories
    for name, vals in series.items():
        chart_data.add_series(name, vals)
    slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED,
        Inches(left), Inches(top), Inches(width), Inches(height),
        chart_data,
    )


# ---------------------------------------------------------------------------
# Slide builders
# ---------------------------------------------------------------------------

def _slide_cover(prs: Any, config: dict) -> None:
    layout = _get_layout(prs, "Cover")
    slide = prs.slides.add_slide(layout)
    _add_text_placeholder(slide, 0, "Azure Cloud Usage Report")
    _add_text_placeholder(slide, 1, config.get("customer_name", ""))
    _add_text_placeholder(slide, 2, date.today().strftime("%B %d, %Y"))


def _slide_executive_summary(prs: Any, compute: list[dict], storage: list[dict], networking: list[dict], findings: list[dict]) -> None:
    layout = _get_layout(prs, "Content Two Column")
    slide = prs.slides.add_slide(layout)
    _add_text_placeholder(slide, 0, "Executive Summary")

    # Donut: resource distribution by type
    compute_count = len([r for r in compute if str(r.get("subscription_id", "")).strip()])
    storage_count = len(storage)
    net_count = len(networking)
    other = max(0, 1)  # fallback to avoid empty chart

    categories = ["VM & Compute", "Storage", "Networking", "Other"]
    values = [compute_count or 1, storage_count or 1, net_count or 1, other]

    _add_donut_chart(slide, categories, values, left=5.5, top=1.5, width=4.0, height=3.5)

    counts = {"critical": 0, "warning": 0, "info": 0}
    for f in findings:
        counts[f.get("severity", "info")] = counts.get(f.get("severity", "info"), 0) + 1

    summary_text = (
        f"Critical: {counts['critical']}  |  Warning: {counts['warning']}  |  Info: {counts['info']}"
    )
    try:
        tf = slide.placeholders[1].text_frame
        tf.text = summary_text
    except (KeyError, IndexError):
        pass


def _slide_subscription_overview(prs: Any, compute: list[dict], subscriptions: list[dict]) -> None:
    layout = _get_layout(prs, "Content with Chart")
    slide = prs.slides.add_slide(layout)
    _add_text_placeholder(slide, 0, "Subscription Overview")

    sub_names = [s.get("name", s["id"]) for s in subscriptions]
    counts = []
    for s in subscriptions:
        sid = s["id"]
        count = len([r for r in compute if str(r.get("subscription_id", "")) == sid])
        counts.append(count)

    _add_column_chart(
        slide,
        categories=sub_names,
        series={"Resources": counts},
        left=0.5, top=1.5, width=9.0, height=4.0,
    )


def _slide_compute(prs: Any, compute: list[dict], findings: list[dict]) -> None:
    layout = _get_layout(prs, "Content Two Column")
    slide = prs.slides.add_slide(layout)
    _add_text_placeholder(slide, 0, "Compute Overview")

    # Donut: VM status
    status_counts: dict[str, int] = {}
    for r in compute:
        status = str(r.get("PowerState", r.get("Status", "Unknown"))).strip() or "Unknown"
        status_counts[status] = status_counts.get(status, 0) + 1

    if status_counts:
        _add_donut_chart(
            slide,
            categories=list(status_counts.keys()),
            values=[float(v) for v in status_counts.values()],
            left=0.5, top=1.5, width=4.0, height=3.5,
        )

    # Bar: VM count per region
    region_counts: dict[str, int] = {}
    for r in compute:
        region = str(r.get("Location", r.get("Region", "Unknown"))).strip() or "Unknown"
        region_counts[region] = region_counts.get(region, 0) + 1

    top_regions = sorted(region_counts.items(), key=lambda x: x[1], reverse=True)[:10]
    if top_regions:
        _add_bar_chart(
            slide,
            categories=[k for k, _ in top_regions],
            series={"VMs": [float(v) for _, v in top_regions]},
            left=5.0, top=1.5, width=4.5, height=3.5,
        )


def _slide_storage_database(prs: Any, storage: list[dict], database: list[dict]) -> None:
    layout = _get_layout(prs, "Content Two Column")
    slide = prs.slides.add_slide(layout)
    _add_text_placeholder(slide, 0, "Storage & Database")

    # Donut: storage by redundancy
    redundancy_counts: dict[str, int] = {}
    for r in storage:
        sku = str(r.get("Replication", r.get("SkuName", "Unknown"))).strip() or "Unknown"
        redundancy_counts[sku] = redundancy_counts.get(sku, 0) + 1

    if redundancy_counts:
        _add_donut_chart(
            slide,
            categories=list(redundancy_counts.keys()),
            values=[float(v) for v in redundancy_counts.values()],
            left=0.5, top=1.5, width=4.0, height=3.5,
        )

    # Bar: database instances by type
    db_types: dict[str, int] = {}
    for r in database:
        rt = str(r.get("Type", r.get("ResourceType", "Database"))).strip() or "Database"
        label = rt.split("/")[-1] if "/" in rt else rt
        db_types[label] = db_types.get(label, 0) + 1

    if db_types:
        _add_bar_chart(
            slide,
            categories=list(db_types.keys()),
            series={"Instances": [float(v) for v in db_types.values()]},
            left=5.0, top=1.5, width=4.5, height=3.5,
        )


def _slide_networking(prs: Any, networking: list[dict], subscriptions: list[dict]) -> None:
    layout = _get_layout(prs, "Content with Chart")
    slide = prs.slides.add_slide(layout)
    _add_text_placeholder(slide, 0, "Networking")

    sub_names = [s.get("name", s["id"]) for s in subscriptions]
    vnet_counts = []
    subnet_counts = []

    for s in subscriptions:
        sid = s["id"]
        sub_nets = [r for r in networking if str(r.get("subscription_id", "")) == sid]
        vnets = len([r for r in sub_nets if "virtualnetwork" in str(r.get("Type", r.get("ResourceType", ""))).lower() or "vnet" in str(r.get("Type", r.get("ResourceType", ""))).lower()])
        subnets = len([r for r in sub_nets if "subnet" in str(r.get("Type", r.get("ResourceType", ""))).lower()])
        vnet_counts.append(float(vnets))
        subnet_counts.append(float(subnets))

    _add_column_chart(
        slide,
        categories=sub_names,
        series={"VNets": vnet_counts, "Subnets": subnet_counts},
        left=0.5, top=1.5, width=9.0, height=4.0,
    )


def _slide_security(prs: Any, security: list[dict], findings: list[dict]) -> None:
    layout = _get_layout(prs, "Content Two Column")
    slide = prs.slides.add_slide(layout)
    _add_text_placeholder(slide, 0, "Security & Compliance")

    # Horizontal bar as Secure Score proxy
    secure_score = float(next(
        (r.get("SecureScore", r.get("Score", 0)) for r in security if r.get("SecureScore") or r.get("Score")),
        0,
    ))
    _add_bar_chart(
        slide,
        categories=["Secure Score"],
        series={"Score": [secure_score]},
        left=0.5, top=1.5, width=4.0, height=2.0,
    )

    sec_findings = [f for f in findings if f.get("category") == "security"][:5]
    findings_text = "\n".join(
        f"[{f['severity'].upper()}] {f['title']} — {f['resource_name']}"
        for f in sec_findings
    )
    try:
        slide.placeholders[1].text = findings_text or "No security findings."
    except (KeyError, IndexError):
        pass


def _slide_costs(prs: Any, costs: list[dict]) -> None:
    layout = _get_layout(prs, "Content Two Column")
    slide = prs.slides.add_slide(layout)
    _add_text_placeholder(slide, 0, "Cost Analysis")

    # Bar: top 10 resources by cost
    cost_records = sorted(costs, key=lambda r: float(r.get("Cost", r.get("PreTaxCost", 0)) or 0), reverse=True)[:10]
    if cost_records:
        _add_bar_chart(
            slide,
            categories=[str(r.get("ResourceName", r.get("name", "Unknown"))) for r in cost_records],
            series={"Cost (USD)": [float(r.get("Cost", r.get("PreTaxCost", 0)) or 0) for r in cost_records]},
            left=0.5, top=1.5, width=4.5, height=4.0,
        )


def _slide_recommendations(prs: Any, findings: list[dict]) -> None:
    layout = _get_layout(prs, "Content with Chart")
    slide = prs.slides.add_slide(layout)
    _add_text_placeholder(slide, 0, "Recommendations")

    # Column chart: findings by category and severity
    categories_set: list[str] = []
    for f in findings:
        cat = f.get("category", "other")
        if cat not in categories_set:
            categories_set.append(cat)

    series: dict[str, list[float]] = {"Critical": [], "Warning": [], "Info": []}
    for cat in categories_set:
        cat_findings = [f for f in findings if f.get("category") == cat]
        series["Critical"].append(float(sum(1 for f in cat_findings if f.get("severity") == "critical")))
        series["Warning"].append(float(sum(1 for f in cat_findings if f.get("severity") == "warning")))
        series["Info"].append(float(sum(1 for f in cat_findings if f.get("severity") == "info")))

    if categories_set:
        _add_column_chart(
            slide,
            categories=categories_set,
            series=series,
            left=0.5, top=1.0, width=9.0, height=3.0,
        )

    # Text box with top 8 findings
    top_findings = findings[:8]
    SEVERITY_ICON = {"critical": "🔴", "warning": "🟡", "info": "⚪"}
    lines = []
    for f in top_findings:
        icon = SEVERITY_ICON.get(f.get("severity", "info"), "⚪")
        lines.append(f"{icon} [{f['id']}] {f['title']} — {f['resource_name']} ({f['subscription_name']})")
        lines.append(f"   → {f['recommendation']}")

    try:
        slide.placeholders[1].text = "\n".join(lines)
    except (KeyError, IndexError):
        pass


def _slide_closing(prs: Any, config: dict) -> None:
    layout = _get_layout(prs, "Closing")
    slide = prs.slides.add_slide(layout)
    _add_text_placeholder(slide, 0, "Next Steps & Closing")
    _add_text_placeholder(slide, 1, f"Report prepared for: {config.get('customer_name', '')}")


# ---------------------------------------------------------------------------
# Main render entry point
# ---------------------------------------------------------------------------

def render(
    processed_dir: Path,
    findings_path: Path,
    template_path: Path,
    output_path: Path,
    config: dict,
    options: dict,
    console: Console,
) -> None:
    if not PPTX_AVAILABLE:
        console.print("[bold red]python-pptx is not installed. Run: pip install python-pptx[/bold red]")
        import sys
        sys.exit(1)

    # Load data
    compute = _load_json(processed_dir / "compute.json")
    storage = _load_json(processed_dir / "storage.json")
    database = _load_json(processed_dir / "database.json")
    networking = _load_json(processed_dir / "networking.json")
    findings = _load_json(findings_path)
    costs = _load_json(processed_dir / "costs.json") if options.get("include_costs") else []
    security = _load_json(processed_dir / "security.json") if options.get("include_security") else []

    subscriptions = config.get("subscriptions", [])

    # Load or create presentation
    if template_path.exists():
        prs = Presentation(str(template_path))
        # Remove all existing slides from template to start fresh
        xml_slides = prs.slides._sldIdLst
        for slide in list(prs.slides):
            rId = prs.slides._sldIdLst[0].get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            prs.part.drop_rel(rId)
            del prs.slides._sldIdLst[0]
    else:
        console.print(f"  [yellow]Template not found at {template_path}. Creating blank presentation.[/yellow]")
        prs = Presentation()

    # Build slides
    console.print("  Building slides…")

    _slide_cover(prs, config)
    console.print("  [green]✓[/green] Slide 1: Cover")

    _slide_executive_summary(prs, compute, storage, networking, findings)
    console.print("  [green]✓[/green] Slide 2: Executive Summary")

    if len(subscriptions) > 1:
        _slide_subscription_overview(prs, compute, subscriptions)
        console.print("  [green]✓[/green] Slide 3: Subscription Overview")

    _slide_compute(prs, compute, findings)
    console.print("  [green]✓[/green] Slide 4: Compute Overview")

    _slide_storage_database(prs, storage, database)
    console.print("  [green]✓[/green] Slide 5: Storage & Database")

    _slide_networking(prs, networking, subscriptions)
    console.print("  [green]✓[/green] Slide 6: Networking")

    if options.get("include_security"):
        _slide_security(prs, security, findings)
        console.print("  [green]✓[/green] Slide 7: Security & Compliance")

    if options.get("include_costs"):
        _slide_costs(prs, costs)
        console.print("  [green]✓[/green] Slide 8: Cost Analysis")

    _slide_recommendations(prs, findings)
    console.print("  [green]✓[/green] Slide 9: Recommendations")

    _slide_closing(prs, config)
    console.print("  [green]✓[/green] Slide 10: Next Steps & Closing")

    prs.save(str(output_path))
    console.print(f"  [green]✓[/green] Saved: {output_path}")
