"""Azure color palette and font helpers for PowerPoint theme."""
from __future__ import annotations

from pptx.dml.color import RGBColor
from pptx.util import Pt

# Azure brand colors
PRIMARY = RGBColor(0x00, 0x78, 0xD4)    # #0078D4 Azure Blue
CRITICAL = RGBColor(0xD1, 0x34, 0x38)   # #D13438 Red
WARNING = RGBColor(0xFF, 0xB9, 0x00)    # #FFB900 Amber
GOOD = RGBColor(0x10, 0x7C, 0x10)       # #107C10 Green
NEUTRAL = RGBColor(0x8A, 0x88, 0x86)    # #8A8886 Grey
DARK = RGBColor(0x0F, 0x1E, 0x36)       # #0F1E36 Dark Navy (cover background)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BLACK = RGBColor(0x00, 0x00, 0x00)
LIGHT_GREY = RGBColor(0xF3, 0xF2, 0xF1)

# Severity → color map
SEVERITY_COLORS: dict[str, RGBColor] = {
    "critical": CRITICAL,
    "warning": WARNING,
    "info": PRIMARY,
}

# Chart palette (ordered for categorical series)
CHART_PALETTE: list[RGBColor] = [
    PRIMARY,
    GOOD,
    WARNING,
    CRITICAL,
    NEUTRAL,
    RGBColor(0x60, 0x27, 0xD6),  # Purple accent
]

# Font size constants
FONT_TITLE = Pt(28)
FONT_HEADING = Pt(18)
FONT_BODY = Pt(11)
FONT_SMALL = Pt(9)
FONT_NAME = "Segoe UI"


def apply_title_style(tf) -> None:  # type: ignore[no-untyped-def]
    """Apply title styling to a TextFrame."""
    for para in tf.paragraphs:
        for run in para.runs:
            run.font.name = FONT_NAME
            run.font.size = FONT_TITLE
            run.font.bold = True
            run.font.color.rgb = WHITE


def apply_body_style(tf) -> None:  # type: ignore[no-untyped-def]
    """Apply body styling to a TextFrame."""
    for para in tf.paragraphs:
        for run in para.runs:
            run.font.name = FONT_NAME
            run.font.size = FONT_BODY
            run.font.color.rgb = BLACK
