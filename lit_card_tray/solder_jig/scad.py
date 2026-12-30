"""Writes the OpenSCAD source of the solder jig from its plan: header, named parameters, lists, modules."""

from lit_card_tray import constants
from lit_card_tray.solder_jig import models

_NUMBER_DIGITS: int = 4

_MODULES: str = """// ---- Modules ----
// The base plate, with rounded corners in plan.
module base_plate() {
    linear_extrude(height = base_thickness)
        offset(r = corner_radius, $fn = circle_segments)
            translate([corner_radius, corner_radius])
                square([base_length - 2 * corner_radius, base_width - 2 * corner_radius]);
}

// A straight-sided cone frustum with a flat top.
module post(x, y) {
    translate([x, y, base_thickness - epsilon])
        cylinder(d1 = post_base_diameter, d2 = post_top_diameter, h = post_height + epsilon, $fn = circle_segments);
}

// Vertical blind hole for a heat-set insert, open in the top of a post.
module insert_hole(x, y) {
    translate([x, y, base_thickness + post_height - hole_depth])
        cylinder(d = hole_diameter, h = hole_depth + epsilon, $fn = circle_segments);
}

// The block under a socket, with a 45 degree chamfer round its top.
module pedestal(x, y, size_x, size_y, top_z) {
    hull() {
        translate([x, y, base_thickness - epsilon])
            cube([size_x, size_y, top_z - chamfer - base_thickness + epsilon]);
        translate([x + chamfer, y + chamfer, top_z - epsilon])
            cube([size_x - 2 * chamfer, size_y - 2 * chamfer, epsilon]);
    }
}

// A name engraved in the top face of the base plate, read from -y.
module label(x, y, value) {
    translate([x, y, base_thickness - text_depth])
        linear_extrude(height = text_depth + epsilon)
            text(value, size = text_size, halign = "center", valign = "center");
}

// ---- Solder jig ----
difference() {
    union() {
        base_plate();
        for (center = posts) post(center[0], center[1]);
        for (block = pedestals) pedestal(block[0], block[1], block[2], block[3], block[4]);
    }
    for (center = posts) insert_hole(center[0], center[1]);
    for (name = labels) label(name[0], name[1], name[2]);
}"""


def render_source(plan: models.SolderJigPlan, command: str) -> str:
    """The complete OpenSCAD source of the jig; ``command`` is named in the header as the command that generated it."""
    return "\n".join([_header(command), _parameters(plan), _lists(plan), _MODULES]) + "\n"


def number(value: float) -> str:
    """A number as written in the source: at most four decimals, no trailing zeros, no negative zero."""
    rounded = round(value, _NUMBER_DIGITS)
    return format(0.0 if rounded == 0.0 else rounded, "g")


###### PRIVATE ######


def _header(command: str) -> str:
    return f"""// {constants.SOLDER_JIG_NAME}.scad
// GENERATED FILE. Do not edit it; change lit_card_tray/solder_jig/ or the SOLDER JIG constants and run
//     {command}
//
// Jig for soldering the chain connectors J1 (socket) and J2 (pin header) of the driver boards. It holds two boards,
// component side down, one row pitch ({number(constants.ROW_PITCH)}) apart, which is how they lie in two neighbouring trays.
// Eight posts carry the boards at their mounting holes; each takes an M2 heat-set insert for an M2 screw.
// Each board position has a pedestal under the socket J1. There is no pedestal under the pin header J2 on purpose:
// at the junction the header is held by the socket it is plugged into, so that the socket alone sets its height.
//
// Frame: x along the two boards, y across, z = 0 on the print bed.
// Print as exported, base down, without support."""


def _parameters(plan: models.SolderJigPlan) -> str:
    values = {
        "base_length": plan.length,
        "base_width": plan.width,
        "base_thickness": plan.base_thickness,
        "corner_radius": plan.corner_radius,
        "post_height": plan.post_height,
        "post_top_diameter": plan.post_top_diameter,
        "post_base_diameter": plan.post_base_diameter,
        "hole_diameter": plan.hole_diameter,
        "hole_depth": plan.hole_depth,
        "chamfer": plan.pedestal_chamfer,
        "text_size": constants.SOLDER_JIG_TEXT_SIZE,
        "text_depth": constants.SOLDER_JIG_TEXT_DEPTH,
        "circle_segments": constants.ROUND_FACETS,
        "epsilon": constants.SOLDER_JIG_SCAD_EPSILON,
    }
    lines = ["// ---- Parameters (mm) ----", *(f"{name} = {number(value)};" for name, value in values.items())]
    return "\n".join(lines) + "\n"


def _lists(plan: models.SolderJigPlan) -> str:
    posts = [f"    [{number(post.x)}, {number(post.y)}]," for post in plan.posts]
    pedestals: list[str] = []
    for pedestal in plan.pedestals:
        x_span, y_span = pedestal.footprint.x_span, pedestal.footprint.y_span
        values = (x_span.start, y_span.start, x_span.length, y_span.length, pedestal.top_z)
        pedestals.append(f"    [{', '.join(number(value) for value in values)}],")
    labels = [f'    [{number(label.x)}, {number(label.y)}, "{label.text}"],' for label in plan.labels]
    lines = [
        "// One post under each mounting hole of each board: [x, y]",
        "posts = [", *posts, "];",
        "// One pedestal under each socket: [x, y, size x, size y, top z]",
        "pedestals = [", *pedestals, "];",
        "// Engraved names: [x, y, text]",
        "labels = [", *labels, "];",
    ]
    return "\n".join(lines) + "\n"
