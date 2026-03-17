"""Cover slide renderer."""
from __future__ import annotations

from datetime import date

from pptx.util import Pt

from cloudeck.config import Config
from cloudeck.renderer.theme import FONT_NAME, WHITE


def render_cover(slide, config: Config, report_date: date) -> None:
    """Populate cover slide placeholders."""
    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()

        if idx == 0:  # Title
            run.text = "Azure Cloud Usage Report"
        elif idx == 1:  # Subtitle / customer
            run.text = config.customer_name
        elif idx == 2:  # Date
            run.text = report_date.strftime("%B %d, %Y")
        elif idx == 3:  # Prepared by
            parts = [config.advisor_name]
            if config.advisor_company:
                parts.append(config.advisor_company)
            run.text = " | ".join(p for p in parts if p)
        elif idx == 4:  # Confidentiality
            run.text = "Confidential — For Customer Use Only"

        if run.text:
            run.font.name = FONT_NAME
            run.font.color.rgb = WHITE
