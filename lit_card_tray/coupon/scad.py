"""Writes the OpenSCAD source of the insert fit coupon from its plan: header, named parameters, columns, modules."""

from lit_card_tray import constants
from lit_card_tray.coupon import models

_NUMBER_DIGITS: int = 4

_MODULES: str = """// ---- Modules ----
// The outline in (y, z), extruded along x.
module body() {
    rotate([90, 0, 90]) linear_extrude(height = body_length) polygon(cross_section);
}

// Axis along y, opening in the front face.
module horizontal_hole(x, diameter) {
    translate([x, -epsilon, horizontal_z]) rotate([-90, 0, 0])
        cylinder(d = diameter, h = hole_depth + epsilon, $fn = circle_segments);
}

// Vertical hole whose lowest point is at z_start.
module vertical_hole(x, y, z_start, diameter) {
    translate([x, y, z_start]) cylinder(d = diameter, h = hole_depth + epsilon, $fn = circle_segments);
}

// The four holes of one diameter.
module column_holes(x, diameter) {
    horizontal_hole(x, diameter);
    vertical_hole(x, vertical_y, body_height - hole_depth, diameter);  // opening upward
    vertical_hole(x, vertical_y, -epsilon, diameter);  // opening downward on the bed
    vertical_hole(x, shelf_hole_y, shelf_underside_z - epsilon, diameter);  // opening downward over support
}

// The diameter, engraved in the top face and read from the front.
module label(x, value) {
    translate([x, label_y, body_height - text_depth])
        linear_extrude(height = text_depth + epsilon)
            text(value, size = text_size, halign = "center", valign = "center");
}

// ---- Coupon ----
difference() {
    body();
    for (column = columns) {
        column_holes(column[0], column[1]);
        label(column[0], column[2]);
    }
}"""


def render_source(plan: models.CouponPlan, command: str) -> str:
    """The complete OpenSCAD source of the coupon; ``command`` is named in the header as the command that generated it."""
    return "\n".join([_header(command), _parameters(plan), _columns(plan), _MODULES]) + "\n"


def number(value: float) -> str:
    """A number as written in the source: at most four decimals, no trailing zeros, no negative zero."""
    rounded = round(value, _NUMBER_DIGITS)
    return format(0.0 if rounded == 0.0 else rounded, "g")


###### PRIVATE ######


def _header(command: str) -> str:
    return f"""// {constants.INSERT_COUPON_NAME}.scad
// GENERATED FILE. Do not edit it; change lit_card_tray/coupon/ or the INSERT FIT COUPON constants and run
//     {command}
//
// Test print for choosing the diameter of the heat-set insert holes. It is sized for M2 inserts of
// {number(constants.INSERT_OUTER_DIAMETER)} mm over the knurls, a {number(constants.INSERT_PILOT_DIAMETER)} mm smooth pilot end and {number(constants.INSERT_LENGTH)} mm length.
// Each column has one diameter, engraved on top, in four holes:
//   - horizontal, in the front face: as in the lugs of the driver and controller boards and in the bosses and
//     PowerBoost lugs of the controller tray;
//   - opening upward, in the top face: as the pocket floor holes of the test jig spacer and the two holes in the
//     lower joint lugs of the controller tray's back piece, which is printed deck down;
//   - opening downward on the bed: as the underside holes of the test jig spacer;
//   - opening downward in the underside of the raised shelf, over support: as the holes under the LED boards in the
//     floor of the tray.
//
// Frame: x along the row of diameters, y across, z = 0 on the print bed.
// Print as exported, with the same material and settings as the tray. Support goes only under the shelf (as under
// the tray's floor), none inside the holes."""


def _parameters(plan: models.CouponPlan) -> str:
    section = ", ".join(f"[{number(y)}, {number(z)}]" for y, z in plan.cross_section)
    values = {
        "body_length": plan.length,
        "body_height": plan.height,
        "block_width": plan.block_width,
        "shelf_width": plan.shelf_width,
        "rail_width": plan.rail_width,
        "shelf_underside_z": plan.shelf_underside_z,
        "hole_depth": constants.LED_INSERT_HOLE_DEPTH,
        "horizontal_z": constants.INSERT_COUPON_HORIZONTAL_Z,
        "vertical_y": constants.INSERT_COUPON_VERTICAL_Y,
        "shelf_hole_y": constants.INSERT_COUPON_SHELF_HOLE_Y,
        "label_y": constants.INSERT_COUPON_LABEL_Y,
        "text_size": constants.INSERT_COUPON_TEXT_SIZE,
        "text_depth": constants.INSERT_COUPON_TEXT_DEPTH,
        "circle_segments": constants.ROUND_FACETS,
        "epsilon": constants.INSERT_COUPON_SCAD_EPSILON,
    }
    lines = ["// ---- Parameters (mm) ----"]
    lines += [f"{name} = {number(value)};" for name, value in values.items()]
    lines.append(f"cross_section = [{section}];  // (y, z)")
    return "\n".join(lines) + "\n"


def _columns(plan: models.CouponPlan) -> str:
    entries = [f'    [{number(column.x)}, {number(column.diameter)}, "{column.label}"],' for column in plan.columns]
    return "\n".join(["// One column per candidate: [x, hole diameter, engraved text]", "columns = [", *entries, "];"]) + "\n"
