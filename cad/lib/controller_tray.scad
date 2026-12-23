// controller_tray.scad - the controller tray and its two printed pieces, in its own row frame (X, Y, Z).
//
// The back end is the back end of the regular tray without the connector notch on the +Y side: the compartment, the
// lugs, the wire window, the solder reliefs and the rails beside the compartment. Behind the compartment wall are the
// control chamber, open downward and closed by a deck with a hole for each push button and for the light sensor, the
// front wall of the chamber with the supply window, and one card bin with a floor on the box floor. The tray is cut into
// two pieces with the cut regions of the regular tray.

include <../dimensions.scad>
use <common.scad>
use <tray.scad>

// ---------------------------------------------------------------- public ---

// The whole controller tray, before it is cut into pieces.
module controller_tray_body() {
    union() {
        controller_back_end();
        controller_deck();
        controller_chamber_wall();
        box_of(CONTROLLER_BIN_FLOOR_BOX);
        box_of(CONTROLLER_FRONT_WALL_BOX);
        controller_rails();
    }
}

// The back piece (the controller board's end).
module controller_tray_back_body() {
    intersection() {
        controller_tray_body();
        back_region();
    }
}

// The front piece (the far end of the card bin).
module controller_tray_front_body() {
    intersection() {
        controller_tray_body();
        front_region();
    }
}

// --------------------------------------------------------------- the body ---

// The compartment of the controller board with its wall and lugs, and both side walls over the full length of the tray,
// thinner beside the compartment.
module controller_back_end() {
    difference() {
        union() {
            difference() {
                union() {
                    box_of(CONTROLLER_BACK_BLOCK_BOX);
                    side_walls();
                }
                compartment_cutter();
            }
            driver_lugs();
        }
        controller_late_cutters();
    }
}

// The driver board insert holes, the wire window, the one connector notch and the two solder reliefs.
module controller_late_cutters() {
    for (hole = DRIVER_SCREW_HOLES)
        rod(hole, open_start = true, open_end = true);
    block([WIRE_WINDOW[0][0] - CUTTER_EPSILON, WIRE_WINDOW[0][1] + CUTTER_EPSILON],
          WIRE_WINDOW[1],
          [WIRE_WINDOW[2][0] - CUTTER_EPSILON, WIRE_WINDOW[2][1]]);
    profile_prism(CONNECTOR_NOTCH_CUTTER_PROFILE, CONTROLLER_NOTCH_Y_SPAN[0], CONTROLLER_NOTCH_Y_SPAN[1]);
    for (relief = SOLDER_RELIEF_CUTTERS)
        box_of(relief);
}

// The deck over the control chamber with its holes. Every cutter reaches past the top of the deck; a cutter that starts at
// the underside of the deck also reaches past it, and the counterbore of the sensor ends exactly at its floor.
module controller_deck() {
    difference() {
        box_of(CONTROLLER_DECK_BOX);
        for (hole = CONTROLLER_DECK_HOLES)
            rod(hole, open_start = hole[0][2] == CONTROLLER_DECK_BOX[2][0], open_end = true);
    }
}

// The front wall of the control chamber with the supply window.
module controller_chamber_wall() {
    difference() {
        box_of(CONTROLLER_CHAMBER_WALL_BOX);
        // The window outline is (Y, Z): the prism of common.scad with its first two axes exchanged.
        multmatrix([[0, 1, 0, 0],
                    [1, 0, 0, 0],
                    [0, 0, 1, 0]])
            profile_prism(CONTROLLER_WINDOW_PROFILE,
                          CONTROLLER_WINDOW_CUTTER_X_SPAN[0], CONTROLLER_WINDOW_CUTTER_X_SPAN[1]);
    }
}

// The rails under the side walls, beside the compartment and under its wall, and the foot blocks, which end at the
// compartment wall; the rail under the wall has the wire gap.
module controller_rails() {
    difference() {
        union() {
            for (rail = CONTROLLER_RAIL_SOLIDS)
                box_of(rail);
        }
        box_of(CONTROLLER_RAIL_GAP_CUTTER);
    }
}
