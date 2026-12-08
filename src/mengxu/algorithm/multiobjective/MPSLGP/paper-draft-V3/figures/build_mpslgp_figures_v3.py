from pathlib import Path
from zipfile import ZipFile

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE, MSO_CONNECTOR, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "MPSLGP_Editable_Figures.pptx"
SLIDE_W = 25.0   # 1800 pt (compact widescreen canvas matching Slide 4)
SLIDE_H = 14.5   # 1044 pt
FONT = "Comic Sans MS"
FONT_PT = 28

INK = "111827"
BLUE = "2563EB"
BLUE_DARK = "1D4ED8"
BLUE_LIGHT = "DBEAFE"
BLUE_MID = "93C5FD"
ORANGE = "F97316"
ORANGE_DARK = "C2410C"
ORANGE_LIGHT = "FFEDD5"
ORANGE_MID = "FDBA74"
GRAY = "64748B"
GRAY_DARK = "334155"
GRAY_LIGHT = "F3F4F6"
GRAY_MID = "B4C7E7"
WHITE = "FFFFFF"

LAMBDA = "\u03bb"
MULTIPLY = "\u00d7"
RIGHT = "\u2192"
LEFT = "\u2190"
MINUS = "\u2212"
ETA = "\u03b7"
THETA = "\u03b8"
GE = "\u2265"
LE = "\u2264"
NE = "\u2260"


def rgb(value):
    return RGBColor.from_string(value)


def add_rich_runs(paragraph, text, ink=INK, bold=False):
    """Render inline ^sup^ and _sub_ segments in Comic Sans MS 28pt."""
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
                run.font.size = Pt(FONT_PT)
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
        run.font.size = Pt(FONT_PT)
        run.font.bold = bold
        run.font.color.rgb = rgb(ink)
        idx = end


def label(slide, name, left, top, width, height, content,
          ink=INK, bold=False, align=PP_ALIGN.CENTER):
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
        paragraph.line_spacing = 1.05
        paragraph.space_before = paragraph.space_after = Pt(0)
        add_rich_runs(paragraph, text_line, ink, bold)
    return item


def form(slide, name, left, top, width, height, fill=WHITE, stroke=BLUE_MID,
         kind=MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, dashed=False, weight=1.7):
    item = slide.shapes.add_shape(kind, Inches(left), Inches(top), Inches(width), Inches(height))
    item.name = name
    if kind == MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE:
        item.adjustments[0] = 0.05
    if fill is None:
        item.fill.background()
    else:
        item.fill.solid()
        item.fill.fore_color.rgb = rgb(fill)
    if stroke is None:
        item.line.fill.background()
    else:
        item.line.color.rgb = rgb(stroke)
        item.line.width = Pt(weight)
        if dashed:
            item.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    return item


def block(slide, name, left, top, width, height, content, fill=BLUE_LIGHT,
          stroke=BLUE, ink=BLUE_DARK, bold=False,
          kind=MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE):
    item = form(slide, name, left, top, width, height, fill, stroke, kind)
    label(slide, name + " text", left + 0.05, top + 0.02,
          width - 0.10, height - 0.04, content, ink, bold)
    return item


def panel(slide, name, left, top, width, height, title, accent=BLUE):
    pale = BLUE_LIGHT if accent == BLUE else ORANGE_LIGHT
    dark = BLUE_DARK if accent == BLUE else ORANGE_DARK
    stroke = BLUE_MID if accent == BLUE else ORANGE_MID
    item = form(slide, name, left, top, width, height, WHITE, stroke)
    block(slide, name + " header", left + 0.12, top + 0.12,
          width - 0.24, 0.78, title, pale, accent, dark, True)
    return item


def line(slide, name, start, end, ink=INK, width=2.2, arrow=True, dashed=False,
         source=None, target=None, source_site=3, target_site=1, both_arrows=False):
    item = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,
                                     Inches(start[0]), Inches(start[1]),
                                     Inches(end[0]), Inches(end[1]))
    item.name = name
    item.line.color.rgb = rgb(ink)
    item.line.width = Pt(width)
    if dashed:
        item.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    if both_arrows:
        head = OxmlElement("a:headEnd")
        head.set("type", "triangle")
        head.set("w", "med")
        head.set("len", "med")
        item._element.spPr.get_or_add_ln().append(head)
    if arrow:
        tip = OxmlElement("a:tailEnd")
        tip.set("type", "triangle")
        tip.set("w", "med")
        tip.set("len", "med")
        item._element.spPr.get_or_add_ln().append(tip)
    if source is not None:
        item.begin_connect(source, source_site)
    if target is not None:
        item.end_connect(target, target_site)
    return item


def route(slide, name, points, ink=INK, width=2.3, dashed=False, arrow=True):
    return [line(slide, name + f" segment {index}", start, end, ink, width,
                 arrow and index == len(points) - 2, dashed)
            for index, (start, end) in enumerate(zip(points, points[1:]))]


def circle(slide, name, center, radius, fill, stroke=None, weight=1.7):
    return form(slide, name, center[0] - radius, center[1] - radius,
                radius * 2, radius * 2, fill, stroke, MSO_AUTO_SHAPE_TYPE.OVAL, weight=weight)


def group(slide, name, members):
    item = slide.shapes.add_group_shape(members)
    item.name = name
    return item


def miniature_tree(slide, name, left, top, width=0.92, height=0.86, accent=BLUE):
    r_root = min(0.22, width * 0.23, height * 0.24)
    r_leaf = min(0.20, width * 0.21, height * 0.22)
    inset_x = max(r_leaf + 0.02, width * 0.21)
    root = (left + width / 2, top + r_root + 0.02)
    leaves = ((left + inset_x, top + height - r_leaf - 0.02),
              (left + width - inset_x, top + height - r_leaf - 0.02))
    members = [line(slide, name + f" edge {index}", root, leaf, GRAY, 1.5, False)
               for index, leaf in enumerate(leaves)]
    members.append(circle(slide, name + " root", root, r_root,
                          BLUE_LIGHT if accent == BLUE else ORANGE_LIGHT, accent))
    members.append(circle(slide, name + " state terminal", leaves[0], r_leaf,
                          GRAY_MID if accent == BLUE else ORANGE_MID, accent))
    members.append(circle(slide, name + " preference terminal", leaves[1], r_leaf,
                          ORANGE_MID, ORANGE))
    return group(slide, name, members)


def individual(slide, name, left, top, width=2.24, height=1.50, task="1"):
    members = [form(slide, name + " border", left, top, width, height, WHITE, BLUE)]
    members.append(label(slide, name + " task index", left + 0.08, top + 0.03,
                         width - 0.16, 0.50, f"z = {task}", ORANGE_DARK))
    tree_width = (width - 0.30) / 2
    members.append(miniature_tree(slide, name + " sequencing", left + 0.10,
                                  top + 0.54, tree_width, height - 0.62))
    members.append(miniature_tree(slide, name + " routing", left + width / 2 + 0.05,
                                  top + 0.54, tree_width, height - 0.62))
    return group(slide, name, members)


def machine(slide, name, left, top, caption, width=1.18, height=0.72, accent=BLUE):
    members = [form(slide, name + " body", left, top, width, height,
                    BLUE_LIGHT if accent == BLUE else GRAY_LIGHT, accent,
                    MSO_AUTO_SHAPE_TYPE.RECTANGLE)]
    members.append(form(slide, name + " base", left - 0.07,
                        top + height, width + 0.14, 0.10,
                        accent, None, MSO_AUTO_SHAPE_TYPE.RECTANGLE))
    members.append(label(slide, name + " name", left, top, width, height, caption, accent))
    return group(slide, name, members)


def utilities(slide, name, left, top, cell=0.82, donor_heading=False):
    if donor_heading:
        label(slide, name + " donor heading", left - 0.10, top - 1.06,
              cell * 3 + 0.20, 0.52, "Donor d", GRAY)
    for column in range(3):
        label(slide, name + f" column {column}", left + column * cell,
              top - 0.54, cell, 0.50, str(column + 1), GRAY_DARK)
    for row in range(3):
        label(slide, name + f" row {row}", left - 0.52, top + row * cell,
              0.48, cell, str(row + 1), GRAY_DARK)
        for column in range(3):
            active = row == 0 and column != row
            fill = GRAY_LIGHT if row == column else ORANGE_LIGHT if active else BLUE_LIGHT
            stroke = ORANGE if active else GRAY
            form(slide, name + f" cell {row} {column}", left + column * cell,
                 top + row * cell, cell, cell, fill, stroke, MSO_AUTO_SHAPE_TYPE.RECTANGLE)
            value = MINUS if row == column else f"U_{row + 1}{column + 1}_"
            label(slide, name + f" cell label {row} {column}", left + column * cell,
                  top + row * cell, cell, cell, value,
                  ORANGE_DARK if active else GRAY_DARK)


def frontier(slide, name, left, top, width, height, compact=False):
    origin = (left + 0.36, top + height - 0.58)
    line(slide, name + " objective 1 axis", origin, (left + width - 0.16, origin[1]), GRAY_DARK, 2.0)
    line(slide, name + " objective 2 axis", origin, (origin[0], top + 0.10), GRAY_DARK, 2.0)
    label(slide, name + " objective 1 label", left + width - 1.65,
          origin[1] + 0.04, 1.55, 0.54, "Obj. 1", GRAY_DARK, align=PP_ALIGN.RIGHT)
    label(slide, name + " objective 2 label", origin[0] + 0.14, top + 0.02,
          1.55, 0.54, "Obj. 2", GRAY_DARK, align=PP_ALIGN.LEFT)
    coordinates = []
    for index in range(37):
        fraction = index / 36
        point_x = origin[0] + 0.42 + fraction * (width - 1.10)
        point_y = top + 0.72 + (1 - (1 - fraction) ** 2.4) * (height - 1.64)
        coordinates.append((point_x, point_y))
    builder = slide.shapes.build_freeform(Inches(coordinates[0][0]), Inches(coordinates[0][1]))
    builder.add_line_segments([(Inches(px), Inches(py))
                               for px, py in coordinates[1:]], close=False)
    curve = builder.convert_to_shape()
    curve.name = name + " editable schematic frontier"
    curve.fill.background()
    curve.line.color.rgb = rgb(GRAY_DARK)
    curve.line.width = Pt(2.8)
    for count, (index, ink) in enumerate(((5, BLUE), (17, GRAY), (29, ORANGE)), 1):
        px, py = coordinates[index]
        circle(slide, name + f" outcome {count}", (px, py), 0.11 if compact else 0.14, ink)
        if count == 1:
            dx, dy = 0.14, -0.34
        elif count == 2:
            dx, dy = 0.12, -0.42
        else:
            dx, dy = -0.10, -0.58
        label(slide, name + f" outcome label {count}", px + dx, py + dy,
              0.80, 0.54, f"P_{count}_", ink)


def new_slide(deck):
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(WHITE)
    return slide


def stage(slide, name, top, badge, title, accent=BLUE):
    block(slide, name + " badge", 0.28, top, 2.20, 0.64, badge,
          BLUE_LIGHT if accent == BLUE else ORANGE_LIGHT, accent,
          BLUE_DARK if accent == BLUE else ORANGE_DARK, True)
    label(slide, name + " heading", 2.66, top, 12.2, 0.64,
          title, INK, True, PP_ALIGN.LEFT)


def draw_framework(deck):
    slide = new_slide(deck)
    stage(slide, "PSLGP stage", 0.22, "PSLGP", "Within-task learning")
    label(slide, "Color key", 16.50, 0.22, 8.22, 0.64,
          "Blue: PSLGP   Orange: MPSLGP", GRAY_DARK, align=PP_ALIGN.RIGHT)

    x1, w1 = 0.28, 5.20
    x2, w2 = 5.82, 5.60
    x3, w3 = 11.76, 6.02
    x4, w4 = 18.12, 6.60
    top_y, top_h = 0.96, 5.56

    initial = panel(slide, "Population", x1, top_y, w1, top_h, "Initial population P_0_")
    preselection = panel(slide, "Preselection", x2, top_y, w2, top_h, "Brood preselection")
    evaluation = panel(slide, "Evaluation", x3, top_y, w3, top_h, "Task-local evaluation")
    quality = panel(slide, "Cross-preference quality", x4, top_y, w4, top_h, "Cross-preference scoring")

    label(slide, "Population description", x1 + 0.16, 1.96, w1 - 0.32, 0.56,
          "Shared population (N)")
    for row in range(2):
        for col in range(2):
            individual(slide, f"Candidate {row} {col}",
                       x1 + 0.28 + 2.38 * col, 2.62 + 1.62 * row,
                       2.22, 1.50, task=str((row * 2 + col) % 3 + 1))
    label(slide, "Initial values", x1 + 0.14, 5.86, w1 - 0.28, 0.54,
          "g = 0,  U(r,d,k) = 0", GRAY)

    label(slide, "Preselection conditions", x2 + 0.16, 1.98, w2 - 0.32, 0.56,
          "Brood pool (5N, g > 0)")
    for index in range(10):
        circle(slide, f"Brood point {index}", (x2 + 0.64 + 0.48 * index, 2.86),
               0.125, ORANGE if index in (2, 7) else BLUE_MID, BLUE)
    line(slide, "Brood into surrogate", (x2 + w2 / 2, 3.04), (x2 + w2 / 2, 3.44), GRAY)
    block(slide, "Same-task KNN", x2 + 0.50, 3.44, w2 - 1.00, 0.80, "Same-task KNN")
    label(slide, "Preselection clearing", x2 + 0.16, 4.44, w2 - 0.32, 0.56,
          "Duplicate clearing")
    block(slide, "Balanced retention", x2 + 0.28, 5.28, w2 - 0.56, 0.90,
          f"Keep N {MINUS} E + E elites", ORANGE_LIGHT, ORANGE, ORANGE_DARK)

    block(slide, "Main preference", x3 + 0.36, 1.96, w3 - 0.72, 0.74,
          f"Main preference {LAMBDA}")
    for index in range(3):
        ry = 2.94 + index * 0.94
        block(slide, f"Task {index + 1}", x3 + 0.26, ry, 1.82, 0.68,
              f"Task {index + 1}", GRAY_LIGHT, GRAY, GRAY_DARK)
        machine(slide, f"Simulator {index}", x3 + 2.34, ry + 0.02, "sim", 1.12, 0.58)
        line(slide, f"Simulator output {index}", (x3 + 3.56, ry + 0.34), (x3 + 4.10, ry + 0.34), GRAY)
        label(slide, f"Observed objectives {index}", x3 + 4.12, ry + 0.04,
              1.74, 0.60, "(F_1_, F_2_)")
    label(slide, "Task reference scales", x3 + 0.16, 5.82, w3 - 0.32, 0.56,
          "Task-local normalisation", ORANGE_DARK)

    label(slide, "Auxiliary preferences", x4 + 0.16, 1.96, w4 - 0.32, 0.56,
          "Auxiliary preferences (KNN)")
    miniature_tree(slide, "Fixed seq tree", x4 + 0.28, 2.96, 0.92, 0.96)
    miniature_tree(slide, "Fixed route tree", x4 + 1.32, 2.96, 0.92, 0.96)
    label(slide, "One heuristic", x4 + 0.28, 4.02, 1.96, 0.56, "one h", BLUE_DARK)
    line(slide, "Heuristic quality", (x4 + 2.32, 3.48), (x4 + 2.84, 3.48), BLUE)
    frontier(slide, "Preference response", x4 + 2.90, 2.66, 3.46, 2.62, True)
    label(slide, "Aggregated quality", x4 + 0.16, 5.74, w4 - 0.32, 0.60,
          "HV / IGD / GD + diversity")

    for index, (src, dst) in enumerate(((initial, preselection), (preselection, evaluation), (evaluation, quality))):
        line(slide, f"Learning flow {index}", (0, 0), (0, 0), source=src, target=dst)

    stage(slide, "Transfer stage", 7.34, "MPSLGP", "Adaptive transfer & feedback", ORANGE)
    bot_y, bot_h = 8.10, 6.12

    variation = panel(slide, "Variation", x1, bot_y, w1, bot_h, "Variation & inheritance", ORANGE)
    gate = panel(slide, "Regional gate", x2, bot_y, w2, bot_h, "Regional transfer gate", ORANGE)
    feedback = panel(slide, "Actual-child feedback", x4, bot_y, w4, bot_h, "Offspring feedback", ORANGE)

    line(slide, "Quality into feedback", (0, 0), (0, 0), ORANGE, 2.6,
         source=quality, target=feedback, source_site=2, target_site=0)

    label(slide, "Variation operator", x1 + 0.16, 9.22, w1 - 0.32, 0.58,
          "All-swap crossover", INK, True)
    miniature_tree(slide, "Primary tree", x1 + 0.56, 10.12, 1.26, 1.06)
    miniature_tree(slide, "Donor tree", x1 + w1 - 1.82, 10.12, 1.26, 1.06, ORANGE)
    line(slide, "Subtree transfer", (x1 + 1.98, 10.65), (x1 + w1 - 1.98, 10.65),
         ORANGE, 2.8, True, False, both_arrows=True)
    label(slide, "Inheritance and events", x1 + 0.16, 11.66, w1 - 0.32, 0.58,
          "Node-share inheritance", ORANGE_DARK)
    label(slide, "Brood composition", x1 + 0.16, 12.88, w1 - 0.32, 0.58,
          "+ Mutation, copy, elites")

    label(slide, "Regional choice", x2 + 0.16, 9.16, w2 - 0.32, 0.56,
          f"Region k (next {LAMBDA})")
    utilities(slide, "Utility matrix", x2 + 0.72, 10.42, 0.76)
    label(slide, "Regional utilities", x2 + 3.14, 10.22, 2.28, 1.12,
          "U(r,d,k)\nper region", ORANGE_DARK)
    block(slide, "Local option", x2 + 3.20, 11.74, 2.16, 0.74,
          "Local (U_0_)", GRAY_LIGHT, GRAY, GRAY_DARK)
    label(slide, "Gate output", x2 + 0.16, 13.26, w2 - 0.32, 0.56,
          "Local or donor task")

    line(slide, "Gate into variation", (0, 0), (0, 0), ORANGE, 2.6,
         source=gate, target=variation, source_site=1, target_site=3)

    label(slide, "Credit timing", x4 + 0.16, 9.22, w4 - 0.32, 0.56,
          "Survivors s of n")
    block(slide, "Matched local baseline", x4 + 0.34, 10.12, w4 - 0.68, 1.28,
          "Matched local baseline b\n(same task & generation)")
    label(slide, "Reward evidence", x4 + 0.16, 11.86, w4 - 0.32, 0.58,
          f"Gain + survival {MINUS} penalty", ORANGE_DARK)
    label(slide, "Utility feedback", x4 + 0.16, 13.06, w4 - 0.32, 0.58,
          "Update U(r,d,k)")

    mid_cx = x3 + w3 / 2
    stop_y, stop_h, stop_w = 9.72, 2.20, 3.60
    block(slide, "Termination", mid_cx - stop_w / 2, stop_y, stop_w, stop_h,
          "Stop?", GRAY_LIGHT, GRAY, GRAY_DARK, True,
          kind=MSO_AUTO_SHAPE_TYPE.DIAMOND)
    stop_cy = stop_y + stop_h / 2
    line(slide, "Feedback into stop check", (x4, stop_cy), (mid_cx + stop_w / 2, stop_cy), ORANGE, 2.6)
    line(slide, "No stop into gate", (mid_cx - stop_w / 2, stop_cy), (x2 + w2, stop_cy), ORANGE, 2.6)
    label(slide, "No branch", x2 + w2 + 0.18, stop_cy - 0.64, 1.00, 0.52, "No", ORANGE_DARK)
    label(slide, "Instance rotation", x3 + 0.08, 8.38, w3 - 0.16, 0.96,
          f"Next gen: rotate\ninstance & {LAMBDA}", GRAY_DARK)
    block(slide, "Deployment goal", x3 + 0.24, 12.96, w3 - 0.48, 1.12,
          "Final heuristic per task", BLUE_LIGHT, BLUE, BLUE_DARK, True)
    line(slide, "Stop into output", (mid_cx, stop_y + stop_h), (mid_cx, 12.96), GRAY, 2.2)
    label(slide, "Yes branch", mid_cx + 0.16, stop_y + stop_h + 0.12, 1.10, 0.54, "Yes", GRAY_DARK, align=PP_ALIGN.LEFT)

    route(slide, "Next-generation loop",
          ((x1, 11.16), (0.08, 11.16), (0.08, 7.06), (x2 + w2 / 2, 7.06), (x2 + w2 / 2, top_y + top_h)),
          ORANGE, 2.8)
    label(slide, "Generation loop label", 0.55, 6.50, 7.60, 0.54,
          f"Next brood (5N),  g {LEFT} g + 1", ORANGE_DARK, align=PP_ALIGN.LEFT)


def draw_transfer(deck):
    slide = new_slide(deck)
    col_y, col_h = 0.28, 12.86
    x1, w1 = 0.28, 7.42
    x2, w2 = 8.16, 7.72
    x3, w3 = 16.34, 8.38

    context = panel(slide, "Context", x1, col_y, w1, col_h, "1  Select context")
    controller = panel(slide, "Controller", x2, col_y, w2, col_h, "2  Gate, mate & inherit", ORANGE)
    feedback = panel(slide, "Credit", x3, col_y, w3, col_h, "3  Offspring feedback", ORANGE)

    individual(slide, "Primary heuristic", x1 + 0.46, 1.48, 2.52, 1.72, "r_0_")
    label(slide, "Primary source", x1 + 3.16, 1.72, 4.00, 1.24,
          "Primary parent\n(task r_0_)")
    label(slide, "Next preference context", x1 + 0.26, 3.82, w1 - 0.52, 0.60,
          f"Next {LAMBDA} {RIGHT} region k")
    cell_w = 1.26
    rx0 = x1 + (w1 - 5 * cell_w) / 2
    for index in range(5):
        active = index == 3
        block(slide, f"Region {index}", rx0 + cell_w * index, 4.64, cell_w, 0.80,
              str(index), ORANGE_MID if active else BLUE_LIGHT,
              ORANGE if active else BLUE_MID,
              ORANGE_DARK if active else BLUE_DARK, True,
              kind=MSO_AUTO_SHAPE_TYPE.RECTANGLE)
    label(slide, "Region order left", rx0 - 0.10, 5.52, 1.85, 0.54, "Obj. 2", GRAY, align=PP_ALIGN.LEFT)
    label(slide, "Region order mid", x1 + w1 / 2 - 1.15, 5.52, 2.30, 0.54, "k = 0..4", GRAY)
    label(slide, "Region order right", rx0 + 5 * cell_w - 1.75, 5.52, 1.85, 0.54, "Obj. 1", GRAY, align=PP_ALIGN.RIGHT)

    label(slide, "Selected utility context", x1 + 0.26, 6.76, w1 - 0.52, 0.60,
          "Region-k utilities U(r_0_,d,k)", ORANGE_DARK)
    utilities(slide, "Directed utilities", x1 + 1.02, 8.70, 0.86, True)
    label(slide, "Matrix meanings", x1 + 3.92, 8.86, 3.24, 1.66,
          "Row: receiver r\nCol: donor d", GRAY_DARK, align=PP_ALIGN.LEFT)
    label(slide, "Asymmetry", x1 + 0.26, 12.14, w1 - 0.52, 0.58,
          f"Directed: U(r,d,k) {NE} U(d,r,k)", GRAY)

    block(slide, "Gating rule", x2 + 0.30, 1.48, w2 - 0.60, 2.10,
          "Budgeted softmax gate\n"
          "Compare U(r_0_,d,k) vs. local U_0_\n"
          f"Total transfer prob. {LE} B",
          ORANGE_LIGHT, ORANGE, ORANGE_DARK)
    sub_w = 3.38
    bx_left = x2 + 0.30
    bx_right = x2 + w2 - 0.30 - sub_w
    block(slide, "Local mating", bx_left, 4.42, sub_w, 1.32,
          "Local mating\n(same task r_0_)")
    block(slide, "Transfer mating", bx_right, 4.42, sub_w, 1.32,
          "Cross-task\n(donor d)", ORANGE_LIGHT, ORANGE, ORANGE_DARK)
    route(slide, "Choose local source",
          ((x2 + 0.30, 2.66), (x2 + 0.14, 2.66), (x2 + 0.14, 4.02),
           (bx_left + sub_w / 2, 4.02), (bx_left + sub_w / 2, 4.42)), BLUE)
    route(slide, "Choose donor source",
          ((x2 + w2 - 0.30, 2.66), (x2 + w2 - 0.14, 2.66), (x2 + w2 - 0.14, 4.02),
           (bx_right + sub_w / 2, 4.02), (bx_right + sub_w / 2, 4.42)), ORANGE)
    c_mid = x2 + w2 / 2
    route(slide, "Local into crossover",
          ((bx_left + sub_w / 2, 5.74), (bx_left + sub_w / 2, 6.24),
           (c_mid, 6.24), (c_mid, 7.50)), BLUE)
    route(slide, "Donor into crossover",
          ((bx_right + sub_w / 2, 5.74), (bx_right + sub_w / 2, 6.24),
           (c_mid, 6.24)), ORANGE, arrow=False)
    label(slide, "Crossover operation", x2 + 0.30, 6.32, 3.20, 1.06,
          "All-swap\ncrossover", INK, True)
    miniature_tree(slide, "Primary contributor", x2 + 0.72, 7.62, 1.32, 1.12)
    miniature_tree(slide, "Donor contributor", x2 + w2 - 2.04, 7.62, 1.32, 1.12, ORANGE)
    block(slide, "Crossover child", c_mid - 1.02, 7.50, 2.04, 1.32, "child")
    line(slide, "Primary genetic contribution", (x2 + 2.18, 8.16), (c_mid - 1.02, 8.16), BLUE)
    line(slide, "Donor genetic contribution", (x2 + w2 - 2.18, 8.16), (c_mid + 1.02, 8.16), ORANGE)

    block(slide, "Inheritance decision", x2 + 0.30, 9.52, w2 - 0.60, 2.14,
          "Node-share inheritance\n"
          f"Donor share {GE} {THETA} {RIGHT} task d\n"
          f"Otherwise {RIGHT} keep task r_0_",
          ORANGE_LIGHT, ORANGE, ORANGE_DARK)
    label(slide, "Credit follows task", x2 + 0.26, 12.14, w2 - 0.52, 0.58,
          "Final task sets receiver r", GRAY)

    label(slide, "Transfer event criterion", x3 + 0.28, 1.48, w3 - 0.56, 0.60,
          "Tag cross-task children")
    for index in range(3):
        block(slide, f"Event {index + 1}", x3 + 0.78 + 2.40 * index, 2.34, 2.02, 0.78,
              f"ID {index + 1}", ORANGE_LIGHT if index < 2 else GRAY_LIGHT,
              ORANGE if index < 2 else GRAY, ORANGE_DARK if index < 2 else GRAY_DARK)
    label(slide, "Generated and survived cohorts", x3 + 0.28, 3.56, w3 - 0.56, 0.60,
          f"Preselect & simulate (n {RIGHT} s)")
    half_w = 3.74
    block(slide, "Non-transfer baseline", x3 + 0.30, 4.54, half_w, 1.60,
          "Local baseline b\nsame task & gen.")
    block(slide, "Real offspring score", x3 + w3 - 0.30 - half_w, 4.54, half_w, 1.60,
          "Survivor score f\nmain preference", ORANGE_LIGHT, ORANGE, ORANGE_DARK)
    block(slide, "Feedback summary", x3 + 0.30, 6.74, w3 - 0.60, 2.52,
          "Batch feedback score C:\n"
          "+ Gain over b & survival (s / n)\n"
          f"{MINUS} Penalty for lost or worse",
          GRAY_LIGHT, GRAY_MID, GRAY_DARK)
    line(slide, "Feedback into update", (x3 + w3 / 2, 9.26), (x3 + w3 / 2, 10.02), ORANGE, 2.6)
    block(slide, "Updated utility", x3 + 0.30, 10.02, w3 - 0.60, 1.32,
          f"U(r,d,k) {LEFT} (1 {MINUS} {ETA}) U(r,d,k) + {ETA} C",
          ORANGE_LIGHT, ORANGE, ORANGE_DARK)
    label(slide, "Credit once", x3 + 0.28, 12.14, w3 - 0.56, 0.58,
          "Counted once; no extra simulation", GRAY)

    line(slide, "Context into controller", (0, 0), (0, 0), ORANGE, 2.6,
         source=context, target=controller)
    line(slide, "Controller into outcomes", (0, 0), (0, 0), ORANGE, 2.6,
         source=controller, target=feedback)
    route(slide, "Utility feedback",
          ((x3 + w3 / 2, col_y + col_h), (x3 + w3 / 2, 13.78),
           (x1 + w1 / 2, 13.78), (x1 + w1 / 2, col_y + col_h)),
          ORANGE, 2.8)
    label(slide, "Utility update route", 6.50, 13.86, 12.00, 0.56,
          "Update U(r,d,k) for next cycle", ORANGE_DARK)


def expression_tree(slide, name, center, top, state_terminals):
    points = {
        "root": (center, top),
        "left": (center - 1.18, top + 1.48),
        "right": (center + 1.18, top + 1.48),
        "preference1": (center - 1.92, top + 3.04),
        "state1": (center - 0.64, top + 3.04),
        "preference2": (center + 0.64, top + 3.04),
        "state2": (center + 1.92, top + 3.04),
    }
    pairs = (("root", "left"), ("root", "right"), ("left", "preference1"),
             ("left", "state1"), ("right", "preference2"), ("right", "state2"))
    members = []
    edges = []
    for parent, child in pairs:
        edge = line(slide, name + " edge " + parent + " " + child,
                    points[parent], points[child], GRAY, 1.9, False)
        edges.append((edge, parent, child))
        members.append(edge)
    nodes = {}
    labels = (("root", "+"), ("left", MULTIPLY), ("right", MULTIPLY),
              ("preference1", "w_1_"), ("state1", state_terminals[0]),
              ("preference2", "w_2_"), ("state2", state_terminals[1]))
    for key, content in labels:
        is_preference = key.startswith("preference")
        is_state = key.startswith("state")
        fill = ORANGE_MID if is_preference else GRAY_LIGHT if is_state else BLUE_LIGHT
        stroke = ORANGE if is_preference else GRAY if is_state else BLUE
        radius = 0.50 if is_preference or is_state else 0.44
        node = circle(slide, name + " node " + key, points[key], radius, fill, stroke)
        nodes[key] = node
        members.append(node)
        members.append(label(slide, name + " label " + key,
                             points[key][0] - radius * 1.12,
                             points[key][1] - 0.34,
                             radius * 2.24, 0.68, content,
                             ORANGE_DARK if is_preference else GRAY_DARK if is_state else BLUE_DARK))
    for edge, parent, child in edges:
        edge.begin_connect(nodes[parent], 2)
        edge.end_connect(nodes[child], 0)
    return group(slide, name, members)


def draw_representation(deck):
    slide = new_slide(deck)
    lx, lw = 0.28, 5.64
    cx, cw = 6.72, 11.76
    rx, rw = 19.08, 5.64

    panel(slide, "Preference input", lx, 0.32, lw, 5.02, "Preference input")
    panel(slide, "State input", lx, 5.62, lw, 7.12, "Shop state (task t)")
    panel(slide, "Genotype", cx, 0.32, cw, 13.88, "Individual x")
    panel(slide, "Deployment", rx, 0.32, rw, 13.88, "Deployment (task t)")

    origin = (lx + 1.06, 4.46)
    line(slide, "Preference w1 axis", origin, (lx + 3.44, 4.46), GRAY, 2.0)
    line(slide, "Preference w2 axis", origin, (origin[0], 1.78), GRAY, 2.0)
    line(slide, "Preference simplex", (origin[0], 2.12), (lx + 3.16, 4.46), BLUE_MID, 2.5, False)
    for index, (fraction, ink) in enumerate(((0.80, BLUE), (0.50, GRAY), (0.20, ORANGE)), 1):
        px = origin[0] + 2.10 * fraction
        py = 2.12 + 2.34 * fraction
        circle(slide, f"Preference point {index}", (px, py), 0.12, ink)
        label(slide, f"Preference symbol {index}", px + 0.10, py - 0.52,
              0.92, 0.54, f"{LAMBDA}_{index}_", ink)
    label(slide, "w1 label", lx + 2.66, 4.54, 0.90, 0.56, "w_1_", GRAY_DARK)
    label(slide, "w2 label", lx + 0.22, 1.72, 0.80, 0.56, "w_2_", GRAY_DARK)
    label(slide, "Preference vector", lx + 3.30, 1.90, 2.26, 1.66,
          f"{LAMBDA} = (w_1_,w_2_)\nw_1_ + w_2_ = 1")

    for index in range(3):
        mx = lx + 0.42 + 1.70 * index
        machine(slide, f"Machine {index + 1}", mx, 7.10,
                f"M{index + 1}", 1.32, 0.78, GRAY if index == 1 else BLUE)
        for q in range(index + 1):
            form(slide, f"Machine {index} queue {q}", mx + 0.10,
                 8.14 + q * 0.25, 1.12, 0.17,
                 ORANGE_LIGHT if index == 2 else BLUE_LIGHT,
                 ORANGE_MID if index == 2 else BLUE_MID,
                 MSO_AUTO_SHAPE_TYPE.RECTANGLE, weight=1.1)
    label(slide, "State extraction", lx + 0.24, 9.72, lw - 0.48, 0.60, "State features s")
    for index, feature in enumerate(("NIQ", "WIQ", "PT", "SL")):
        block(slide, "Terminal " + feature, lx + 0.22 + 1.32 * index, 10.68, 1.24, 0.84,
              feature, GRAY_LIGHT, GRAY, GRAY_DARK)
    block(slide, "Function set", lx, 13.06, lw, 1.14,
          f"Functions: + {MINUS} {MULTIPLY} / min max")

    block(slide, "Task metadata", cx + 0.46, 1.48, cw - 0.92, 0.94,
          "Task label: z = t", ORANGE_LIGHT, ORANGE, ORANGE_DARK, True)
    label(slide, "Conditioned mapping", cx + 0.46, 2.74, cw - 0.92, 0.66,
          f"h(s, {LAMBDA}) = (r^seq^, r^route^)", BLUE_DARK, True)
    form(slide, "Inherited PSLGP representation", cx + 0.38, 3.62, cw - 0.76, 6.72,
         None, BLUE_MID, dashed=True)
    expression_tree(slide, "Sequencing GP tree", cx + 3.06, 4.56, ("PT", "SL"))
    expression_tree(slide, "Routing GP tree", cx + cw - 3.06, 4.56, ("WIQ", "PT"))
    label(slide, "Sequencing tree role", cx + 0.62, 9.26, 4.88, 0.66, "Sequencing rule", BLUE_DARK, True)
    label(slide, "Routing tree role", cx + cw - 5.50, 9.26, 4.88, 0.66, "Routing rule", BLUE_DARK, True)
    label(slide, "Sequencing expression", cx + 0.48, 10.76, 5.20, 0.66,
          f"w_1_ {MULTIPLY} PT + w_2_ {MULTIPLY} SL", GRAY_DARK)
    label(slide, "Routing expression", cx + cw - 5.68, 10.76, 5.20, 0.66,
          f"w_1_ {MULTIPLY} WIQ + w_2_ {MULTIPLY} PT", GRAY_DARK)
    label(slide, "Tree symbol key", cx + 0.26, 12.92, cw - 0.52, 0.66,
          "Blue: functions   Gray: state   Orange: weights", GRAY_DARK)

    label(slide, "Deployment fixed objects", rx + 0.24, 1.56, rw - 0.48, 0.66,
          "Fixed tree pair", BLUE_DARK, True)
    preferences = (("(0.8, 0.2)", BLUE_LIGHT, BLUE, BLUE_DARK),
                   ("(0.5, 0.5)", GRAY_LIGHT, GRAY, GRAY_DARK),
                   ("(0.2, 0.8)", ORANGE_LIGHT, ORANGE, ORANGE_DARK))
    for index, (weights, fill, stroke, ink) in enumerate(preferences, 1):
        block(slide, f"Deployment preference {index}", rx + 0.46, 2.58 + (index - 1) * 1.12,
              rw - 0.92, 0.84, f"{LAMBDA}_{index}_ = {weights}", fill, stroke, ink)
    label(slide, "Output priorities", rx + 0.24, 6.24, rw - 0.48, 0.64,
          f"Priorities {RIGHT} schedule")
    line(slide, "Schedule yields outcomes", (rx + rw / 2, 7.06), (rx + rw / 2, 7.82), GRAY, 2.4)
    frontier(slide, "Induced Pareto approximation", rx + 0.30, 8.06, rw - 0.60, 4.62)
    label(slide, "Pareto goal", rx + 0.24, 13.06, rw - 0.48, 0.64,
          "Trade-off front", GRAY_DARK)

    line(slide, "Preference into two trees", (lx + lw, 2.94), (cx, 2.94), BLUE, 2.8)
    label(slide, "Preference edge", lx + lw - 0.08, 2.26, 0.96, 0.58,
          "w_1_,w_2_", ORANGE_DARK)
    line(slide, "State into two trees", (lx + lw, 9.20), (cx, 9.20), BLUE, 2.8)
    label(slide, "State edge", lx + lw + 0.08, 8.54, 0.66, 0.56, "s", BLUE_DARK)
    line(slide, "Same heuristic into deployment", (cx + cw, 7.26), (rx, 7.26), BLUE, 2.8)
    line(slide, "Task annotation", (cx + cw - 0.46, 1.95), (rx, 1.95), ORANGE, 2.2, True, True)


def visit(shapes):
    for item in shapes:
        yield item
        if item.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from visit(item.shapes)


def remove_effects(deck):
    for slide in deck.slides:
        for item in visit(slide.shapes):
            for effect in item._element.xpath("./p:style/a:effectRef"):
                effect.set("idx", "0")
            properties = getattr(item._element, "spPr", None)
            if properties is not None:
                properties.append(OxmlElement("a:effectLst"))


def validate(path):
    deck = Presentation(path)
    assert len(deck.slides) == 3
    for index, slide in enumerate(deck.slides, 1):
        items = list(visit(slide.shapes))
        assert not any(item.shape_type == MSO_SHAPE_TYPE.PICTURE for item in items)
        for item in items:
            assert item.left >= -2 and item.top >= -2, item.name
            assert item.left + item.width <= deck.slide_width + 2, item.name
            assert item.top + item.height <= deck.slide_height + 2, item.name
            if item.has_text_frame:
                for p in item.text_frame.paragraphs:
                    for r in p.runs:
                        assert r.font.name == FONT, f"{item.name}: {r.font.name}"
                        assert r.font.size == Pt(FONT_PT), f"{item.name}: {r.font.size}"
        print(f"slide{index}: native_objects={len(items)}, font={FONT} {FONT_PT}pt")
    with ZipFile(path) as archive:
        namespace = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
        arrow_count = 0
        for index in range(1, 4):
            root = etree.fromstring(archive.read(f"ppt/slides/slide{index}.xml"))
            arrow_count += len(root.xpath('//a:tailEnd[@type="triangle"]', namespaces=namespace))
        assert arrow_count >= 28
        assert not any(name.startswith("ppt/media/") for name in archive.namelist())
        print(f"arrowheads={arrow_count}; embedded_media=0")


def main():
    deck = Presentation()
    deck.slide_width = Inches(SLIDE_W)
    deck.slide_height = Inches(SLIDE_H)
    deck.core_properties.title = "MPSLGP: Editable Framework, Transfer and Representation"
    deck.core_properties.subject = "Compact scientific figures in Comic Sans MS 28pt"
    deck.core_properties.author = "MPSLGP Research"
    draw_framework(deck)
    draw_transfer(deck)
    draw_representation(deck)
    remove_effects(deck)
    deck.save(OUTPUT)
    validate(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
