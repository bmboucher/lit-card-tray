// led_board.scad - the LED board and the parts on it, simplified for fit checks.
//
// Modules are in the LED board frame (x, y, z): x runs from the back edge (x = 0, toward the driver end)
// to the front edge at the seam, y runs across the board (zero on its centreline, equal to the row Y) and
// z is up from the board's back face, which faces the box floor. The LED side is up, against the tray
// body: its surface is z = LED_BOARD_THICKNESS. row_assembly.scad places the frame in the row.

include <../dimensions.scad>
use <common.scad>

// The bare board with its six mounting holes.
module led_board_plate() {
    difference() {
        translate([0, -LED_BOARD_WIDTH / 2, 0])
            linear_extrude(height = LED_BOARD_THICKNESS)
                rounded_rectangle([LED_BOARD_LENGTH, LED_BOARD_WIDTH], LED_BOARD_CORNER_RADIUS);
        for (hole = LED_BOARD_HOLES)
            translate([hole[0], hole[1], -CUTTER_EPSILON])
                cylinder(d = MOUNT_HOLE_DIAMETER, h = LED_BOARD_THICKNESS + 2 * CUTTER_EPSILON, $fn = ROUND_FACETS);
    }
}

// The 36 LEDs, long axis along y, sitting on the board.
module led_board_leds() {
    for (site = LED_SITES)
        component_body([site[2], site[3]], [LED_BODY_WIDTH, LED_BODY_LENGTH], LED_BODY_HEIGHT);
}

// The 36 series resistors, long axis along y, sitting on the board.
module led_board_resistors() {
    for (site = LED_SITES)
        component_body([site[4], site[5]], [RESISTOR_BODY_WIDTH, RESISTOR_BODY_LENGTH], RESISTOR_BODY_HEIGHT);
}

// The 12 solder pads on the back face, as thin copper solids under the board.
module led_board_pads() {
    for (pad = EDGE_PADS)
        translate([pad[2][0], pad[3] - EDGE_PAD_WIDTH / 2, -PAD_MODEL_THICKNESS])
            cube([pad[2][1] - pad[2][0], EDGE_PAD_WIDTH, PAD_MODEL_THICKNESS]);
}

// A box standing on the board top surface, centred on a point, sized [along x, along y].
module component_body(center, size, height) {
    translate([center[0] - size[0] / 2, center[1] - size[1] / 2, LED_BOARD_THICKNESS])
        cube([size[0], size[1], height]);
}
