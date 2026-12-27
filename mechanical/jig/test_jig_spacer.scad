// test_jig_spacer.scad
// GENERATED FILE. Do not edit it; change lit_card_tray/jig/ or the TEST JIG constants and run
//     .venv\Scripts\python -m lit_card_tray.jig.build
//
// Printed spacer of the driver board test jig. It is screwed to the top of the jig PCB (heat-set inserts pressed into its
// underside) and keeps the pogo pins upright; the driver board under test lies back-down in its pocket on the pins and is
// screwed into inserts pressed in from the pocket floor.
//
// Frame: x and y as in the jig PCB, z = 0 on the top face of the jig PCB (the underside of the spacer).
// Print with the underside down. No supports are needed (the counterbores and blind holes are small bridges).
// Settings: 0.2 mm layers, at least 4 perimeters, 40 % infill or more, PETG or PLA.
// ---- Parameters (mm) ----
body_x = [0, 70.4];
body_y = [0, 44];
body_height = 7;
floor_height = 6;  // top of the pocket floor, where the back of the board rests
pocket_x = [3.7, 66.7];
pocket_y = [-1, 40.3];  // runs out through the front face
pocket_chamfer = 0.5;
bottom_chamfer = 0.4;
guide_diameter = 1.8;
counterbore_diameter = 2.4;
counterbore_depth = 1.2;
insert_diameter = 3.2;
insert_depth = 3.5;
circle_segments = 48;
epsilon = 0.01;  // cuts run this far past the faces they open
engraved_text = "TEST JIG B";
text_size = 1.8;
text_depth = 0.4;
text_center = [68.8, 22];
// ---- Positions ----

// one guide hole per pin: [x, y], then the contact of the board under test
pins = [
    [59.4, 28],  // TP1 PF3
    [59.4, 31.5],  // TP2 PF4
    [16.6, 26.9],  // TP3 VBUS
    [16.6, 29.5],  // TP4 GND
    [16.6, 24.3],  // TP5 SDA
    [16.6, 21.7],  // TP6 SCL
    [48.6, 37.2],  // TP7 STATUS
    [25.05, 12.6],  // TP8 NSLEEP
    [49.4, 12.6],  // TP9 NFAULT
    [35.05, 12.6],  // TP10 VM
    [52.4, 22],  // TP11 ADDR0
    [52.4, 25],  // TP12 ADDR1
    [52.4, 28],  // TP13 ADDR2
    [18.3, 12.6],  // TP14 VINT_U4
    [20.9, 12.6],  // TP15 VCP_U4
    [29.2, 12.6],  // TP16 VINT_U5
    [31.8, 12.6],  // TP17 VCP_U5
    [41.1, 12.6],  // TP18 VINT_U3
    [43.7, 12.6],  // TP19 VCP_U3
    [55.1, 12.6],  // TP20 VINT_U2
    [57.7, 12.6],  // TP21 VCP_U2
    [14.9, 9.2],  // TP22 L0
    [23.3, 9.2],  // TP23 P0
    [26.8, 9.2],  // TP24 L1
    [34.2, 9.2],  // TP25 P1
    [38.7, 9.2],  // TP26 L2
    [46.6, 9.2],  // TP27 P2
    [52.2, 9.2],  // TP28 L3
    [61, 9.2],  // TP29 P3
    [51.2, 37.2],  // J5.1 UPDI
    [53.74, 37.2],  // J5.2 GND
    [56.28, 37.2],  // J5.3 +3V3
];

// round counterbores: [x, y]
single_counterbores = [
    [59.4, 28],  // TP1
    [59.4, 31.5],  // TP2
    [25.05, 12.6],  // TP8
    [49.4, 12.6],  // TP9
    [35.05, 12.6],  // TP10
    [14.9, 9.2],  // TP22
    [23.3, 9.2],  // TP23
    [26.8, 9.2],  // TP24
    [34.2, 9.2],  // TP25
    [38.7, 9.2],  // TP26
    [46.6, 9.2],  // TP27
    [52.2, 9.2],  // TP28
    [61, 9.2],  // TP29
];

// joined counterbores: a list of centres and the pairs of them joined by a hull
counterbore_slots = [
    [[[16.6, 26.9], [16.6, 29.5], [16.6, 24.3], [16.6, 21.7]], [[0, 1], [0, 2], [2, 3]]],  // TP3 TP4 TP5 TP6
    [[[48.6, 37.2], [51.2, 37.2], [53.74, 37.2], [56.28, 37.2]], [[0, 1], [1, 2], [2, 3]]],  // TP7 J5.1 J5.2 J5.3
    [[[52.4, 22], [52.4, 25], [52.4, 28]], [[0, 1], [1, 2]]],  // TP11 TP12 TP13
    [[[18.3, 12.6], [20.9, 12.6]], [[0, 1]]],  // TP14 TP15
    [[[29.2, 12.6], [31.8, 12.6]], [[0, 1]]],  // TP16 TP17
    [[[41.1, 12.6], [43.7, 12.6]], [[0, 1]]],  // TP18 TP19
    [[[55.1, 12.6], [57.7, 12.6]], [[0, 1]]],  // TP20 TP21
];

// blind insert holes open to the pocket floor: [x, y]
pocket_floor_inserts = [
    [7.5, 3.5],  // H1
    [62.9, 3.5],  // H2
    [7.5, 36.5],  // H3
    [62.9, 36.5],  // H4
];

// blind insert holes open to the underside: [x, y]
underside_inserts = [
    [2.8, 3.5],  // S1
    [67.6, 3.5],  // S2
    [2.8, 40.5],  // S3
    [67.6, 40.5],  // S4
    [28, 26],  // M1
    [42, 26],  // M2
];

// cuts down from the pocket floor: [x start, x end, y start, y end, z of the bottom]
reliefs = [
    [8.75, 11.75, 15.15, 30.85, 2],  // J1 (tails)
    [61.25, 64.25, 15.15, 30.85, 2],  // J2 (tails)
    [37.5, 45.58, 33.5, 36.5, 2],  // J3 (tails)
    [47.325, 50.675, 20.725, 29.275, 5.2],  // SJ1+SJ2+SJ3 (jumper)
    [33.925, 37.275, 33.925, 36.475, 5.2],  // SJ4 (jumper)
    [24.31, 46.09, -1, 4.5, 0],  // J4 (wires)
    [37.275, 37.5, 33.925, 36.475, 5.2],  // J3+SJ4 (jumper)
];
// ---- Modules ----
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

// Text engraved on the top of the right rim.
module engraving() {
    translate([text_center[0], text_center[1], body_height - text_depth])
        linear_extrude(height = text_depth + epsilon)
            rotate(90) text(engraved_text, size = text_size, halign = "center", valign = "center");
}

// ---- Spacer ----
difference() {
    body();
    union() {
        pocket_cut();
        guide_holes();
        counterbores();
        insert_holes();
        relief_cuts();
        engraving();
    }
}
