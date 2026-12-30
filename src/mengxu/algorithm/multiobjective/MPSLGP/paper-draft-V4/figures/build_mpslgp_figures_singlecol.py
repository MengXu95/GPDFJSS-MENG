"""Build single-column-proportioned editable figures for MPSLGP (Figs. 1-3).

Designed on a 10.5 in wide canvas with 20-24 pt text so that when scaled to
IEEE TAI single-column width (3.5 in = 252 pt), rendered text is ~7.0-8.2 pt,
matching the 8 pt IEEE figure caption size.
"""

from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE, MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "MPSLGP_Editable_Figures_SingleCol.pptx"

SLIDE_W = 10.6
SLIDE_H = 11.4
FONT = "Comic Sans MS"

INK = "111827"
BLUE = "2563EB"
BLUE_DARK = "1D4ED8"
BLUE_LIGHT = "DBEAFE"
BLUE_MID = "93C5FD"
ORANGE = "F97316"
ORANGE_DARK = "C2410C"
ORANGE_LIGHT = "FFEDD5"
ORANGE_MID = "FDBA74"
PURPLE = "6E3FA8"
PURPLE_LIGHT = "E8DCF3"
GRAY = "64748B"
GRAY_DARK = "334155"
GRAY_LIGHT = "F3F4F6"
GRAY_BORDER = "CBD5E1"
WHITE = "FFFFFF"

LAMBDA = "\u03bb"
MULTIPLY = "\u00d7"
RIGHT = "\u2192"
LEFT = "\u2190"
MINUS = "\u2212"
INTERSECT = "\u2229"


def rgb(value):
    return RGBColor.from_string(value)


def add_rich_runs(paragraph, text, size_pt=21, ink=INK, bold=False):
    """Render inline ^sup^ and _sub_ segments cleanly."""
    idx = 0
    n = len(text)
    while idx < n:
        ch = text[idx]
        if ch in ("_", "^") and idx + 1 < n:
            mode = ch
            end = text.find(mode, idx + 1)
            if end != -1:
                segment = text[idx + 1:end]
                run = paragraph.add_run()
                run.text = segment
                run.font.name = FONT
                run.font.size = Pt(size_pt)
                run.font.bold = bold
                run.font.color.rgb = rgb(ink)
                run._r.get_or_add_rPr().set("baseline", "30000" if mode == "^" else "-25000")
                idx = end + 1
                continue
        next_sub = text.find("_", idx)
        next_sup = text.find("^", idx)
        stops = [p for p in (next_sub, next_sup) if p != -1]
        end = min(stops) if stops else n
        if end == idx:
            end = idx + 1
        run = paragraph.add_run()
        run.text = text[idx:end]
        run.font.name = FONT
        run.font.size = Pt(size_pt)
        run.font.bold = bold
        run.font.color.rgb = rgb(ink)
        idx = end


def label(slide, name, left, top, width, height, content,
          size_pt=21, ink=INK, bold=False, align=PP_ALIGN.CENTER, line_spacing=1.08):
    item = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    item.name = name
    frame = item.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.margin_left = frame.margin_right = Inches(0.03)
    frame.margin_top = frame.margin_bottom = Inches(0.02)
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    for index, text_line in enumerate(content.split("\n")):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = line_spacing
        paragraph.space_before = paragraph.space_after = Pt(0)
        add_rich_runs(paragraph, text_line, size_pt=size_pt, ink=ink, bold=bold)
    return item


def clear_shadow(item):
    item.shadow.inherit = False
    spPr = item._element.spPr
    for eff in spPr.findall("{http://schemas.openxmlformats.org/drawingml/2006/main}effectLst"):
        spPr.remove(eff)
    spPr.append(OxmlElement("a:effectLst"))
    style = item._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}style")
    if style is not None:
        eff_ref = style.find("{http://schemas.openxmlformats.org/drawingml/2006/main}effectRef")
        if eff_ref is not None:
            eff_ref.set("idx", "0")


def form(slide, name, left, top, width, height, fill=WHITE, stroke=BLUE_MID,
         kind=MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, dashed=False, weight=1.6, alpha=None):
    item = slide.shapes.add_shape(kind, Inches(left), Inches(top), Inches(width), Inches(height))
    item.name = name
    clear_shadow(item)
    if kind == MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE:
        item.adjustments[0] = 0.06
    if fill is None:
        item.fill.background()
    else:
        item.fill.solid()
        item.fill.fore_color.rgb = rgb(fill)
        if alpha is not None:
            srgb = item.fill._xPr.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr")
            if srgb is not None:
                a = OxmlElement("a:alpha")
                a.set("val", str(int(alpha * 100000)))
                srgb.append(a)
    if stroke is None:
        item.line.fill.background()
    else:
        item.line.color.rgb = rgb(stroke)
        item.line.width = Pt(weight)
        if dashed:
            item.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    return item


def block(slide, name, left, top, width, height, content,
          fill=BLUE_LIGHT, stroke=BLUE, ink=INK, size_pt=21, bold=False,
          kind=MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, weight=1.6):
    box = form(slide, name, left, top, width, height, fill, stroke, kind=kind, weight=weight)
    label(slide, name + " text", left + 0.04, top + 0.02, width - 0.08, height - 0.04,
          content, size_pt=size_pt, ink=ink, bold=bold)
    return box


def panel(slide, name, left, top, width, height, title, accent=BLUE, size_pt=22):
    header_fill = BLUE_LIGHT if accent == BLUE else ORANGE_LIGHT if accent == ORANGE else PURPLE_LIGHT
    header_ink = BLUE_DARK if accent == BLUE else ORANGE_DARK if accent == ORANGE else PURPLE
    border = BLUE_MID if accent == BLUE else ORANGE_MID if accent == ORANGE else PURPLE
    outer = form(slide, name, left, top, width, height, WHITE, border, weight=1.7)
    form(slide, name + " header", left + 0.08, top + 0.08, width - 0.16, 0.56, header_fill, None)
    label(slide, name + " header text", left + 0.10, top + 0.09, width - 0.20, 0.54,
          title, size_pt=size_pt, ink=header_ink, bold=True)
    return outer


def arrow(slide, name, start, end, color=BLUE, weight=2.2, head=True, dashed=False):
    connector = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT,
        Inches(start[0]), Inches(start[1]),
        Inches(end[0]), Inches(end[1]),
    )
    connector.name = name
    clear_shadow(connector)
    connector.line.color.rgb = rgb(color)
    connector.line.width = Pt(weight)
    if dashed:
        connector.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    if head:
        tail = OxmlElement("a:tailEnd")
        tail.set("type", "triangle")
        tail.set("w", "med")
        tail.set("len", "med")
        connector.line._get_or_add_ln().append(tail)
    return connector


def route(slide, name, points, color=ORANGE, weight=2.3, dashed=False):
    for i, (p0, p1) in enumerate(zip(points, points[1:])):
        arrow(slide, f"{name} seg {i}", p0, p1, color=color, weight=weight,
              head=(i == len(points) - 2), dashed=dashed)


def new_slide(deck):
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(WHITE)
    return slide


def mini_individual(slide, name, left, top, width, height, task_label):
    form(slide, name + " card", left, top, width, height, GRAY_LIGHT, GRAY_BORDER, weight=1.3)
    label(slide, name + " tag", left + 0.04, top + 0.04, width - 0.08, 0.40,
          f"z = {task_label}", size_pt=20, ink=ORANGE_DARK, bold=True)
    # Two tiny symbolic trees
    for idx, cx in enumerate((left + width * 0.30, left + width * 0.70)):
        ry = top + 0.56
        ly = top + height - 0.24
        arrow(slide, f"{name} eL{idx}", (cx, ry), (cx - 0.22, ly), GRAY, 1.3, head=False)
        arrow(slide, f"{name} eR{idx}", (cx, ry), (cx + 0.22, ly), GRAY, 1.3, head=False)
        form(slide, f"{name} r{idx}", cx - 0.11, ry - 0.11, 0.22, 0.22, BLUE_LIGHT, BLUE,
             kind=MSO_AUTO_SHAPE_TYPE.OVAL, weight=1.2)
        form(slide, f"{name} lL{idx}", cx - 0.32, ly - 0.09, 0.20, 0.18, ORANGE_LIGHT, ORANGE, weight=1.1)
        form(slide, f"{name} lR{idx}", cx + 0.12, ly - 0.09, 0.20, 0.18, WHITE, GRAY, weight=1.1)


def draw_fig1(deck):
    """Slide 1: Single-column MPSLGP overall framework (2x2 + 2x2 layout)."""
    slide = new_slide(deck)

    lx, lw = 0.68, 4.52
    rx, rw = 5.82, 4.58

    # Top stage banner
    block(slide, "PSLGP badge", lx, 0.16, 1.66, 0.54, "PSLGP",
          BLUE_LIGHT, BLUE, BLUE_DARK, size_pt=23, bold=True)
    label(slide, "PSLGP title", lx + 1.78, 0.16, 3.60, 0.54, "Within-task learning",
          size_pt=23, ink=INK, bold=True, align=PP_ALIGN.LEFT)
    label(slide, "Color key", 5.90, 0.16, 4.50, 0.54, "Blue: PSLGP   Orange: MPSLGP",
          size_pt=20, ink=GRAY_DARK, align=PP_ALIGN.RIGHT)

    # Row 1: Initial population -> Brood preselection
    r1_y, r1_h = 0.82, 2.42
    panel(slide, "InitPop", lx, r1_y, lw, r1_h, "Initial population P_0_", BLUE, size_pt=23)
    mini_individual(slide, "Ind1", lx + 0.24, r1_y + 0.74, 1.88, 1.12, "1")
    mini_individual(slide, "Ind2", lx + lw - 2.12, r1_y + 0.74, 1.88, 1.12, "2")
    label(slide, "InitPop cap", lx + 0.10, r1_y + 1.92, lw - 0.20, 0.44,
          "Shared population (N)", size_pt=21, ink=GRAY_DARK)

    panel(slide, "Preselect", rx, r1_y, rw, r1_h, "Brood preselection", BLUE, size_pt=23)
    label(slide, "Preselect body", rx + 0.10, r1_y + 0.70, rw - 0.20, 0.96,
          "Same-task KNN surrogate\nDuplicate clearing", size_pt=21, ink=INK)
    block(slide, "KeepN", rx + 0.30, r1_y + 1.74, rw - 0.60, 0.56,
          "Keep N individuals", ORANGE_LIGHT, ORANGE, ORANGE_DARK, size_pt=21, bold=True)

    arrow(slide, "Flow0", (lx + lw, r1_y + r1_h / 2), (rx, r1_y + r1_h / 2), BLUE, 2.4)

    # Channel y = 3.24 .. 3.90 for return loop label and vertical arrow
    r2_y, r2_h = 3.92, 1.92
    panel(slide, "Eval", rx, r2_y, rw, r2_h, "Task-local evaluation", BLUE, size_pt=23)
    label(slide, "Eval body", rx + 0.10, r2_y + 0.72, rw - 0.20, 1.08,
          f"Simulate at main {LAMBDA}\nTask-local normalization", size_pt=21, ink=INK, line_spacing=1.18)

    panel(slide, "Scoring", lx, r2_y, lw, r2_h, "Cross-preference scoring", BLUE, size_pt=23)
    label(slide, "Scoring body", lx + 0.10, r2_y + 0.72, lw - 0.20, 1.08,
          "KNN auxiliary estimation\nHV / IGD / GD + diversity", size_pt=21, ink=INK, line_spacing=1.18)

    arrow(slide, "Flow1", (rx + rw * 0.70, r1_y + r1_h), (rx + rw * 0.70, r2_y), BLUE, 2.4)
    arrow(slide, "Flow2", (rx, r2_y + r2_h / 2), (lx + lw, r2_y + r2_h / 2), BLUE, 2.4)

    # Bottom stage banner positioned cleanly to the right of Flow3 (which sits at x = 2.94)
    block(slide, "MPSLGP badge", 3.60, 6.02, 1.86, 0.54, "MPSLGP",
          ORANGE_LIGHT, ORANGE, ORANGE_DARK, size_pt=23, bold=True)
    label(slide, "MPSLGP title", 5.56, 6.02, 4.90, 0.54, "Adaptive transfer & feedback",
          size_pt=23, ink=INK, bold=True, align=PP_ALIGN.LEFT)

    # Row 3: Offspring feedback -> Stop? -> Final heuristic
    r3_y, r3_h = 6.68, 1.92
    panel(slide, "Feedback", lx, r3_y, lw, r3_h, "Offspring feedback", ORANGE, size_pt=23)
    label(slide, "Feedback body", lx + 0.10, r3_y + 0.72, lw - 0.20, 1.10,
          "Survivors vs. local baseline b\nUpdate U_r,d,k_", size_pt=21, ink=INK, line_spacing=1.18)

    arrow(slide, "Flow3", (lx + lw / 2, r2_y + r2_h), (lx + lw / 2, r3_y), ORANGE, 2.4)

    stop_x, stop_w, stop_y, stop_h = 5.76, 1.78, 7.00, 1.24
    stop_cy = stop_y + stop_h / 2
    stop_cx = stop_x + stop_w / 2
    block(slide, "Stop", stop_x, stop_y, stop_w, stop_h, "Stop?",
          GRAY_LIGHT, GRAY, GRAY_DARK, size_pt=22, bold=True, kind=MSO_AUTO_SHAPE_TYPE.DIAMOND)

    arrow(slide, "Flow4", (lx + lw, stop_cy), (stop_x, stop_cy), ORANGE, 2.4)

    out_x, out_w, out_y, out_h = 8.14, 2.26, 6.92, 1.40
    block(slide, "Output", out_x, out_y, out_w, out_h, "Final heuristic\nper task",
          BLUE_LIGHT, BLUE, BLUE_DARK, size_pt=21, bold=True)
    arrow(slide, "FlowYes", (stop_x + stop_w, stop_cy), (out_x, stop_cy), GRAY, 2.2)
    label(slide, "YesLbl", stop_x + stop_w - 0.04, stop_cy - 0.54, 0.72, 0.44,
          "Yes", size_pt=20, ink=GRAY_DARK, bold=True)

    # Row 4: Variation & inheritance <- Regional transfer gate
    r4_y, r4_h = 9.18, 2.02
    panel(slide, "Gate", rx, r4_y, rw, r4_h, "Regional transfer gate", ORANGE, size_pt=23)
    label(slide, "Gate body", rx + 0.10, r4_y + 0.72, rw - 0.20, 1.20,
          f"Region k (next {LAMBDA})\nLocal or donor mating (U_r,d,k_)", size_pt=21, ink=INK, line_spacing=1.18)

    panel(slide, "Variation", lx, r4_y, lw, r4_h, "Variation & inheritance", ORANGE, size_pt=23)
    label(slide, "Variation body", lx + 0.10, r4_y + 0.72, lw - 0.20, 1.20,
          "All-swap crossover & mutation\nNode-contribution inheritance", size_pt=21, ink=INK, line_spacing=1.18)

    # Stop? -> Gate ("No" + rotate instance & lambda)
    arrow(slide, "FlowNo", (stop_cx, stop_y + stop_h), (stop_cx, r4_y), ORANGE, 2.4)
    label(slide, "NoLbl", stop_cx - 0.76, stop_y + stop_h + 0.18, 0.70, 0.46,
          "No", size_pt=20, ink=ORANGE_DARK, bold=True, align=PP_ALIGN.RIGHT)
    label(slide, "RotateLbl", stop_cx + 0.14, stop_y + stop_h + 0.04, 3.60, 0.84,
          f"Next gen: rotate\ninstance & {LAMBDA}", size_pt=20, ink=GRAY_DARK, align=PP_ALIGN.LEFT)

    arrow(slide, "FlowGateVar", (rx, r4_y + r4_h / 2), (lx + lw, r4_y + r4_h / 2), ORANGE, 2.4)

    # Return loop up far-left margin -> channel between Row 1 and Row 2 -> bottom of Brood preselection
    loop_x = 0.24
    chan_y = 3.68
    target_x = rx + rw * 0.28
    route(slide, "NextGenLoop",
          ((lx, r4_y + r4_h / 2), (loop_x, r4_y + r4_h / 2), (loop_x, chan_y),
           (target_x, chan_y), (target_x, r1_y + r1_h)),
          color=ORANGE, weight=2.5)
    label(slide, "LoopLbl", lx, 3.24, 5.40, 0.44,
          f"Next brood (5N),  g {LEFT} g + 1", size_pt=21, ink=ORANGE_DARK, bold=True, align=PP_ALIGN.LEFT)


def draw_small_tree(slide, name, cx, top, state_terms):
    pts = {
        "root": (cx, top),
        "left": (cx - 1.08, top + 0.90),
        "right": (cx + 1.08, top + 0.90),
        "p1": (cx - 1.72, top + 1.82),
        "s1": (cx - 0.52, top + 1.82),
        "p2": (cx + 0.52, top + 1.82),
        "s2": (cx + 1.72, top + 1.82),
    }
    for p, c in (("root", "left"), ("root", "right"), ("left", "p1"), ("left", "s1"), ("right", "p2"), ("right", "s2")):
        arrow(slide, f"{name} e {p} {c}", pts[p], pts[c], GRAY, 1.7, head=False)

    specs = (
        ("root", "+", True, False),
        ("left", MULTIPLY, True, False),
        ("right", MULTIPLY, True, False),
        ("p1", "w_1_", False, True),
        ("s1", state_terms[0], False, False),
        ("p2", "w_2_", False, True),
        ("s2", state_terms[1], False, False),
    )
    for key, text, is_op, is_pref in specs:
        px, py = pts[key]
        if is_op:
            block(slide, f"{name} {key}", px - 0.30, py - 0.30, 0.60, 0.60, text,
                  BLUE_LIGHT, BLUE, BLUE_DARK, size_pt=21, bold=True, kind=MSO_AUTO_SHAPE_TYPE.OVAL)
        elif is_pref:
            block(slide, f"{name} {key}", px - 0.42, py - 0.27, 0.84, 0.54, text,
                  ORANGE_LIGHT, ORANGE, ORANGE_DARK, size_pt=20, bold=True)
        else:
            block(slide, f"{name} {key}", px - 0.46, py - 0.27, 0.92, 0.54, text,
                  GRAY_LIGHT, GRAY, INK, size_pt=20, bold=True)


def draw_fig2(deck):
    """Slide 2: Single-column preference-conditioned individual & deployment."""
    slide = new_slide(deck)

    # Row 1: Preference input + Shop state side-by-side
    r1_y, r1_h = 0.16, 2.22
    panel(slide, "PrefIn", 0.24, r1_y, 4.90, r1_h, "Preference input", ORANGE)
    block(slide, "PillW1", 1.05, r1_y + 0.78, 1.25, 0.56, "w_1_",
          ORANGE_LIGHT, ORANGE, ORANGE_DARK, size_pt=21, bold=True)
    block(slide, "PillW2", 3.08, r1_y + 0.78, 1.25, 0.56, "w_2_",
          ORANGE_LIGHT, ORANGE, ORANGE_DARK, size_pt=21, bold=True)
    label(slide, "PrefEq", 0.34, r1_y + 1.48, 4.70, 0.60,
          f"{LAMBDA} = (w_1_, w_2_),  w_1_ + w_2_ = 1", size_pt=20, ink=INK, bold=True)

    panel(slide, "ShopIn", 5.46, r1_y, 4.90, r1_h, "Shop state s (task t)", BLUE)
    chips = ("NIQ", "WIQ", "PT", "SL")
    for idx, ch in enumerate(chips):
        block(slide, f"Chip{ch}", 5.66 + idx * 1.15, r1_y + 0.80, 1.02, 0.56, ch,
              GRAY_LIGHT, GRAY, INK, size_pt=20, bold=True)
    label(slide, "ShopNote", 5.56, r1_y + 1.48, 4.70, 0.60,
          "Queue, workload, time & slack", size_pt=19, ink=GRAY_DARK)

    # Arrows down to Individual x
    r2_y, r2_h = 2.74, 4.54
    arrow(slide, "PrefToInd", (2.69, r1_y + r1_h), (2.69, r2_y), ORANGE, 2.3)
    arrow(slide, "ShopToInd", (7.91, r1_y + r1_h), (7.91, r2_y), BLUE, 2.3)

    # Row 2: Individual x (full width)
    form(slide, "IndPanel", 0.24, r2_y, 10.12, r2_h, WHITE, BLUE_MID, weight=1.7)
    form(slide, "IndHdr", 0.32, r2_y + 0.08, 9.96, 0.60, BLUE_LIGHT, None)
    label(slide, "IndHdrTxt", 0.44, r2_y + 0.09, 6.75, 0.58,
          f"Individual x:  h(s, {LAMBDA}) = (r^seq^, r^route^)",
          size_pt=21, ink=BLUE_DARK, bold=True, align=PP_ALIGN.LEFT)
    block(slide, "TaskTag", 7.45, r2_y + 0.12, 2.72, 0.52, "Task label: z = t",
          ORANGE_LIGHT, ORANGE, ORANGE_DARK, size_pt=20, bold=True)

    # Two trees side-by-side
    label(slide, "SeqTitle", 0.40, r2_y + 0.76, 4.70, 0.44, "Sequencing rule r^seq^",
          size_pt=21, ink=INK, bold=True)
    draw_small_tree(slide, "SeqTree", 2.75, r2_y + 1.54, ("PT", "SL"))
    label(slide, "SeqExpr", 0.40, r2_y + 3.68, 4.70, 0.42,
          f"w_1_ {MULTIPLY} PT + w_2_ {MULTIPLY} SL", size_pt=20, ink=GRAY_DARK)

    # Subtle vertical divider
    arrow(slide, "TreeDiv", (5.30, r2_y + 0.82), (5.30, r2_y + 4.02), GRAY_BORDER, 1.2, head=False, dashed=True)

    label(slide, "RouteTitle", 5.50, r2_y + 0.76, 4.70, 0.44, "Routing rule r^route^",
          size_pt=21, ink=INK, bold=True)
    draw_small_tree(slide, "RouteTree", 7.85, r2_y + 1.54, ("WIQ", "PT"))
    label(slide, "RouteExpr", 5.50, r2_y + 3.68, 4.70, 0.42,
          f"w_1_ {MULTIPLY} WIQ + w_2_ {MULTIPLY} PT", size_pt=20, ink=GRAY_DARK)

    label(slide, "TreeLegend", 0.36, r2_y + 4.08, 9.88, 0.42,
          f"Functions: + {MINUS} {MULTIPLY} / min max   |   Blue: ops   Gray: state   Orange: weights",
          size_pt=18, ink=GRAY_DARK)

    # Arrow down to Deployment
    r3_y, r3_h = 7.64, 3.22
    arrow(slide, "IndToDep", (5.30, r2_y + r2_h), (5.30, r3_y), BLUE, 2.3)

    # Row 3: Deployment (full width)
    panel(slide, "Deploy", 0.24, r3_y, 10.12, r3_h, "Deployment (task t): fixed tree pair, varying preferences", BLUE)

    # Left: three preference vectors
    prefs = (
        (f"{LAMBDA}_1_ = (0.8, 0.2)", "P_1_"),
        (f"{LAMBDA}_2_ = (0.5, 0.5)", "P_2_"),
        (f"{LAMBDA}_3_ = (0.2, 0.8)", "P_3_"),
    )
    for idx, (ptxt, _) in enumerate(prefs):
        py = r3_y + 0.82 + idx * 0.76
        block(slide, f"DepPref{idx}", 0.54, py, 3.45, 0.58, ptxt,
              ORANGE_LIGHT, ORANGE, ORANGE_DARK, size_pt=20, bold=True)

    arrow(slide, "DepFlow", (4.12, r3_y + 1.88), (5.38, r3_y + 1.88), BLUE, 2.5)
    label(slide, "DepFlowTop", 4.02, r3_y + 1.38, 1.46, 0.44, "Priorities",
          size_pt=20, ink=GRAY_DARK)
    label(slide, "DepFlowBot", 4.02, r3_y + 1.94, 1.46, 0.44, "schedule",
          size_pt=20, ink=GRAY_DARK)

    # Right: Pareto front mini-plot
    ax_l, ax_r = 6.72, 10.02
    ax_t, ax_b = r3_y + 0.86, r3_y + 2.66
    arrow(slide, "AxisY", (ax_l, ax_b), (ax_l, ax_t), INK, 1.9, head=True)
    arrow(slide, "AxisX", (ax_l, ax_b), (ax_r, ax_b), INK, 1.9, head=True)
    label(slide, "AxisXLab", ax_l + 0.65, ax_b + 0.04, 2.20, 0.44, "Obj. 1", size_pt=21, ink=INK, bold=True)
    label(slide, "AxisYLab", ax_l - 1.24, (ax_t + ax_b) / 2 - 0.24, 1.18, 0.48, "Obj. 2",
          size_pt=21, ink=INK, bold=True, align=PP_ALIGN.RIGHT)

    p_coords = ((7.32, r3_y + 1.24, "P_1_"), (8.24, r3_y + 1.86, "P_2_"), (9.32, r3_y + 2.28, "P_3_"))
    arrow(slide, "PFseg1", p_coords[0][:2], p_coords[1][:2], BLUE, 2.1, head=False)
    arrow(slide, "PFseg2", p_coords[1][:2], p_coords[2][:2], BLUE, 2.1, head=False)
    for idx, (px, py, plab) in enumerate(p_coords):
        form(slide, f"PFpt{idx}", px - 0.12, py - 0.12, 0.24, 0.24, ORANGE, ORANGE_DARK,
             kind=MSO_AUTO_SHAPE_TYPE.OVAL, weight=1.4)
        label(slide, f"PFlab{idx}", px + 0.14, py - 0.34, 0.72, 0.42, plab,
              size_pt=20, ink=INK, bold=True, align=PP_ALIGN.LEFT)
    label(slide, "PFtitle", 7.95, r3_y + 0.82, 2.15, 0.44, "Pareto front",
          size_pt=21, ink=BLUE_DARK, bold=True)


def draw_fig3(deck):
    """Slide 3: Single-column preference-region-aware transfer (a / b+c / 2x2 d)."""
    slide = new_slide(deck)

    # Panel (a): Preference region
    a_y, a_h = 0.16, 2.22
    form(slide, "PanelA", 0.24, a_y, 10.12, a_h, WHITE, GRAY_BORDER, weight=1.6)
    label(slide, "PanelATitle", 0.42, a_y + 0.10, 4.40, 0.50, "(a) Preference region",
          size_pt=22, ink=INK, bold=True, align=PP_ALIGN.LEFT)
    label(slide, "PanelAEx", 5.00, a_y + 0.10, 5.18, 0.50, f"w_1_ = 0.70 {RIGHT} k = 3",
          size_pt=21, ink=PURPLE, bold=True, align=PP_ALIGN.RIGHT)

    cell_w = 1.88
    for k in range(5):
        cx = 0.48 + k * (cell_w + 0.06)
        hi = (k == 3)
        block(slide, f"RegCell{k}", cx, a_y + 0.72, cell_w, 0.68, f"k = {k}",
              PURPLE_LIGHT if hi else GRAY_LIGHT,
              PURPLE if hi else GRAY_BORDER,
              PURPLE if hi else GRAY_DARK,
              size_pt=21, bold=hi, weight=2.4 if hi else 1.4)

    label(slide, "PrefDir", 0.42, a_y + 1.54, 4.65, 0.52,
          f"Obj. 2  {LEFT}  w_1_  {RIGHT}  Obj. 1", size_pt=20, ink=GRAY_DARK, align=PP_ALIGN.LEFT)
    label(slide, "PrefCmp", 5.05, a_y + 1.54, 5.12, 0.52,
          "Compare U_r0,d,k_ vs. U_0_", size_pt=20, ink=INK, bold=True, align=PP_ALIGN.RIGHT)

    # Panels (b) and (c): side-by-side
    bc_y, bc_h = 2.60, 3.84
    for idx, (px, title, cond, cross_strong) in enumerate((
        (0.24, "(b) More cross-task mating", "k = 3:  U_1,2,3_ > U_0_", True),
        (5.48, "(c) More same-task mating", "k = 1:  U_1,2,1_ < U_0_", False),
    )):
        pw = 4.88
        form(slide, f"PanelBC{idx}", px, bc_y, pw, bc_h, WHITE,
             ORANGE_MID if cross_strong else BLUE_MID, weight=1.7)
        label(slide, f"BCTitle{idx}", px + 0.10, bc_y + 0.08, pw - 0.20, 0.48,
              title, size_pt=21, ink=ORANGE_DARK if cross_strong else BLUE_DARK, bold=True)
        label(slide, f"BCCond{idx}", px + 0.10, bc_y + 0.56, pw - 0.20, 0.44,
              cond, size_pt=20, ink=INK, bold=True)

        # Two overlapping ellipses S1 and S2
        e_y, e_w, e_h = bc_y + 1.12, 2.55, 1.58
        form(slide, f"S1_{idx}", px + 0.30, e_y, e_w, e_h, BLUE_LIGHT, BLUE,
             kind=MSO_AUTO_SHAPE_TYPE.OVAL, weight=1.8, alpha=0.55)
        form(slide, f"S2_{idx}", px + pw - 0.30 - e_w, e_y, e_w, e_h, ORANGE_LIGHT, ORANGE,
             kind=MSO_AUTO_SHAPE_TYPE.OVAL, weight=1.8, alpha=0.55)
        label(slide, f"S1Lab{idx}", px + 0.42, e_y + 0.48, 1.40, 0.52, "Task 1\nS_1_",
              size_pt=19, ink=BLUE_DARK, bold=True)
        label(slide, f"S2Lab{idx}", px + pw - 1.82, e_y + 0.48, 1.40, 0.52, "Task 2\nS_2_",
              size_pt=19, ink=ORANGE_DARK, bold=True)
        label(slide, f"Overlap{idx}", px + pw / 2 - 0.65, e_y + 0.56, 1.30, 0.48,
              f"S_1_{INTERSECT}S_2_", size_pt=18, ink=INK, bold=True)

        # Child box at bottom of panel
        ch_x, ch_y, ch_w, ch_h = px + 1.16, bc_y + 3.12, 2.56, 0.56
        block(slide, f"Child{idx}", ch_x, ch_y, ch_w, ch_h, "Child (task 1)",
              BLUE_LIGHT, BLUE, BLUE_DARK, size_pt=20, bold=True)

        # Local arrow (left) & Donor arrow (right)
        arrow(slide, f"LocArr{idx}", (px + 1.38, e_y + e_h - 0.06), (ch_x + 0.64, ch_y),
              color=BLUE, weight=3.2 if not cross_strong else 1.5, dashed=cross_strong)
        arrow(slide, f"DonArr{idx}", (px + pw - 1.38, e_y + e_h - 0.06), (ch_x + ch_w - 0.64, ch_y),
              color=ORANGE, weight=3.2 if cross_strong else 1.5, dashed=not cross_strong)

    # Panel (d): Offspring-based utility update (clean 2x2 grid)
    d_y, d_h = 6.66, 4.46
    form(slide, "PanelD", 0.24, d_y, 10.12, d_h, WHITE, ORANGE_MID, weight=1.7)
    label(slide, "PanelDTitle", 0.42, d_y + 0.10, 9.76, 0.50,
          "(d) Offspring-based utility update", size_pt=22, ink=INK, bold=True, align=PP_ALIGN.LEFT)

    sw, sh = 4.46, 1.44
    slx, srx = 0.50, 5.64
    sty, sby = d_y + 0.72, d_y + 2.44

    # Step 1 -> Step 2 -> Step 3 -> Step 4
    panel(slide, "Step1", slx, sty, sw, sh, "1. All-swap crossover", BLUE, size_pt=20)
    label(slide, "Step1B", slx + 0.10, sty + 0.68, sw - 0.20, 0.68,
          "Subtree crossover + tree swap", size_pt=19, ink=INK)

    panel(slide, "Step2", srx, sty, sw, sh, "2. Task inheritance", ORANGE, size_pt=20)
    label(slide, "Step2B", srx + 0.10, sty + 0.68, sw - 0.20, 0.68,
          f"Node contribution {RIGHT} r; tag ID", size_pt=19, ink=INK)

    panel(slide, "Step3", srx, sby, sw, sh, "3. Local evaluation", BLUE, size_pt=20)
    label(slide, "Step3B", srx + 0.10, sby + 0.68, sw - 0.20, 0.68,
          "Preselect & sim.; baseline b", size_pt=19, ink=INK)

    panel(slide, "Step4", slx, sby, sw, sh, "4. Utility feedback", ORANGE, size_pt=20)
    label(slide, "Step4B", slx + 0.10, sby + 0.68, sw - 0.20, 0.68,
          f"Gain & survival {RIGHT} update U_r,d,k_", size_pt=19, ink=INK)

    arrow(slide, "D12", (slx + sw, sty + sh / 2), (srx, sty + sh / 2), ORANGE, 2.3)
    arrow(slide, "D23", (srx + sw / 2, sty + sh), (srx + sw / 2, sby), BLUE, 2.3)
    arrow(slide, "D34", (srx, sby + sh / 2), (slx + sw, sby + sh / 2), ORANGE, 2.3)

    label(slide, "Dfoot", 0.42, d_y + 3.94, 9.76, 0.46,
          f"Updated U_r,d,k_ adjusts the transfer gate for the next generation",
          size_pt=19, ink=ORANGE_DARK, bold=True)


def build():
    deck = Presentation()
    deck.slide_width = Inches(SLIDE_W)
    deck.slide_height = Inches(SLIDE_H)
    draw_fig1(deck)
    draw_fig2(deck)
    draw_fig3(deck)
    deck.save(OUTPUT)
    print(f"Saved {OUTPUT} ({len(deck.slides)} slides, {SLIDE_W} x {SLIDE_H} in)")


if __name__ == "__main__":
    build()
