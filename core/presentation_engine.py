"""Generate colourful, editable PowerPoint presentations for ULTRON Creative Mode."""
from pathlib import Path
import re
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

PALETTES = [
    ("071A2B", "00C8F0", "F8FCFF", "B8D7E8"),
    ("10233F", "FFB84D", "FFFFFF", "D7E5F4"),
    ("172B36", "54D6A0", "FFFFFF", "C8E7DE"),
    ("292044", "D69BFF", "FFFFFF", "E4D8F5"),
    ("3A2027", "FF7D91", "FFFFFF", "F3DCE1"),
]


def _rgb(value):
    value = (value or "").lstrip("#")
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", value):
        value = "071A2B"
    return RGBColor.from_string(value.upper())


def _clean(value, limit=500):
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    return value[:limit]


def normalize_deck(data, topic):
    if not isinstance(data, dict):
        raise ValueError("Presentation content was not a JSON object.")
    title = _clean(data.get("title") or topic, 120)
    subtitle = _clean(data.get("subtitle") or "A clear, visual and technically grounded overview", 220)
    source_note = _clean(data.get("accuracy_note") or "Verify course-specific requirements and local standards where applicable.", 240)
    raw_slides = data.get("slides")
    if not isinstance(raw_slides, list) or len(raw_slides) < 4:
        raise ValueError("The model did not provide enough presentation slides.")
    slides = []
    for raw in raw_slides[:12]:
        if not isinstance(raw, dict):
            continue
        points = raw.get("points", [])
        if isinstance(points, str):
            points = [points]
        if not isinstance(points, list):
            points = []
        points = [_clean(p, 220) for p in points if _clean(p, 220)][:5]
        if not points:
            continue
        visual_items = raw.get("visual_items", [])
        if isinstance(visual_items, str):
            visual_items = re.split(r"\s*(?:->|→|;|\|)\s*", visual_items)
        if not isinstance(visual_items, list):
            visual_items = []
        visual_items = [_clean(item, 65) for item in visual_items if _clean(item, 65)][:4]
        if not visual_items:
            visual_items = [_clean(raw.get("visual") or "Concept", 65)]
        slides.append({
            "title": _clean(raw.get("title") or "Key concept", 100),
            "subtitle": _clean(raw.get("subtitle") or "", 180),
            "points": points,
            "takeaway": _clean(raw.get("takeaway") or "", 220),
            "visual": _clean(raw.get("visual") or "Concept illustration", 100),
            "visual_type": _clean(raw.get("visual_type") or "process", 20).lower(),
            "visual_items": visual_items,
            "label": _clean(raw.get("label") or "EXPLORE", 30),
        })
    if len(slides) < 4:
        raise ValueError("The presentation contains too few usable slides.")
    return {"title": title, "subtitle": subtitle, "accuracy_note": source_note, "slides": slides}


def _add_text(slide, text, x, y, w, h, size, color, bold=False, font="Aptos", align=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.text = text
    p.font.name = font
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = _rgb(color)
    if align is not None:
        p.alignment = align
    return box


def _add_bg(slide, bg):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = _rgb(bg)


def _add_accent_bar(slide, accent):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.14), Inches(7.5))
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(accent)
    shape.line.fill.background()


def build_pptx(deck, output_path: Path):
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # Cover slide
    slide = prs.slides.add_slide(blank)
    bg, accent, white, muted = PALETTES[0]
    _add_bg(slide, bg)
    _add_accent_bar(slide, accent)
    # Decorative geometric rings
    for x, y, d, line_color in [(9.0, 1.0, 3.1, accent), (9.55, 1.55, 2.0, "FFFFFF"), (10.1, 2.1, 0.9, accent)]:
        ring = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
        ring.fill.background()
        ring.line.color.rgb = _rgb(line_color)
        ring.line.width = Pt(2)
    _add_text(slide, "ULTRON  /  CREATIVE STUDIO", 0.85, 0.65, 6.8, 0.35, 12, accent, True)
    _add_text(slide, deck["title"], 0.85, 2.0, 8.0, 1.7, 34, white, True)
    _add_text(slide, deck["subtitle"], 0.9, 4.0, 7.3, 1.0, 18, muted)
    _add_text(slide, "A VISUAL TECHNICAL PRESENTATION", 0.9, 6.55, 7.0, 0.35, 10, accent, True)

    total = len(deck["slides"])
    for index, item in enumerate(deck["slides"], start=1):
        bg, accent, white, muted = PALETTES[(index - 1) % len(PALETTES)]
        slide = prs.slides.add_slide(blank)
        _add_bg(slide, bg)
        _add_accent_bar(slide, accent)
        _add_text(slide, f"{index:02d}  /  {total:02d}     {item['label'].upper()}", 0.72, 0.42, 8.5, 0.3, 10, accent, True)
        _add_text(slide, item["title"], 0.72, 0.95, 11.8, 0.78, 27, white, True)
        if item["subtitle"]:
            _add_text(slide, item["subtitle"], 0.75, 1.78, 11.5, 0.55, 13, muted)
        # Content panel
        panel = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.72), Inches(2.45), Inches(8.0), Inches(3.85))
        panel.fill.solid()
        panel.fill.fore_color.rgb = _rgb("0B2538")
        panel.line.color.rgb = _rgb(accent)
        panel.line.transparency = 65
        tf = panel.text_frame
        tf.clear()
        tf.word_wrap = True
        tf.margin_left = Inches(0.32)
        tf.margin_right = Inches(0.28)
        tf.margin_top = Inches(0.24)
        tf.margin_bottom = Inches(0.18)
        for p_index, point in enumerate(item["points"]):
            p = tf.paragraphs[0] if p_index == 0 else tf.add_paragraph()
            p.text = "•  " + point
            p.level = 0
            p.font.name = "Aptos"
            p.font.size = Pt(17 if len(item["points"]) <= 4 else 15)
            p.font.color.rgb = _rgb(white)
            p.space_after = Pt(18)
        # Visual cue card
        visual = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(9.05), Inches(2.45), Inches(3.55), Inches(3.85))
        visual.fill.solid()
        visual.fill.fore_color.rgb = _rgb("102D42")
        visual.line.color.rgb = _rgb(accent)
        visual.line.width = Pt(1.5)
        _add_text(slide, "LABELLED VISUAL", 9.38, 2.75, 2.9, 0.3, 10, accent, True)
        _add_text(slide, item["visual"], 9.38, 3.08, 2.9, 0.55, 13, white, True)
        node_y = 3.78
        for node_index, node_text in enumerate(item["visual_items"][:4]):
            node = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(9.42), Inches(node_y), Inches(2.78), Inches(0.42))
            node.fill.solid()
            node.fill.fore_color.rgb = _rgb("183B50")
            node.line.color.rgb = _rgb(accent)
            node.line.width = Pt(1)
            node_tf = node.text_frame
            node_tf.clear()
            node_tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            node_tf.margin_left = Inches(0.06)
            node_tf.margin_right = Inches(0.06)
            node_p = node_tf.paragraphs[0]
            node_p.text = node_text
            node_p.alignment = PP_ALIGN.CENTER
            node_p.font.name = "Aptos"
            node_p.font.size = Pt(10)
            node_p.font.bold = True
            node_p.font.color.rgb = _rgb(white)
            node_y += 0.55
            if node_index < min(len(item["visual_items"]), 4) - 1:
                _add_text(slide, "↓", 10.55, node_y - 0.08, 0.5, 0.2, 10, accent, True, align=PP_ALIGN.CENTER)
                node_y += 0.16
        if item["takeaway"]:
            _add_text(slide, "KEY TAKEAWAY", 0.78, 6.55, 1.55, 0.22, 9, accent, True)
            _add_text(slide, item["takeaway"], 2.35, 6.48, 9.9, 0.38, 11, muted)
        _add_text(slide, "ULTRON  •  LEARN / DESIGN / DISCOVER", 0.78, 7.12, 7.5, 0.2, 8, muted)

    # Closing / accuracy note slide
    slide = prs.slides.add_slide(blank)
    _add_bg(slide, "071A2B")
    _add_accent_bar(slide, "00C8F0")
    _add_text(slide, "KEY MESSAGE", 0.85, 1.0, 5.0, 0.35, 12, "00C8F0", True)
    _add_text(slide, "Understand the process.\nApply the knowledge.", 0.85, 1.8, 9.8, 1.7, 32, "FFFFFF", True)
    _add_text(slide, deck["accuracy_note"], 0.9, 4.45, 10.8, 0.8, 14, "B8D7E8")
    _add_text(slide, "END OF PRESENTATION", 0.9, 6.55, 6.0, 0.3, 10, "00C8F0", True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    return output_path
