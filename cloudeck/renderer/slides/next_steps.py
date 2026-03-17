"""Next Steps slide renderer."""
from __future__ import annotations

from pptx.util import Pt

from cloudeck.config import Config
from cloudeck.renderer.theme import FONT_NAME


def render_next_steps(slide, config: Config) -> None:
    """Render next steps: agreed actions, next review date, advisor contact."""
    for ph in slide.placeholders:
        idx = ph.placeholder_format.idx
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        run = p.add_run()
        run.font.name = FONT_NAME

        if idx == 0:
            run.text = "Next Steps"
            run.font.bold = True
            run.font.size = Pt(24)
        elif idx == 1:
            lines = [
                "Agreed Actions:",
                "  1. _______________________________________________",
                "  2. _______________________________________________",
                "  3. _______________________________________________",
                "",
                "Next Review Date: ___________________________",
                "",
            ]
            if config.advisor_name or config.advisor_email:
                lines.append("Advisor Contact:")
                if config.advisor_name:
                    lines.append(f"  {config.advisor_name}")
                if config.advisor_company:
                    lines.append(f"  {config.advisor_company}")
                if config.advisor_email:
                    lines.append(f"  {config.advisor_email}")
            tf.text = "\n".join(lines)
