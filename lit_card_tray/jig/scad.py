"""
Writes the OpenSCAD source of the spacer from its plan: named parameters first, then the position lists, then the modules.
"""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import models, spacer

_INDENT: str = "    "
_NUMBER_DIGITS: int = 4

_MODULES: str = """// ---- Modules ----
module cylinder_cut(center, diameter, z_start, z_end) {
    translate([center[0], center[1], z_start]) cylinder(d = diameter, h = z_end - z_start, $fn = circle_segments);
}

module box_cut(x_start, x_end, y_start, y_end, z_start, z_end) {
    translate([x_start, y_start, z_start]) cube([x_end - x_start, y_end - y_start, z_end - z_start]);
}

// The block, with a chamfer round its bottom edge.
module body() {
    union() {
        translate([body_x[0], body_y[0], bottom_chamfer])
            cube([body_x[1] - body_x[0], body_y[1] - body_y[0], body_height - bottom_chamfer]);
        hull() {
            translate([body_x[0] + bottom_chamfer, body_y[0] + bottom_chamfer, 0])
                cube([body_x[1] - body_x[0] - 2 * bottom_chamfer, body_y[1] - body_y[0] - 2 * bottom_chamfer, epsilon]);
            translate([body_x[0], body_y[0], bottom_chamfer])
                cube([body_x[1] - body_x[0], body_y[1] - body_y[0], epsilon]);
        }
    }
}

// The pocket for the board under test, with a 45 degree lead-in chamfer on its top edges.
module pocket_cut() {
    box_cut(pocket_x[0], pocket_x[1], pocket_y[0], pocket_y[1], floor_height, body_height + epsilon);
    hull() {
        box_cut(pocket_x[0], pocket_x[1], pocket_y[0], pocket_y[1],
            body_height - pocket_chamfer - epsilon, body_height - pocket_chamfer);
        box_cut(pocket_x[0] - pocket_chamfer, pocket_x[1] + pocket_chamfer,
            pocket_y[0] - pocket_chamfer, pocket_y[1] + pocket_chamfer,
            body_height, body_height + epsilon);
    }
}

// Holes that keep the pogo pins upright, from the underside to the pocket floor and through it.
module guide_holes() {
    for (pin = pins) cylinder_cut(pin, guide_diameter, -epsilon, floor_height + epsilon);
}

// Recesses for the pin flanges and solder fillets in the underside.
module counterbores() {
    for (center = single_counterbores)
        cylinder_cut(center, counterbore_diameter, -epsilon, counterbore_depth);
    for (slot = counterbore_slots)
        for (join = slot[1])
            hull() {
                cylinder_cut(slot[0][join[0]], counterbore_diameter, -epsilon, counterbore_depth);
                cylinder_cut(slot[0][join[1]], counterbore_diameter, -epsilon, counterbore_depth);
            }
}

// Blind heat-set insert holes, each open to one face only: down from the pocket floor or up from the underside.
module insert_holes() {
    for (center = pocket_floor_inserts)
        cylinder_cut(center, insert_diameter, floor_height - insert_depth, floor_height + epsilon);
    for (center = underside_inserts) cylinder_cut(center, insert_diameter, -epsilon, insert_depth);
}

// Room under the parts that stand out of the back of the board under test; the J4 wire slot goes through the whole spacer and out of its front face.
module relief_cuts() {
    for (relief = reliefs)
        box_cut(relief[0], relief[1], relief[2], relief[3], relief[4] > 0 ? relief[4] : -epsilon, body_height + epsilon);
}
"""

_TEXT_MODULE_TEMPLATE: str = """
// Text engraved on the top of the right rim.
module engraving() {
    translate([text_center[0], text_center[1], body_height - text_depth])
        linear_extrude(height = text_depth + epsilon)
            rotate(%s) text(engraved_text, size = text_size, halign = "center", valign = "center");
}
"""


def render_source(plan: models.SpacerPlan, command: str) -> str:
    """The complete OpenSCAD source of the spacer; ``command`` is named in the header as the command that generated it."""
    sections = [
        _header(command),
        _parameters(plan),
        _position_lists(plan),
        _modules(plan),
        _main(plan),
    ]
    return "\n".join(sections) + "\n"


def number(value: float) -> str:
    """A number as written in the source: at most four decimals, no trailing zeros, no negative zero."""
    rounded = round(value, _NUMBER_DIGITS)
    return format(0.0 if rounded == 0.0 else rounded, "g")


def point_text(point: base_models.BoardPoint) -> str:
    """A position as written in the source lists."""
    return f"[{number(point.x)}, {number(point.y)}]"


def text_width(plan: models.SpacerPlan) -> float:
    """Width available for the engraved text on the flat top of the right rim, after the lead-in chamfer and the margins."""
    flat_start = plan.pocket.x_span.end + constants.TEST_JIG_POCKET_CHAMFER
    return plan.body.x_span.end - flat_start - 2 * constants.TEST_JIG_TEXT_MARGIN


def has_text(plan: models.SpacerPlan) -> bool:
    """Whether the engraved text fits on the right rim."""
    return text_width(plan) >= constants.TEST_JIG_TEXT_SIZE


###### PRIVATE ######


def _header(command: str) -> str:
    return f"""// {constants.TEST_JIG_SPACER_NAME}.scad
// GENERATED FILE. Do not edit it; change lit_card_tray/jig/ or the TEST JIG constants and run
//     {command}
//
// Printed spacer of the driver board test jig. It is screwed to the top of the jig PCB (heat-set inserts pressed into its
// underside) and keeps the pogo pins upright; the driver board under test lies back-down in its pocket on the pins and is
// screwed into inserts pressed in from the pocket floor.
//
// Frame: x and y as in the jig PCB, z = 0 on the top face of the jig PCB (the underside of the spacer).
// Print with the underside down. No supports are needed (the counterbores and blind holes are small bridges).
// Settings: 0.2 mm layers, at least 4 perimeters, 40 % infill or more, PETG or PLA."""


def _parameters(plan: models.SpacerPlan) -> str:
    lines = [
        "// ---- Parameters (mm) ----",
        f"body_x = [{number(plan.body.x_span.start)}, {number(plan.body.x_span.end)}];",
        f"body_y = [{number(plan.body.y_span.start)}, {number(plan.body.y_span.end)}];",
        f"body_height = {number(plan.height)};",
        f"floor_height = {number(plan.floor_height)};  // top of the pocket floor, where the back of the board rests",
        f"pocket_x = [{number(plan.pocket.x_span.start)}, {number(plan.pocket.x_span.end)}];",
        f"pocket_y = [{number(plan.pocket.y_span.start)}, {number(plan.pocket.y_span.end)}];  // runs out through the front face",
        f"pocket_chamfer = {number(constants.TEST_JIG_POCKET_CHAMFER)};",
        f"bottom_chamfer = {number(constants.TEST_JIG_BOTTOM_CHAMFER)};",
        f"guide_diameter = {number(constants.TEST_JIG_GUIDE_HOLE_DIAMETER)};",
        f"counterbore_diameter = {number(constants.TEST_JIG_COUNTERBORE_DIAMETER)};",
        f"counterbore_depth = {number(constants.TEST_JIG_COUNTERBORE_DEPTH)};",
        f"insert_diameter = {number(constants.INSERT_HOLE_DIAMETER_VERTICAL)};",
        f"insert_depth = {number(constants.TEST_JIG_INSERT_HOLE_DEPTH)};",
        f"circle_segments = {constants.TEST_JIG_CIRCLE_SEGMENTS};",
        f"epsilon = {number(constants.TEST_JIG_SCAD_EPSILON)};  // cuts run this far past the faces they open",
    ]
    if has_text(plan):
        lines += [
            f'engraved_text = "{constants.TEST_JIG_ENGRAVED_TEXT}";',
            f"text_size = {number(constants.TEST_JIG_TEXT_SIZE)};",
            f"text_depth = {number(constants.TEST_JIG_TEXT_DEPTH)};",
            f"text_center = [{number(_text_center_x(plan))}, {number(plan.body.y_span.center)}];",
        ]
    return "\n".join(lines)


def _position_lists(plan: models.SpacerPlan) -> str:
    blocks = [
        "// ---- Positions ----",
        _list("pins", "// one guide hole per pin: [x, y], then the contact of the board under test", _pin_lines(plan)),
        _list("single_counterbores", "// round counterbores: [x, y]", _single_lines(plan)),
        _list("counterbore_slots", "// joined counterbores: a list of centres and the pairs of them joined by a hull", _slot_lines(plan)),
        _list("pocket_floor_inserts", "// blind insert holes open to the pocket floor: [x, y]", _insert_lines(plan, models.InsertFace.POCKET_FLOOR)),
        _list("underside_inserts", "// blind insert holes open to the underside: [x, y]", _insert_lines(plan, models.InsertFace.UNDERSIDE)),
        _list("reliefs", "// cuts down from the pocket floor: [x start, x end, y start, y end, z of the bottom]", _relief_lines(plan)),
    ]
    return "\n\n".join(blocks)


def _list(name: str, comment: str, lines: list[str]) -> str:
    body = "\n".join(f"{_INDENT}{line}" for line in lines)
    return f"{comment}\n{name} = [\n{body}\n];" if lines else f"{comment}\n{name} = [];"


def _pin_lines(plan: models.SpacerPlan) -> list[str]:
    return [f"{point_text(pin.position)},  // {pin.name} {pin.net}" for pin in plan.pins]


def _single_lines(plan: models.SpacerPlan) -> list[str]:
    return [f"{point_text(slot.centers[0])},  // {slot.pins[0]}" for slot in plan.counterbores if not slot.joins]


def _slot_lines(plan: models.SpacerPlan) -> list[str]:
    lines: list[str] = []
    for slot in plan.counterbores:
        if not slot.joins:
            continue
        centers = ", ".join(point_text(center) for center in slot.centers)
        joins = ", ".join(f"[{first}, {second}]" for first, second in slot.joins)
        lines.append(f"[[{centers}], [{joins}]],  // {' '.join(slot.pins)}")
    return lines


def _insert_lines(plan: models.SpacerPlan, face: models.InsertFace) -> list[str]:
    return [f"{point_text(hole.center)},  // {hole.name}" for hole in plan.inserts if hole.face == face]


def _relief_lines(plan: models.SpacerPlan) -> list[str]:
    lines: list[str] = []
    for relief in plan.reliefs:
        z_start, _ = spacer.relief_z_range(plan, relief)
        area = relief.area
        values = [area.x_span.start, area.x_span.end, area.y_span.start, area.y_span.end, z_start]
        lines.append(f"[{', '.join(number(value) for value in values)}],  // {relief.name} ({relief.kind.value})")
    return lines


def _modules(plan: models.SpacerPlan) -> str:
    text_module = _TEXT_MODULE_TEMPLATE % number(constants.TEST_JIG_TEXT_ROTATION_DEGREES) if has_text(plan) else ""
    return _MODULES + text_module


def _main(plan: models.SpacerPlan) -> str:
    text_call = f"{_INDENT}{_INDENT}engraving();\n" if has_text(plan) else ""
    return f"""// ---- Spacer ----
difference() {{
    body();
    union() {{
        pocket_cut();
        guide_holes();
        counterbores();
        insert_holes();
        relief_cuts();
{text_call}    }}
}}"""


def _text_center_x(plan: models.SpacerPlan) -> float:
    flat_start = plan.pocket.x_span.end + constants.TEST_JIG_POCKET_CHAMFER
    return (flat_start + plan.body.x_span.end) / 2
