"""Script to generate the built-in cloudeck-template.pptx."""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from lxml import etree
import os

PRIMARY = RGBColor(0x00, 0x78, 0xD4)
DARK = RGBColor(0x0F, 0x1E, 0x36)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT = RGBColor(0xF3, 0xF2, 0xF1)
NEUTRAL = RGBColor(0x8A, 0x88, 0x86)
FONT = "Segoe UI"

prs = Presentation()
prs.slide_width = Inches(13.33)
prs.slide_height = Inches(7.5)

slide_master = prs.slide_master

def make_layout(name, bg_color=None):
    """Clone the blank layout and give it a name."""
    blank = prs.slide_layouts[6]  # blank
    from pptx.oxml import parse_xml
    from copy import deepcopy
    new_layout = deepcopy(blank.element)
    # rename
    cSld = new_layout.find(qn("p:cSld"))
    if cSld is not None:
        cSld.set("name", name)
    return new_layout


def add_slide_with_title_body(prs, title_text, bg_dark=False):
    """Add a slide using the blank layout with title + body textboxes."""
    layout = prs.slide_layouts[6]  # blank
    slide = prs.slides.add_slide(layout)

    bg = slide.background
    fill = bg.fill
    if bg_dark:
        fill.solid()
        fill.fore_color.rgb = DARK
    else:
        fill.solid()
        fill.fore_color.rgb = WHITE

    # Title bar (top strip)
    bar = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        Inches(0), Inches(0),
        prs.slide_width, Inches(1.05),
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = PRIMARY if not bg_dark else DARK
    bar.line.fill.background()

    # Title text
    title_box = slide.shapes.add_textbox(
        Inches(0.3), Inches(0.1),
        Inches(12), Inches(0.85),
    )
    tf = title_box.text_frame
    tf.word_wrap = False
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = title_text
    run.font.name = FONT
    run.font.size = Pt(24)
    run.font.bold = True
    run.font.color.rgb = WHITE

    # Body area placeholder textbox
    body_box = slide.shapes.add_textbox(
        Inches(0.3), Inches(1.15),
        Inches(4.8), Inches(5.8),
    )
    body_tf = body_box.text_frame
    body_tf.word_wrap = True
    bp = body_tf.paragraphs[0]
    brun = bp.add_run()
    brun.text = ""
    brun.font.name = FONT
    brun.font.size = Pt(11)

    return slide


# ── Slide 1: Cover ──────────────────────────────────────────────────────────
cover_layout = prs.slide_layouts[6]
slide_cover = prs.slides.add_slide(cover_layout)
bg = slide_cover.background
bg.fill.solid()
bg.fill.fore_color.rgb = DARK

# Top accent bar
bar = slide_cover.shapes.add_shape(1, Inches(0), Inches(0), prs.slide_width, Inches(0.18))
bar.fill.solid()
bar.fill.fore_color.rgb = PRIMARY
bar.line.fill.background()

# Title
tb = slide_cover.shapes.add_textbox(Inches(0.8), Inches(1.8), Inches(11), Inches(1.2))
tf = tb.text_frame
p = tf.paragraphs[0]
r = p.add_run()
r.text = "Azure Cloud Usage Report"
r.font.name = FONT; r.font.size = Pt(36); r.font.bold = True; r.font.color.rgb = WHITE

# Subtitle
tb2 = slide_cover.shapes.add_textbox(Inches(0.8), Inches(3.0), Inches(10), Inches(0.7))
tf2 = tb2.text_frame
p2 = tf2.paragraphs[0]
r2 = p2.add_run()
r2.text = "{{customer_name}}"
r2.font.name = FONT; r2.font.size = Pt(22); r2.font.color.rgb = PRIMARY

# Date
tb3 = slide_cover.shapes.add_textbox(Inches(0.8), Inches(3.9), Inches(6), Inches(0.5))
r3 = tb3.text_frame.paragraphs[0].add_run()
r3.text = "{{report_date}}"
r3.font.name = FONT; r3.font.size = Pt(14); r3.font.color.rgb = NEUTRAL

# Photographer line
tb4 = slide_cover.shapes.add_textbox(Inches(0.8), Inches(4.5), Inches(8), Inches(0.5))
r4 = tb4.text_frame.paragraphs[0].add_run()
r4.text = "Prepared by: {{advisor_name}}"
r4.font.name = FONT; r4.font.size = Pt(12); r4.font.color.rgb = NEUTRAL

# Confidentiality
tb5 = slide_cover.shapes.add_textbox(Inches(0.8), Inches(6.8), Inches(11), Inches(0.5))
r5 = tb5.text_frame.paragraphs[0].add_run()
r5.text = "Confidential — For Customer Use Only"
r5.font.name = FONT; r5.font.size = Pt(9); r5.font.color.rgb = NEUTRAL

# Bottom accent bar
bbar = slide_cover.shapes.add_shape(1, Inches(0), Inches(7.32), prs.slide_width, Inches(0.18))
bbar.fill.solid(); bbar.fill.fore_color.rgb = PRIMARY; bbar.line.fill.background()


# ── Slides 2-14: Content slides ─────────────────────────────────────────────
content_slides = [
    "Executive Summary",
    "Subscription Overview",
    "Compute",
    "Storage",
    "Database",
    "Networking",
    "Security",
    "Cost & Spend",
    "Azure Advisor",
    "Recommendations",
    "Next Steps",
    "Appendix A1 — Findings",
    "Appendix A2 — Resources",
    "Appendix A3 — Metadata",
]

for title in content_slides:
    add_slide_with_title_body(prs, title)


# ── Save ──────────────────────────────────────────────────────────────────────
out = os.path.join(os.path.dirname(__file__), "cloudeck", "templates", "cloudeck-template.pptx")
os.makedirs(os.path.dirname(out), exist_ok=True)
prs.save(out)
print(f"Saved: {out}")
print(f"Slides: {len(prs.slides)}")
