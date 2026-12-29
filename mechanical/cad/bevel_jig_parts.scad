// bevel_jig_parts.scad
// GENERATED FILE. Do not edit it; change lit_card_tray/bevel_jig/ or the BEVEL SANDING JIG constants and run
//     .venv\Scripts\python -m lit_card_tray.bevel_jig.build
//
// Sanding jig for the bevel on the top edge of a divider sheet. It has five printed parts and, in a second colour,
// the words on the two stop bars. Choose with -D part="base" (or "carrier", "stop_bar_coarse", "stop_bar_fine",
// "spring_bar", "stop_bar_coarse_text", "stop_bar_fine_text"). Each is in its print frame; a word is in its bar's.
// Hardware: eight M2 x 4 screws and eight M2 heat-set inserts.
// ---- Parameters (mm) ----
part = "base";
base_inner_width = 77.6;
cheek_thickness = 6;
pivot_hole_height = 8.16956;
top_z = 53.6;
carrier_width = 77.2;
back_depth = 10;
ledge_height = 5;
ledge_length = 60;
hole_depth = 3.2;
side_hole_diameter = 2.9;
face_hole_diameter = 2.8;
bar_back_u = -8;
coarse_front_u = -0.3;
fine_front_u = 0;
bar_length = 60;
bar_height = 5;
bar_screw_u = -4.15;
bar_screw_y = 22;
spring_center_u = 22;
spring_span = 64;
spring_width_y = 77.2;
spring_height = 6;
spring_screw_y = 35.3;
beam_thickness = 2.4;
bump_length = 20;
clearance_diameter = 2.4;
counterbore_diameter = 4.6;
screw_floor = 1.6;
angle_text_size = 8.6;
leader_width = 0.8;
text_depth = 0.4;
bar_text_size = 5.756;
bar_text_height = 0.6;
circle_segments = 48;
epsilon = 0.01;
text_font = "Liberation Sans:style=Bold";

strip_x = [-95, 8];
strip_z = [1.5, 12];
front_foot_x = [-4, 8];
rear_foot_x = [-95, -75];
cross_bar_x = [-95, -85];
cross_bar_z = [45.6, 53.6];
ledge_u = [-14, -8];
spring_u = [17, 27];
cheek_corners = [[-95, 1.5], [8, 1.5], [8, 12], [-26, 53.6], [-95, 53.6]];  // (x, z)
carrier_section = [[-14, 10], [53, 10], [56.5, 6.5], [56.5, 2], [54.5, 0], [-14, 0]];  // (x, z)
bump_section = [[17.79, 2.39], [26.21, 2.39], [25, 3.6], [19, 3.6]];  // (x, z)
index_holes = [[-53.23259, 31.27854], [-51.01594, 35.83013], [-48.41104, 40.1712], [-45.43769, 44.26873], [-42.11854, 48.09151]];  // (x, z)
side_inserts = [[52.61139, 3.44678], [-5.4, 5]];  // (x, z)
face_inserts = [[-4.15, 22], [22, 35.3]];  // (x, distance from the centre line)
// One engraved angle per index hole: [x, z, text, leader start (x, z), leader end (x, z)]
angle_labels = [
    [-71, 12.4, "25", [-63.9, 14.3], [-54.45614, 29.3311]],
    [-71, 29.3, "30", [-63.9, 32.5], [-53.9424, 35.07373]],
    [-85.2, 30.4, "35", [-85.7, 35.6], [-51.30632, 39.81627]],
    [-71, 43.8, "40", [-63.8, 43], [-48.42927, 44.06203]],
    [-85.2, 45.4, "45", [-82.2, 50.6], [-45.00751, 48.27232]],
];

// ---- Helpers ----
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
if (part == "spring_bar") spring_bar();
