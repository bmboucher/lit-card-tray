// driver_board.scad - the driver board on the lugs of the driver compartment, in the row frame.
//
// The components face the box wall (-X); the back of the board rests on the lugs. The components are
// built in the board frame (x, y, z) and mapped in by driver_frame():
//   x runs across the board as seen from the component side (Y = width / 2 - x),
//   y runs up from the bottom edge (Z = DRIVER_BOARD_BOTTOM_Z + y),
//   z runs from the back face (z = 0) to the component face (z = thickness) and beyond,
//           and maps to X = back face X - z.

include <../dimensions.scad>
use <common.scad>

// The bare board with its four mounting holes (axes along X).
module driver_board_plate() {
    difference() {
        box_of(DRIVER_BOARD_BOX);
        for (position = DRIVER_HOLE_POSITIONS)
            translate([DRIVER_BOARD_BOX[0][0] - CUTTER_EPSILON, position[0], position[1]])
                rotate([0, 90, 0])
                    cylinder(d = MOUNT_HOLE_DIAMETER, h = DRIVER_BOARD_THICKNESS + 2 * CUTTER_EPSILON, $fn = ROUND_FACETS);
    }
}

// The placeholder components on the component face (toward -X). The controller board, which has the outline of the
// driver board and lies in the same place, passes its own list.
module driver_board_components(components = DRIVER_BOARD_COMPONENTS) {
    driver_frame()
        for (part = components)
            translate([part[1] - part[3] / 2, part[2] - part[4] / 2, DRIVER_BOARD_THICKNESS])
                cube([part[3], part[4], part[5]]);
}

// The round copper pads of the J4 plated holes on the back face, which faces the tray (they lie across the wire window).
module driver_board_link_pads() {
    back_x = DRIVER_BOARD_BOX[0][1];
    for (pad = DRIVER_LINK_PADS)
        block([back_x, back_x + PAD_MODEL_THICKNESS],
              [pad[1] - DRIVER_LINK_PAD_DIAMETER / 2, pad[1] + DRIVER_LINK_PAD_DIAMETER / 2],
              [pad[2], pad[3]]);
}

// The body of the socket of the chain connector (J1), which stands on the component face.
module chain_socket_body() {
    box_of(CHAIN_SOCKET_BODY_BOX);
}

// The body of the pin header of the chain connector (J2) and its six pins, which point across the row.
module chain_header_body() {
    box_of(CHAIN_HEADER_BODY_BOX);
    for (pin = CHAIN_HEADER_PIN_BOXES)
        box_of(pin);
}

// The room for the solder joints of both chain connectors behind the board (rods along X).
module chain_joint_room() {
    for (joint = concat(CHAIN_SOCKET_JOINT_RODS, CHAIN_HEADER_JOINT_RODS))
        rod(joint);
}

// Maps the board frame (x, y, z) to the row frame (X, Y, Z).
module driver_frame() {
    multmatrix([[0, 0, -1, DRIVER_BOARD_BACK_X],
                [-1, 0, 0, DRIVER_BOARD_WIDTH / 2],
                [0, 1, 0, DRIVER_BOARD_BOTTOM_Z],
                [0, 0, 0, 1]])
        children();
}
