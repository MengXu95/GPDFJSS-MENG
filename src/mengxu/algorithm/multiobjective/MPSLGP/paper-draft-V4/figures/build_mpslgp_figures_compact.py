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
OUTPUT = ROOT / "MPSLGP_Editable_Figures_Compact.pptx"
SLIDE_W = 24.0   # 1728 pt
SLIDE_H = 13.2   # 950.4 pt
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
        paragraph.line_spacing = 1.06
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
         source=None, target=None, source_site=3, target_site=1):
    item = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,
                                     Inches(start[0]), Inches(start[1]),
                                     Inches(end[0]), Inches(end[1]))
    item.name = name
    item.line.color.rgb = rgb(ink)
    item.line.width = Pt(width)
    if dashed:
        item.line.dash_style = MSO_LINE_DASH_STYLE.DASH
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


def route(slide, name, points, ink=INK, width=2.4, dashed=False, arrow=True):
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


def individual(slide, name, left, top, width=2.16, height=1.42, task="1"):
    members = [form(slide, name + " border", left, top, width, height, WHITE, BLUE)]
    members.append(label(slide, name + " task index", left + 0.06, top + 0.02,
                         width - 0.12, 0.48, f"z = {task}", ORANGE_DARK))
    tree_width = (width - 0.26) / 2
    members.append(miniature_tree(slide, name + " sequencing", left + 0.08,
                                  top + 0.50, tree_width, height - 0.56))
    members.append(miniature_tree(slide, name + " routing", left + width / 2 + 0.05,
                                  top + 0.50, tree_width, height - 0.56))
    return group(slide, name, members)


def machine(slide, name, left, top, caption, width=1.24, height=0.72, accent=BLUE):
    members = [form(slide, name + " body", left, top, width, height,
                    BLUE_LIGHT if accent == BLUE else GRAY_LIGHT, accent,
                    MSO_AUTO_SHAPE_TYPE.RECTANGLE)]
    members.append(form(slide, name + " base", left - 0.06,
                        top + height, width + 0.12, 0.10,
                        accent, None, MSO_AUTO_SHAPE_TYPE.RECTANGLE))
    members.append(label(slide, name + " name", left, top, width, height, caption, accent))
    return group(slide, name, members)


def frontier(slide, name, left, top, width, height):
    origin = (left + 0.34, top + height - 0.56)
    line(slide, name + " objective 1 axis", origin, (left + width - 0.14, origin[1]), GRAY_DARK, 2.0)
    line(slide, name + " objective 2 axis", origin, (origin[0], top + 0.08), GRAY_DARK, 2.0)
    label(slide, name + " objective 1 label", left + width - 1.65,
          origin[1] + 0.04, 1.55, 0.54, "Obj. 1", GRAY_DARK, align=PP_ALIGN.RIGHT)
    label(slide, name + " objective 2 label", origin[0] + 0.14, top + 0.02,
          1.55, 0.54, "Obj. 2", GRAY_DARK, align=PP_ALIGN.LEFT)
    coordinates = []
    for index in range(37):
        fraction = index / 36
        point_x = origin[0] + 0.40 + fraction * (width - 1.04)
        point_y = top + 0.66 + (1 - (1 - fraction) ** 2.4) * (height - 1.52)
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
        circle(slide, name + f" outcome {count}", (px, py), 0.13, ink)
        if count == 1:
            dx, dy = 0.14, -0.34
        elif count == 2:
            dx, dy = 0.12, -0.42
        else:
            dx, dy = -0.10, -0.56
        label(slide, name + f" outcome label {count}", px + dx, py + dy,
              0.80, 0.54, f"P_{count}_", ink)


def new_slide(deck):
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(WHITE)
    return slide


def stage(slide, name, top, badge, title, accent=BLUE):
    block(slide, name + " badge", 0.28, top, 2.20, 0.62, badge,
          BLUE_LIGHT if accent == BLUE else ORANGE_LIGHT, accent,
          BLUE_DARK if accent == BLUE else ORANGE_DARK, True)
    label(slide, name + " heading", 2.66, top, 12.2, 0.62,
          title, INK, True, PP_ALIGN.LEFT)


def draw_framework(deck):
    """Slide 1: Clean high-level MPSLGP overview (details deferred to Figs. 2-3)."""
    slide = new_slide(deck)
    stage(slide, "PSLGP stage", 0.24, "PSLGP", "Within-task learning")
    label(slide, "Color key", 15.60, 0.24, 8.12, 0.62,
          "Blue: PSLGP   Orange: MPSLGP", GRAY_DARK, align=PP_ALIGN.RIGHT)

    # 4 clean top cards across 23.44 in (0.28 .. 23.72), 3 gaps of 0.36
    x1, w1 = 0.28, 5.26
    x2, w2 = 5.90, 5.56
    x3, w3 = 11.82, 5.72
    x4, w4 = 17.90, 5.82
    top_y, top_h = 1.00, 3.82

    initial = panel(slide, "Population", x1, top_y, w1, top_h, "Initial population P_0_")
    preselection = panel(slide, "Preselection", x2, top_y, w2, top_h, "Brood preselection")
    evaluation = panel(slide, "Evaluation", x3, top_y, w3, top_h, "Task-local evaluation")
    quality = panel(slide, "Cross-preference quality", x4, top_y, w4, top_h, "Cross-preference scoring")

    # Card 1: concise visual + 1 line
    individual(slide, "Init ind 1", x1 + 0.38, 2.08, 2.12, 1.42, "1")
    individual(slide, "Init ind 2", x1 + w1 - 2.50, 2.08, 2.12, 1.42, "2")
    label(slide, "Pop caption", x1 + 0.16, 3.86, w1 - 0.32, 0.72,
          "Shared population (N)", GRAY_DARK)

    # Card 2: concise text only
    label(slide, "Preselection body", x2 + 0.20, 2.08, w2 - 0.40, 1.16,
          "Same-task KNN surrogate\nDuplicate clearing")
    block(slide, "Balanced retention", x2 + 0.36, 3.60, w2 - 0.72, 0.90,
          f"Keep N {MINUS} E + E elites", ORANGE_LIGHT, ORANGE, ORANGE_DARK)

    # Card 3: concise text only
    label(slide, "Evaluation body", x3 + 0.20, 2.16, w3 - 0.40, 2.16,
          f"Simulate at main {LAMBDA}\n\nTask-local normalisation", INK)

    # Card 4: concise text only
    label(slide, "Quality body", x4 + 0.20, 2.16, w4 - 0.40, 2.16,
          f"Auxiliary {LAMBDA} via KNN\n\nHV / IGD / GD + diversity", INK)

    for index, (src, dst) in enumerate(((initial, preselection), (preselection, evaluation), (evaluation, quality))):
        line(slide, f"Learning flow {index}", (0, 0), (0, 0), source=src, target=dst)

    # Bottom row: MPSLGP adaptive transfer
    stage(slide, "Transfer stage", 5.74, "MPSLGP", "Adaptive transfer & feedback", ORANGE)
    bot_y, bot_h = 6.50, 4.18

    variation = panel(slide, "Variation", x1, bot_y, w1, bot_h, "Variation & inheritance", ORANGE)
    gate = panel(slide, "Regional gate", x2, bot_y, w2, bot_h, "Regional transfer gate", ORANGE)
    feedback = panel(slide, "Actual-child feedback", x4, bot_y, w4, bot_h, "Offspring feedback", ORANGE)

    line(slide, "Quality into feedback", (0, 0), (0, 0), ORANGE, 2.6,
         source=quality, target=feedback, source_site=2, target_site=0)

    # Variation body (minimal)
    label(slide, "Variation body", x1 + 0.18, 7.66, w1 - 0.36, 2.74,
          "All-swap crossover\n\nNode-share inheritance\n\n+ Mutation, copy, elites")

    # Regional gate body (minimal)
    label(slide, "Gate body", x2 + 0.18, 7.66, w2 - 0.36, 2.74,
          f"Region k (next {LAMBDA})\n\nLocal or donor mating\n\nGuided by U(r,d,k)")

    line(slide, "Gate into variation", (0, 0), (0, 0), ORANGE, 2.6,
         source=gate, target=variation, source_site=1, target_site=3)

    # Feedback body (minimal)
    label(slide, "Feedback body", x4 + 0.18, 7.66, w4 - 0.36, 2.74,
          "Compare survivors vs.\nlocal baseline b\n\nUpdate U(r,d,k)")

    # Stop diamond and output
    mid_cx = x3 + w3 / 2
    stop_y, stop_h, stop_w = 7.66, 1.94, 3.24
    block(slide, "Termination", mid_cx - stop_w / 2, stop_y, stop_w, stop_h,
          "Stop?", GRAY_LIGHT, GRAY, GRAY_DARK, True,
          kind=MSO_AUTO_SHAPE_TYPE.DIAMOND)
    stop_cy = stop_y + stop_h / 2
    line(slide, "Feedback into stop check", (x4, stop_cy), (mid_cx + stop_w / 2, stop_cy), ORANGE, 2.6)
    line(slide, "No stop into gate", (mid_cx - stop_w / 2, stop_cy), (x2 + w2, stop_cy), ORANGE, 2.6)
    label(slide, "No branch", x2 + w2 + 0.16, stop_cy - 0.62, 0.96, 0.52, "No", ORANGE_DARK)
    label(slide, "Instance rotation", x3 + 0.08, 6.50, w3 - 0.16, 1.02,
          f"Next gen: rotate\ninstance & {LAMBDA}", GRAY_DARK)
    block(slide, "Deployment goal", x3 + 0.22, 10.38, w3 - 0.44, 1.02,
          "Final heuristic per task", BLUE_LIGHT, BLUE, BLUE_DARK, True)
    line(slide, "Stop into output", (mid_cx, stop_y + stop_h), (mid_cx, 10.38), GRAY, 2.2)
    label(slide, "Yes branch", mid_cx + 0.16, stop_y + stop_h + 0.14, 1.08, 0.52,
          "Yes", GRAY_DARK, align=PP_ALIGN.LEFT)

    # Next-generation return loop
    route(slide, "Next-generation loop",
          ((x1, 8.60), (0.08, 8.60), (0.08, 5.42), (x2 + w2 / 2, 5.42), (x2 + w2 / 2, top_y + top_h)),
          ORANGE, 2.8)
    label(slide, "Generation loop label", 0.52, 4.86, 7.60, 0.52,
          f"Next brood (5N),  g {LEFT} g + 1", ORANGE_DARK, align=PP_ALIGN.LEFT)


def expression_tree(slide, name, center, top, state_terminals):
    # Compact spacing with comfortable 28pt Comic Sans MS circles
    points = {
        "root": (center, top),
        "left": (center - 1.12, top + 1.32),
        "right": (center + 1.12, top + 1.32),
        "preference1": (center - 1.82, top + 2.70),
        "state1": (center - 0.60, top + 2.70),
        "preference2": (center + 0.60, top + 2.70),
        "state2": (center + 1.82, top + 2.70),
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
        radius = 0.48 if is_preference or is_state else 0.42
        node = circle(slide, name + " node " + key, points[key], radius, fill, stroke)
        nodes[key] = node
        members.append(node)
        members.append(label(slide, name + " label " + key,
                             points[key][0] - radius * 1.14,
                             points[key][1] - 0.34,
                             radius * 2.28, 0.68, content,
                             ORANGE_DARK if is_preference else GRAY_DARK if is_state else BLUE_DARK))
    for edge, parent, child in edges:
        edge.begin_connect(nodes[parent], 2)
        edge.end_connect(nodes[child], 0)
    return group(slide, name, members)


def draw_representation(deck):
    """Slide 2 (Paper Fig. 2): Tight, compact individual representation with minimal whitespace."""
    slide = new_slide(deck)
    lx, lw = 0.28, 5.44
    cx, cw = 6.46, 11.16
    rx, rw = 18.24, 5.48
    top_y, total_h = 0.24, 10.92  # ends at 11.16

    panel(slide, "Preference input", lx, top_y, lw, 4.18, "Preference input")
    panel(slide, "State input", lx, 4.64, lw, 5.34, "Shop state (task t)")
    panel(slide, "Genotype", cx, top_y, cw, total_h, "Individual x")
    panel(slide, "Deployment", rx, top_y, rw, total_h, "Deployment (task t)")

    # Preference input (tight)
    origin = (lx + 0.98, 3.68)
    line(slide, "Preference w1 axis", origin, (lx + 3.16, 3.68), GRAY, 2.0)
    line(slide, "Preference w2 axis", origin, (origin[0], 1.42), GRAY, 2.0)
    line(slide, "Preference simplex", (origin[0], 1.72), (lx + 2.90, 3.68), BLUE_MID, 2.5, False)
    for index, (fraction, ink) in enumerate(((0.80, BLUE), (0.50, GRAY), (0.20, ORANGE)), 1):
        px = origin[0] + 1.92 * fraction
        py = 1.72 + 1.96 * fraction
        circle(slide, f"Preference point {index}", (px, py), 0.115, ink)
        label(slide, f"Preference symbol {index}", px + 0.08, py - 0.48,
              0.90, 0.52, f"{LAMBDA}_{index}_", ink)
    label(slide, "w1 label", lx + 2.40, 3.74, 0.88, 0.54, "w_1_", GRAY_DARK)
    label(slide, "w2 label", lx + 0.16, 1.38, 0.78, 0.54, "w_2_", GRAY_DARK)
    label(slide, "Preference vector", lx + 3.06, 1.56, 2.30, 1.54,
          f"{LAMBDA} = (w_1_,w_2_)\nw_1_ + w_2_ = 1")

    # State input (tight)
    for index in range(3):
        mx = lx + 0.36 + 1.66 * index
        machine(slide, f"Machine {index + 1}", mx, 5.82,
                f"M{index + 1}", 1.24, 0.72, GRAY if index == 1 else BLUE)
        for q in range(index + 1):
            form(slide, f"Machine {index} queue {q}", mx + 0.08,
                 6.76 + q * 0.22, 1.08, 0.15,
                 ORANGE_LIGHT if index == 2 else BLUE_LIGHT,
                 ORANGE_MID if index == 2 else BLUE_MID,
                 MSO_AUTO_SHAPE_TYPE.RECTANGLE, weight=1.1)
    label(slide, "State extraction", lx + 0.20, 7.84, lw - 0.40, 0.56, "State features s")
    for index, feature in enumerate(("NIQ", "WIQ", "PT", "SL")):
        block(slide, "Terminal " + feature, lx + 0.18 + 1.28 * index, 8.66, 1.20, 0.84,
              feature, GRAY_LIGHT, GRAY, GRAY_DARK)
    block(slide, "Function set", lx, 10.18, lw, 0.98,
          f"Functions: + {MINUS} {MULTIPLY} / min max")

    # Center: Individual x (tight, minimal vertical gaps)
    block(slide, "Task metadata", cx + 0.36, 1.24, cw - 0.72, 0.82,
          "Task label: z = t", ORANGE_LIGHT, ORANGE, ORANGE_DARK, True)
    label(slide, "Conditioned mapping", cx + 0.36, 2.18, cw - 0.72, 0.60,
          f"h(s, {LAMBDA}) = (r^seq^, r^route^)", BLUE_DARK, True)
    form(slide, "Inherited PSLGP representation", cx + 0.32, 2.88, cw - 0.64, 5.94,
         None, BLUE_MID, dashed=True)
    expression_tree(slide, "Sequencing GP tree", cx + 2.86, 3.60, ("PT", "SL"))
    expression_tree(slide, "Routing GP tree", cx + cw - 2.86, 3.60, ("WIQ", "PT"))
    label(slide, "Sequencing tree role", cx + 0.56, 7.98, 4.60, 0.62, "Sequencing rule", BLUE_DARK, True)
    label(slide, "Routing tree role", cx + cw - 5.16, 7.98, 4.60, 0.62, "Routing rule", BLUE_DARK, True)
    label(slide, "Sequencing expression", cx + 0.38, 9.04, 5.04, 0.62,
          f"w_1_ {MULTIPLY} PT + w_2_ {MULTIPLY} SL", GRAY_DARK)
    label(slide, "Routing expression", cx + cw - 5.42, 9.04, 5.04, 0.62,
          f"w_1_ {MULTIPLY} WIQ + w_2_ {MULTIPLY} PT", GRAY_DARK)
    label(slide, "Tree symbol key", cx + 0.24, 10.12, cw - 0.48, 0.62,
          "Blue: functions   Gray: state   Orange: weights", GRAY_DARK)

    # Right: Deployment (tight)
    label(slide, "Deployment fixed objects", rx + 0.22, 1.24, rw - 0.44, 0.58,
          "Fixed tree pair", BLUE_DARK, True)
    preferences = (("(0.8, 0.2)", BLUE_LIGHT, BLUE, BLUE_DARK),
                   ("(0.5, 0.5)", GRAY_LIGHT, GRAY, GRAY_DARK),
                   ("(0.2, 0.8)", ORANGE_LIGHT, ORANGE, ORANGE_DARK))
    for index, (weights, fill, stroke, ink) in enumerate(preferences, 1):
        block(slide, f"Deployment preference {index}", rx + 0.38, 1.96 + (index - 1) * 0.94,
              rw - 0.76, 0.78, f"{LAMBDA}_{index}_ = {weights}", fill, stroke, ink)
    label(slide, "Output priorities", rx + 0.20, 4.86, rw - 0.40, 0.58,
          f"Priorities {RIGHT} schedule")
    line(slide, "Schedule yields outcomes", (rx + rw / 2, 5.50), (rx + rw / 2, 6.02), GRAY, 2.4)
    frontier(slide, "Induced Pareto approximation", rx + 0.26, 6.14, rw - 0.52, 4.00)
    label(slide, "Pareto goal", rx + 0.22, 10.28, rw - 0.44, 0.58,
          "Trade-off front", GRAY_DARK)

    # Connectors
    line(slide, "Preference into two trees", (lx + lw, 2.40), (cx, 2.40), BLUE, 2.8)
    label(slide, "Preference edge", lx + lw + 0.04, 1.74, 0.66, 0.56,
          LAMBDA, ORANGE_DARK)
    line(slide, "State into two trees", (lx + lw, 7.30), (cx, 7.30), BLUE, 2.8)
    label(slide, "State edge", lx + lw + 0.06, 6.66, 0.62, 0.54, "s", BLUE_DARK)
    line(slide, "Same heuristic into deployment", (cx + cw, 5.84), (rx, 5.84), BLUE, 2.8)
    line(slide, "Task annotation", (cx + cw - 0.36, 1.65), (rx, 1.65), ORANGE, 2.2, True, True)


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
    assert len(deck.slides) == 2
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
        for index in range(1, 3):
            root = etree.fromstring(archive.read(f"ppt/slides/slide{index}.xml"))
            arrow_count += len(root.xpath('//a:tailEnd[@type="triangle"]', namespaces=namespace))
        assert arrow_count >= 16
        assert not any(name.startswith("ppt/media/") for name in archive.namelist())
        print(f"arrowheads={arrow_count}; embedded_media=0")


def main():
    deck = Presentation()
    deck.slide_width = Inches(SLIDE_W)
    deck.slide_height = Inches(SLIDE_H)
    deck.core_properties.title = "MPSLGP: Compact 3-Figure Editable Deck"
    deck.core_properties.subject = "Compact framework, individual representation, and regional transfer in Comic Sans MS 28pt"
    deck.core_properties.author = "MPSLGP Research"
    draw_framework(deck)
    draw_representation(deck)
    remove_effects(deck)
    deck.save(OUTPUT)
    validate(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
