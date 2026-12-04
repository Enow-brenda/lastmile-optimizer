"""Shared visual language for the LastMile Optimizer deck."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches, Pt

SLIDE_W = 13.333
SLIDE_H = 7.5
FONT = "Segoe UI"
MONO = "Consolas"

NAVY = "0B1F3A"
NAVY_2 = "122D4D"
NAVY_3 = "1B3A5C"
TEAL = "00B4D8"
TEAL_DARK = "0077B6"
AMBER = "F4A261"
CORAL = "EF476F"
OFFWHITE = "F8FAFC"
WHITE = "FFFFFF"
INK = "10243E"
BODY = "31465F"
MUTED = "6B7F95"
LINE = "DCE5EE"
SOFT = "EEF4F8"
SOFT_TEAL = "E6F7FB"
SOFT_AMBER = "FDF0E5"
SOFT_CORAL = "FCE9EE"

ASSETS = Path(__file__).resolve().parent / "assets"


def C(value: str) -> RGBColor:
    return RGBColor.from_string(value.replace("#", "").upper())


def set_bg(slide, color: str) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = C(color)


def _style_run(run, size: float, color: str, bold: bool, italic: bool, font: str) -> None:
    f = run.font
    f.name = font
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.color.rgb = C(color)


def add_text(
    slide,
    text: str,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    size: float = 18,
    color: str = INK,
    bold: bool = False,
    italic: bool = False,
    font: str = FONT,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    line_spacing: float = 1.0,
    space_after: float = 0,
    margins: tuple[float, float, float, float] = (0, 0, 0, 0),
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(margins[0])
    tf.margin_right = Inches(margins[1])
    tf.margin_top = Inches(margins[2])
    tf.margin_bottom = Inches(margins[3])
    lines = text.split("\n")
    for index, line in enumerate(lines):
        para = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
        para.alignment = align
        para.line_spacing = line_spacing
        para.space_after = Pt(space_after)
        run = para.add_run()
        run.text = line
        _style_run(run, size, color, bold, italic, font)
    return box


def add_bullets(
    slide,
    items: list[str],
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    size: float = 15,
    color: str = BODY,
    accent: str = TEAL,
    bullet: str = "\u25aa",
    spacing: float = 7,
    line_spacing: float = 1.05,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    for index, item in enumerate(items):
        para = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
        para.line_spacing = line_spacing
        para.space_after = Pt(spacing)
        marker = para.add_run()
        marker.text = f"{bullet}  "
        _style_run(marker, size, accent, True, False, FONT)
        body = para.add_run()
        body.text = item
        _style_run(body, size, color, False, False, FONT)
    return box


def add_box(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: str = WHITE,
    line: str | None = LINE,
    line_width: float = 1.0,
    radius: float = 0.06,
    shape=MSO_SHAPE.ROUNDED_RECTANGLE,
):
    box = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        box.adjustments[0] = radius
    box.fill.solid()
    box.fill.fore_color.rgb = C(fill)
    if line:
        box.line.color.rgb = C(line)
        box.line.width = Pt(line_width)
    else:
        box.line.fill.background()
    box.shadow.inherit = False
    return box


def add_chip(
    slide,
    text: str,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: str = SOFT_TEAL,
    color: str = TEAL_DARK,
    size: float = 11,
    bold: bool = True,
    line: str | None = None,
    radius: float = 0.45,
):
    box = add_box(slide, x, y, w, h, fill=fill, line=line, radius=radius)
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.08)
    tf.margin_right = Inches(0.08)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    para = tf.paragraphs[0]
    para.alignment = PP_ALIGN.CENTER
    run = para.add_run()
    run.text = text
    _style_run(run, size, color, bold, False, FONT)
    return box


def add_arrow(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    color: str = TEAL,
    direction: str = "right",
):
    shapes = {
        "right": MSO_SHAPE.RIGHT_ARROW,
        "left": MSO_SHAPE.LEFT_ARROW,
        "down": MSO_SHAPE.DOWN_ARROW,
        "up": MSO_SHAPE.UP_ARROW,
    }
    arrow = slide.shapes.add_shape(shapes[direction], Inches(x), Inches(y), Inches(w), Inches(h))
    arrow.fill.solid()
    arrow.fill.fore_color.rgb = C(color)
    arrow.line.fill.background()
    arrow.shadow.inherit = False
    return arrow


def add_line(slide, x1: float, y1: float, x2: float, y2: float, *, color: str = LINE, width: float = 0.75):
    line = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    line.line.color.rgb = C(color)
    line.line.width = Pt(width)
    return line


def add_picture_cover(slide, path: Path, x: float, y: float, w: float, h: float):
    image = Image.open(path)
    iw, ih = image.size
    target_ratio = w / h
    source_ratio = iw / ih
    picture = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    if source_ratio > target_ratio:
        crop = (1 - target_ratio / source_ratio) / 2
        picture.crop_left = crop
        picture.crop_right = crop
    elif source_ratio < target_ratio:
        crop = (1 - source_ratio / target_ratio) / 2
        picture.crop_top = crop
        picture.crop_bottom = crop
    return picture


def add_footer(slide, number: int, *, dark: bool = False) -> None:
    line_color = "2A4563" if dark else LINE
    muted = "8FB3C9" if dark else MUTED
    add_line(slide, 0.65, 7.02, 12.68, 7.02, color=line_color, width=0.6)
    add_text(
        slide,
        "LastMile Optimizer  \u00b7  Cloud Computing & Virtualisation",
        0.65,
        7.10,
        8.0,
        0.22,
        size=8,
        color=muted,
    )
    add_text(
        slide,
        f"{number:02d} / 16",
        11.72,
        7.10,
        0.96,
        0.22,
        size=8,
        color=muted,
        align=PP_ALIGN.RIGHT,
    )


def add_header(
    slide,
    number: int,
    kicker: str,
    title: str,
    *,
    subtitle: str | None = None,
    dark: bool = False,
) -> None:
    add_box(slide, 0.65, 0.42, 0.58, 0.055, fill=TEAL, line=None, radius=0.5)
    add_text(
        slide,
        kicker.upper(),
        0.65,
        0.55,
        10.0,
        0.25,
        size=9.5,
        color=TEAL if dark else TEAL_DARK,
        bold=True,
    )
    add_text(
        slide,
        title,
        0.65,
        0.86,
        12.03,
        0.64,
        size=28,
        color=WHITE if dark else INK,
        bold=True,
        line_spacing=0.94,
    )
    if subtitle:
        add_text(
            slide,
            subtitle,
            0.65,
            1.54,
            11.8,
            0.42,
            size=12.5,
            color="B8CCDC" if dark else MUTED,
        )
    add_footer(slide, number, dark=dark)


def add_photo_credit(slide, text: str, *, x: float = 0.65, y: float = 6.76, dark: bool = True):
    add_text(
        slide,
        text,
        x,
        y,
        max(0.8, SLIDE_W - x - 0.2),
        0.2,
        size=7,
        color="A9C0D2" if dark else MUTED,
        italic=True,
    )
