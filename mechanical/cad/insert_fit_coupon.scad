// insert_fit_coupon.scad
// GENERATED FILE. Do not edit it; change lit_card_tray/coupon/ or the INSERT FIT COUPON constants and run
//     .venv\Scripts\python -m lit_card_tray.coupon.build
//
// Test print for choosing the diameter of the heat-set insert holes. It is sized for M2 inserts of
// 3 mm over the knurls, a 2.7 mm smooth pilot end and 3 mm length.
// Each column has one diameter, engraved on top, in four holes:
//   - horizontal, in the front face: as in the lugs of the driver and controller boards and in the bosses and
//     PowerBoost lugs of the controller tray;
//   - opening upward, in the top face: as the pocket floor holes of the test jig spacer and the two holes in the
//     lower joint lugs of the controller tray's back piece, which is printed deck down;
//   - opening downward on the bed: as the underside holes of the test jig spacer;
//   - opening downward in the underside of the raised shelf, over support: as the holes under the LED boards in the
//     ribs of the tray.
//
// Frame: x along the row of diameters, y across, z = 0 on the print bed.
// Print as exported, with the same material and settings as the tray. Support goes only under the shelf (as under
// the tray's floor), none inside the holes.
// ---- Parameters (mm) ----
body_length = 48;
body_height = 10;
block_width = 12;
shelf_width = 8;
rail_width = 2;
shelf_underside_z = 5.6;
hole_depth = 3.2;
horizontal_z = 5;
vertical_y = 8;
shelf_hole_y = 16;
label_y = 3;
text_size = 3;
text_depth = 0.4;
circle_segments = 48;
epsilon = 0.01;
cross_section = [[0, 0], [12, 0], [12, 5.6], [20, 5.6], [20, 0], [22, 0], [22, 10], [0, 10]];  // (y, z)

// One column per candidate: [x, hole diameter, engraved text]
columns = [
    [4, 2.6, "2.6"],
    [12, 2.7, "2.7"],
    [20, 2.8, "2.8"],
    [28, 2.9, "2.9"],
    [36, 3, "3.0"],
    [44, 3.1, "3.1"],
];

// ---- Modules ----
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
}
