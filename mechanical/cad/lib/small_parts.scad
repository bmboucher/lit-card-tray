// small_parts.scad - seam links, driver wires, heat-set inserts, screws and card stacks, in the row frame.

include <../dimensions.scad>
use <common.scad>

// The four solder links across the seam, on the back faces of the two LED boards.
module seam_links() {
    for (link = SEAM_LINK_BOXES)
        box_of(link);
}

// One wire of the driver link: a round rod along each leg of its centre line (in the plane Y = wire y), with a
// sphere of the wire's radius at each inner corner. The two end faces are flat and perpendicular to the wire.
module driver_wire(wire) {
    diameter = wire[2];
    points = wire[3];
    for (index = [0 : len(points) - 2]) {
        start = [points[index][0], wire[1], points[index][1]];
        end = [points[index + 1][0], wire[1], points[index + 1][1]];
        offset = end - start;
        translate(start)
            rotate([0, atan2(offset[0], offset[2]), 0])
                cylinder(d = diameter, h = norm(offset), $fn = ROUND_FACETS);
    }
    for (index = [1 : len(points) - 2])
        translate([points[index][0], wire[1], points[index][1]])
            sphere(d = diameter, $fn = ROUND_FACETS);
}

// The eight wires between J4 on the driver board and the back-end pads of LED board A.
module driver_wires() {
    for (wire = DRIVER_WIRES)
        driver_wire(wire);
}

// The heat-set inserts of a list of fasteners, each a tube with a bore for the screw.
module inserts(fasteners) {
    for (fastener = fasteners)
        tube(fastener[0], SCREW_DIAMETER);
}

// The screws of a list of fasteners: the shaft and the head.
module screws(fasteners) {
    for (fastener = fasteners) {
        rod(fastener[1]);
        rod(fastener[2]);
    }
}

// The stack of cards leaning in one slot: a box turned by the lean angle, its back face against
// the front face of the divider behind the slot and its bottom face on the seat ramp. It is kept
// CARD_STACK_CLEARANCE away from both so that touching faces do not read as interference.
module card_stack(slot_index) {
    translate([SLOT_FLOOR_STARTS[slot_index], 0, CARD_SEAT_Z])
        rotate([0, -LEAN_ANGLE, 0])
            translate([CARD_STACK_CLEARANCE, -CARD_WIDTH / 2, CARD_STACK_CLEARANCE])
                cube([PILE_CARD_COUNT * CARD_THICKNESS, CARD_WIDTH, CARD_HEIGHT]);
}
