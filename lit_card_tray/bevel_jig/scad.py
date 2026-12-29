"""Writes the OpenSCAD source of the five parts and two words from the plan: header, named parameters and modules."""

from lit_card_tray import constants
from lit_card_tray.bevel_jig import models

_NUMBER_DIGITS: int = 5

_MODULES: str = """// ---- Helpers ----
// Cylinder along Y from y_from to y_to.
module y_cylinder(x, z, y_from, y_to, diameter) {
    translate([x, min(y_from, y_to), z]) rotate([-90, 0, 0])
        cylinder(d = diameter, h = abs(y_to - y_from), $fn = circle_segments);
}

// Vertical clearance hole with a counterbore that opens at z_open (z_open below or above the floor).
module screw_hole(x, y, z_floor, z_open, z_far) {
    translate([x, y, min(z_far, z_floor) - epsilon])
        cylinder(d = clearance_diameter, h = abs(z_floor - z_far) + 2 * epsilon, $fn = circle_segments);
    translate([x, y, min(z_open, z_floor) - (z_open < z_floor ? epsilon : 0)])
        cylinder(d = counterbore_diameter, h = abs(z_open - z_floor) + epsilon, $fn = circle_segments);
}

// ---- Base: modelled x forward, z up from the paper; printed upside down (tops and cross bar on the bed) ----
// side is +1 or -1.
function cheek_inner(side) = side * base_inner_width / 2;
function cheek_outer(side) = side * (base_inner_width / 2 + cheek_thickness);

module cheek_outline() {
    polygon(cheek_corners);
}

module foot(side, span) {
    translate([span[0], min(cheek_inner(side), cheek_outer(side)), 0])
        cube([span[1] - span[0], cheek_thickness, strip_z[0] + epsilon]);
}

module cheek(side) {
    translate([0, max(cheek_inner(side), cheek_outer(side)), 0]) rotate([90, 0, 0])
        linear_extrude(height = cheek_thickness, convexity = 4) cheek_outline();
    foot(side, front_foot_x);
    foot(side, rear_foot_x);
}

// Clearance holes, and counterbores from the outer face down to the floor.
module cheek_openings(side) {
    floor_y = cheek_inner(side) + side * screw_floor;
    open_y = cheek_outer(side) + side * epsilon;
    through_y = cheek_inner(side) - side * epsilon;
    y_cylinder(0, pivot_hole_height, through_y, open_y, clearance_diameter);
    y_cylinder(0, pivot_hole_height, floor_y, open_y, counterbore_diameter);
    for (hole = index_holes)
        y_cylinder(hole[0], hole[1], through_y, open_y, clearance_diameter);
    for (index = [0 : len(index_holes) - 2])
        hull() {
            y_cylinder(index_holes[index][0], index_holes[index][1], floor_y, open_y, counterbore_diameter);
            y_cylinder(index_holes[index + 1][0], index_holes[index + 1][1], floor_y, open_y, counterbore_diameter);
        }
}

// The angles, engraved in the outer face and read from outside, each joined to its hole by a line.
module angle_labels(side) {
    face_y = cheek_outer(side) - side * text_depth;
    for (label = angle_labels) {
        translate([label[0], face_y, label[1]]) rotate([90, 0, side > 0 ? 180 : 0])
            linear_extrude(height = text_depth + epsilon, convexity = 4)
                text(label[2], size = angle_text_size, font = text_font, halign = "center", valign = "center",
                     $fn = circle_segments);
        hull() {
            y_cylinder(label[3][0], label[3][1], face_y, cheek_outer(side) + side * epsilon, leader_width);
            y_cylinder(label[4][0], label[4][1], face_y, cheek_outer(side) + side * epsilon, leader_width);
        }
    }
}

module base() {
    difference() {
        union() {
            cheek(1);
            cheek(-1);
            translate([cross_bar_x[0], -base_inner_width / 2 - epsilon, cross_bar_z[0]])
                cube([cross_bar_x[1] - cross_bar_x[0], base_inner_width + 2 * epsilon, cross_bar_z[1] - cross_bar_z[0]]);
        }
        for (side = [1, -1]) {
            cheek_openings(side);
            angle_labels(side);
        }
    }
}

// ---- Carrier: x = u, y = -(carrier y), z = v + back_depth (back on the bed, reference face up) ----
module carrier() {
    difference() {
        union() {
            translate([0, carrier_width / 2, 0]) rotate([90, 0, 0])
                linear_extrude(height = carrier_width, convexity = 4) polygon(carrier_section);
            translate([ledge_u[0], -ledge_length / 2, back_depth - epsilon])
                cube([ledge_u[1] - ledge_u[0], ledge_length, ledge_height + epsilon]);
        }
        // Inserts in the side faces (horizontal holes).
        for (insert = side_inserts, side = [1, -1])
            y_cylinder(insert[0], insert[1], side * (carrier_width / 2 + epsilon),
                       side * (carrier_width / 2 - hole_depth), side_hole_diameter);
        // Inserts in the reference face (vertical holes).
        for (insert = face_inserts, side = [1, -1])
            translate([insert[0], side * insert[1], back_depth - hole_depth])
                cylinder(d = face_hole_diameter, h = hole_depth + epsilon, $fn = circle_segments);
    }
}

// ---- Stop bars: x = u, y = -(carrier y), z = v (exposed face up) ----
module stop_bar(front_u) {
    difference() {
        translate([bar_back_u, -bar_length / 2, 0]) cube([front_u - bar_back_u, bar_length, bar_height]);
        for (side = [1, -1])
            screw_hole(bar_screw_u, side * bar_screw_y, screw_floor, bar_height + epsilon, 0);
    }
}

// The word on a stop bar, raised from its exposed face, in the bar's frame: printed in a second colour.
module stop_bar_text(front_u, label) {
    translate([(bar_back_u + front_u) / 2, 0, bar_height]) rotate([0, 0, 90])
        linear_extrude(height = bar_text_height, convexity = 4)
            text(label, size = bar_text_size, font = text_font, halign = "center", valign = "center",
                 $fn = circle_segments);
}

// ---- Spring bar: x = u, y = carrier y, z = spring_height - v (outer face on the bed) ----
module spring_bar() {
    floor_z = spring_height - screw_floor;
    difference() {
        union() {
            for (side = [1, -1])
                translate([spring_u[0], side > 0 ? spring_span / 2 : -spring_width_y / 2, 0])
                    cube([spring_u[1] - spring_u[0], (spring_width_y - spring_span) / 2, spring_height]);
            translate([spring_u[0], -spring_span / 2 - epsilon, 0])
                cube([spring_u[1] - spring_u[0], spring_span + 2 * epsilon, beam_thickness]);
            translate([0, bump_length / 2, 0]) rotate([90, 0, 0])
                linear_extrude(height = bump_length, convexity = 4) polygon(bump_section);
        }
        for (side = [1, -1])
            screw_hole(spring_center_u, side * spring_screw_y, floor_z, 0, spring_height);
    }
}

// ---- Selected part ----
// Half a turn about x: the print frame of the base.
if (part == "base") translate([0, 0, top_z]) rotate([180, 0, 0]) base();
if (part == "carrier") carrier();
if (part == "stop_bar_coarse") stop_bar(coarse_front_u);
if (part == "stop_bar_fine") stop_bar(fine_front_u);
if (part == "stop_bar_coarse_text") stop_bar_text(coarse_front_u, "COARSE");
if (part == "stop_bar_fine_text") stop_bar_text(fine_front_u, "FINE");
if (part == "spring_bar") spring_bar();"""


def render_source(plan: models.JigPlan, command: str) -> str:
    """The complete OpenSCAD source of the jig; ``command`` is named in the header as the command that generated it."""
    return "\n".join([_header(command), _parameters(plan), _lists(plan), _MODULES]) + "\n"


def number(value: float) -> str:
    """A number as written in the source: at most five decimals, no trailing zeros, no negative zero."""
    rounded = round(value, _NUMBER_DIGITS)
    return format(0.0 if rounded == 0.0 else rounded, ".10g")


def print_offset(plan: models.JigPlan) -> float:
    """Height of the carrier's reference face above the bed: the depth of its back face below v = 0."""
    return -min(v for _, v in plan.carrier_profile)


###### PRIVATE ######


def _header(command: str) -> str:
    return f"""// {constants.BEVEL_JIG_NAME}_parts.scad
// GENERATED FILE. Do not edit it; change lit_card_tray/bevel_jig/ or the BEVEL SANDING JIG constants and run
//     {command}
//
// Sanding jig for the bevel on the top edge of a divider sheet. It has five printed parts and, in a second colour,
// the words on the two stop bars. Choose with -D part="base" (or "carrier", "stop_bar_coarse", "stop_bar_fine",
// "spring_bar", "stop_bar_coarse_text", "stop_bar_fine_text"). Each is in its print frame; a word is in its bar's.
// Hardware: eight M2 x {number(constants.SCREW_LENGTH)} screws and eight M2 heat-set inserts."""


def _parameters(plan: models.JigPlan) -> str:
    base, spring, bar = plan.base, plan.spring, plan.stop_bar_fine
    values = {
        "base_inner_width": base.inner_width,
        "cheek_thickness": base.cheek_thickness,
        "pivot_hole_height": plan.pivot_hole_height,
        "top_z": base.top_z,
        "carrier_width": plan.carrier_width,
        "back_depth": print_offset(plan),
        "ledge_height": plan.ledge.vertical[1],
        "ledge_length": bar.length,
        "hole_depth": constants.BEVEL_JIG_INSERT_HOLE_DEPTH,
        "side_hole_diameter": constants.INSERT_HOLE_DIAMETER_HORIZONTAL,
        "face_hole_diameter": constants.INSERT_HOLE_DIAMETER_VERTICAL,
        "bar_back_u": bar.back_u,
        "coarse_front_u": plan.stop_bar_coarse.front_u,
        "fine_front_u": plan.stop_bar_fine.front_u,
        "bar_length": bar.length,
        "bar_height": bar.height,
        "bar_screw_u": bar.screw_u,
        "bar_screw_y": bar.screw_y,
        "spring_center_u": spring.center_u,
        "spring_span": spring.span,
        "spring_width_y": spring.outer_width,
        "spring_height": spring.height,
        "spring_screw_y": spring.screw_y,
        "beam_thickness": spring.beam_thickness,
        "bump_length": spring.bump_length,
        "clearance_diameter": constants.BEVEL_JIG_CLEARANCE_HOLE_DIAMETER,
        "counterbore_diameter": constants.BEVEL_JIG_COUNTERBORE_DIAMETER,
        "screw_floor": constants.BEVEL_JIG_SCREW_FLOOR,
        "angle_text_size": constants.BEVEL_JIG_ANGLE_TEXT_SIZE,
        "leader_width": constants.BEVEL_JIG_LEADER_WIDTH,
        "text_depth": constants.BEVEL_JIG_TEXT_DEPTH,
        "bar_text_size": constants.BEVEL_JIG_BAR_TEXT_SIZE,
        "bar_text_height": bar.text_height,
        "circle_segments": constants.ROUND_FACETS,
        "epsilon": constants.BEVEL_JIG_SCAD_EPSILON,
    }
    lines = ["// ---- Parameters (mm) ----", 'part = "base";']
    lines += [f"{name} = {number(value)};" for name, value in values.items()]
    lines.append(f'text_font = "{constants.BEVEL_JIG_TEXT_FONT}";')
    return "\n".join(lines) + "\n"


def _lists(plan: models.JigPlan) -> str:
    base = plan.base
    spans = {
        "strip_x": base.strip.horizontal,
        "strip_z": base.strip.vertical,
        "front_foot_x": base.front_foot.horizontal,
        "rear_foot_x": base.rear_foot.horizontal,
        "cross_bar_x": base.cross_bar.horizontal,
        "cross_bar_z": base.cross_bar.vertical,
        "ledge_u": plan.ledge.horizontal,
        "spring_u": plan.spring.span_u,
    }
    offset = print_offset(plan)
    carrier_section = [(u, v + offset) for u, v in plan.carrier_profile]
    lines = [f"{name} = {_point(span)};" for name, span in spans.items()]
    lines.append(f"cheek_corners = {_points(base.cheek_corners)};  // (x, z)")
    lines.append(f"carrier_section = {_points(carrier_section)};  // (x, z)")
    lines.append(f"bump_section = {_points(_bump_section(plan.spring))};  // (x, z)")
    lines.append(f"index_holes = {_points([(hole.x, hole.z) for hole in plan.index_holes])};  // (x, z)")
    side_inserts = [(plan.pivot[0], plan.pivot[1] + offset), (plan.index_insert[0], plan.index_insert[1] + offset)]
    lines.append(f"side_inserts = {_points(side_inserts)};  // (x, z)")
    face_inserts = [(plan.stop_bar_fine.screw_u, plan.stop_bar_fine.screw_y), (plan.spring.center_u, plan.spring.screw_y)]
    lines.append(f"face_inserts = {_points(face_inserts)};  // (x, distance from the centre line)")
    lines.append("// One engraved angle per index hole: [x, z, text, leader start (x, z), leader end (x, z)]")
    lines.append("angle_labels = [")
    lines += [f"    {_label(label)}," for label in plan.angle_labels]
    lines.append("];")
    return "\n".join(lines) + "\n"


def _bump_section(spring: models.Spring) -> list[models.PlanePoint]:
    """The bump in the spring bar's print frame, running a little into the beam."""
    epsilon = constants.BEVEL_JIG_SCAD_EPSILON
    base_left, top_left, top_right, base_right = ((u, spring.height - v) for u, v in spring.bump_outline)
    return [
        (base_left[0] - epsilon, base_left[1] - epsilon),
        (base_right[0] + epsilon, base_right[1] - epsilon),
        top_right,
        top_left,
    ]


def _label(label: models.AngleLabel) -> str:
    x, z = label.number
    return f'[{number(x)}, {number(z)}, "{label.angle:g}", {_point(label.start)}, {_point(label.end)}]'


def _point(point: tuple[float, float]) -> str:
    return f"[{number(point[0])}, {number(point[1])}]"


def _points(points: list[models.PlanePoint]) -> str:
    return "[" + ", ".join(_point(point) for point in points) + "]"
