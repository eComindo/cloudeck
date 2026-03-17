"""ReportRenderer — orchestrates all slide renderers to produce a .pptx."""
from __future__ import annotations

import importlib.resources
from datetime import date
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt

from cloudeck.analyzer import AnalysisResult
from cloudeck.config import Config
from cloudeck.parser import ProcessedData
from cloudeck.renderer.slides.cover import render_cover
from cloudeck.renderer.slides.executive_summary import render_executive_summary
from cloudeck.renderer.slides.subscription_overview import render_subscription_overview
from cloudeck.renderer.slides.compute import render_compute
from cloudeck.renderer.slides.storage import render_storage
from cloudeck.renderer.slides.database import render_database
from cloudeck.renderer.slides.networking import render_networking
from cloudeck.renderer.slides.security import render_security
from cloudeck.renderer.slides.cost import render_cost
from cloudeck.renderer.slides.advisor import render_advisor
from cloudeck.renderer.slides.recommendations import render_recommendations
from cloudeck.renderer.slides.next_steps import render_next_steps
from cloudeck.renderer.slides.appendix import render_appendix
from cloudeck.renderer.slides.kubernetes import render_kubernetes
from cloudeck.renderer.slides.middleware import render_middleware


_SLIDE_COVER = 0
_SLIDE_EXEC_SUMMARY = 1
_SLIDE_SUB_OVERVIEW = 2
_SLIDE_COMPUTE = 3
_SLIDE_STORAGE = 4
_SLIDE_DATABASE = 5
_SLIDE_NETWORKING = 6
_SLIDE_KUBERNETES = 7
_SLIDE_MIDDLEWARE = 8
_SLIDE_SECURITY = 9
_SLIDE_COST = 10
_SLIDE_ADVISOR = 11
_SLIDE_RECOMMENDATIONS = 12
_SLIDE_NEXT_STEPS = 13


class ReportMetadata:
    def __init__(self, config: Config, az_version: str = "unknown",
                 collection_durations: dict | None = None) -> None:
        self.generated_at = date.today().isoformat()
        self.tool_version = _get_tool_version()
        self.az_version = az_version
        self.subscription_count = len(config.subscriptions)
        self.collection_durations = collection_durations or {}

    def as_dict(self) -> dict:
        return {
            "generated_at": self.generated_at,
            "tool_version": self.tool_version,
            "az_version": self.az_version,
            "subscription_count": self.subscription_count,
            "collection_durations": self.collection_durations,
        }


def _get_tool_version() -> str:
    try:
        from cloudeck import __version__
        return __version__
    except Exception:
        return "unknown"


def get_template_path(config: Config) -> Path:
    """Return user-specified template path or the built-in default."""
    if config.template_path and config.template_path.exists():
        return config.template_path
    # Built-in template shipped as package data
    builtin = Path(__file__).parent.parent / "templates" / "cloudeck-template.pptx"
    if builtin.exists():
        return builtin
    raise FileNotFoundError(
        "Built-in template not found. Reinstall cloudeck or provide --template-path."
    )


class ReportRenderer:
    def __init__(
        self,
        data: ProcessedData,
        result: AnalysisResult,
        config: Config,
        metadata: ReportMetadata | None = None,
    ) -> None:
        self.data = data
        self.result = result
        self.config = config
        self.metadata = metadata or ReportMetadata(config)

    def render(self, output_path: Path) -> None:
        """Render the full report to output_path."""
        template = get_template_path(self.config)
        prs = Presentation(str(template))
        report_date = date.today()

        slides = prs.slides
        slide_list = list(slides)

        def _get_slide(idx: int):
            if idx < len(slide_list):
                return slide_list[idx]
            # Add a new slide using the last available layout
            layout = prs.slide_layouts[min(idx, len(prs.slide_layouts) - 1)]
            return prs.slides.add_slide(layout)

        # Render each slide
        render_cover(_get_slide(_SLIDE_COVER), self.config, report_date)
        render_executive_summary(_get_slide(_SLIDE_EXEC_SUMMARY), self.data, self.result)

        # Subscription overview only if >1 subscription
        if len(self.config.subscriptions) > 1:
            render_subscription_overview(_get_slide(_SLIDE_SUB_OVERVIEW), self.data, self.result)

        render_compute(
            _get_slide(_SLIDE_COMPUTE),
            self.data,
            [f for f in self.result.findings if f.category == "compute"],
        )
        render_storage(
            _get_slide(_SLIDE_STORAGE),
            self.data,
            [f for f in self.result.findings if f.category == "storage"],
        )
        render_database(
            _get_slide(_SLIDE_DATABASE),
            self.data,
            [f for f in self.result.findings if f.category == "database"],
        )
        render_networking(
            _get_slide(_SLIDE_NETWORKING),
            self.data,
            [f for f in self.result.findings if f.category == "networking"],
        )

        # Kubernetes slide
        if self.data.kubernetes_clusters:
            render_kubernetes(
                _get_slide(_SLIDE_KUBERNETES),
                self.data,
                [f for f in self.result.findings if f.category == "kubernetes"],
            )
        else:
            _render_domain_unavailable(_get_slide(_SLIDE_KUBERNETES), "Kubernetes (AKS)")

        # Middleware slide
        if self.data.middleware_resources:
            render_middleware(
                _get_slide(_SLIDE_MIDDLEWARE),
                self.data,
                [f for f in self.result.findings if f.category == "middleware"],
            )
        else:
            _render_domain_unavailable(_get_slide(_SLIDE_MIDDLEWARE), "Middleware (Service Bus & Redis)")

        # Security slide (conditional)
        if not self.config.options.skip_security:
            sec_data_available = bool(self.data.secure_scores or self.data.assessments or self.data.alerts)
            if sec_data_available:
                render_security(
                    _get_slide(_SLIDE_SECURITY),
                    self.data,
                    [f for f in self.result.findings if f.category == "security"],
                )
            else:
                _render_domain_unavailable(_get_slide(_SLIDE_SECURITY), "Security")

        # Cost slide (conditional)
        if not self.config.options.skip_cost:
            cost_available = any(s.data_available for s in self.data.cost_summaries)
            if cost_available:
                render_cost(
                    _get_slide(_SLIDE_COST),
                    self.data,
                    [f for f in self.result.findings if f.category == "cost"],
                )
            else:
                _render_domain_unavailable(_get_slide(_SLIDE_COST), "Cost")

        render_advisor(
            _get_slide(_SLIDE_ADVISOR),
            self.data,
            [f for f in self.result.findings],
        )
        render_recommendations(_get_slide(_SLIDE_RECOMMENDATIONS), self.result.findings)
        render_next_steps(_get_slide(_SLIDE_NEXT_STEPS), self.config)

        # Appendix slides
        render_appendix(prs, self.data, self.result, self.metadata.as_dict())

        # Save
        output_path.parent.mkdir(parents=True, exist_ok=True)
        prs.save(str(output_path))


def _render_domain_unavailable(slide, domain_name: str) -> None:
    """Write a 'data not available' notice on a slide."""
    from pptx.util import Inches, Pt
    from cloudeck.renderer.theme import FONT_NAME, NEUTRAL

    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        try:
            tf = ph.text_frame
            tf.clear()
            p = tf.paragraphs[0]
            run = p.add_run()
            if idx == 0:
                run.text = domain_name
            else:
                run.text = f"{domain_name} data is not available (skipped or not collected)."
                run.font.color.rgb = NEUTRAL
            run.font.name = FONT_NAME
            run.font.size = Pt(12)
        except Exception:
            pass
