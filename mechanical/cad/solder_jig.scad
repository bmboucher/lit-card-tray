// solder_jig.scad
// GENERATED FILE. Do not edit it; change lit_card_tray/solder_jig/ or the SOLDER JIG constants and run
//     .venv\Scripts\python -m lit_card_tray.solder_jig.build
//
// Jig for soldering the chain connectors J1 (socket) and J2 (pin header) of the driver boards. It holds two boards,
// component side down, one row pitch (67.5714) apart, which is how they lie in two neighbouring trays.
// Eight posts carry the boards at their mounting holes; each takes an M2 heat-set insert for an M2 screw.
// Each board position has a pedestal under the socket J1. There is no pedestal under the pin header J2 on purpose:
// at the junction the header is held by the socket it is plugged into, so that the socket alone sets its height.
//
// Frame: x along the two boards, y across, z = 0 on the print bed.
// Print as exported, base down, without support.
// ---- Parameters (mm) ----
base_length = 139.971;
base_width = 50;
base_thickness = 3;
corner_radius = 3;
post_height = 20;
post_top_diameter = 6;
post_base_diameter = 9.5;
hole_diameter = 2.8;
hole_depth = 8;
chamfer = 0.5;
text_size = 4;
text_depth = 0.4;
circle_segments = 48;
epsilon = 0.01;

// One post under each mounting hole of each board: [x, y]
posts = [
    [63.9, 8.5],
    [8.5, 8.5],
    [63.9, 41.5],
    [8.5, 41.5],
    [131.471, 8.5],
    [76.0714, 8.5],
    [131.471, 41.5],
    [76.0714, 41.5],
];
// One pedestal under each socket: [x, y, size x, size y, top z]
pedestals = [
    [62.67, 20.38, 8.51, 15.24, 20.46],
    [130.241, 20.38, 8.51, 15.24, 20.46],
];
// Engraved names: [x, y, text]
labels = [
    [57.47, 28, "J1"],
    [14, 28, "J2"],
    [125.041, 28, "J1"],
    [81.5714, 28, "J2"],
];

// ---- Modules ----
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
}
