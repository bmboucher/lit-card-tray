// controller_tray.scad - the controller tray and its two printed pieces, in its own row frame (X, Y, Z).
//
// The back end is the back end of the regular tray without the connector notch on the +Y side: the compartment, the
// lugs, the wire window, the solder reliefs and the rails beside the compartment. Behind the compartment wall are the
// control chamber, open downward and closed by a deck with its holes and the bosses of the PowerBoost, the partition, the
// battery bay (open downward and through both side walls) with its front wall, the two ledges and the retaining tongue of
// the battery, the window of the battery plug in the +Y side wall, and one card bin with a floor on the box floor. The
// tray is cut into two pieces with the cut regions of the regular tray.

include <../dimensions.scad>
use <common.scad>
use <tray.scad>

// ---------------------------------------------------------------- public ---

// The whole controller tray, before it is cut into pieces.
module controller_tray_body() {
    union() {
        difference() {
            union() {
                controller_back_end();
                controller_deck();
                controller_bosses();
                box_of(CONTROLLER_BAY_BLOCK_BOX);
                box_of(CONTROLLER_BIN_FLOOR_BOX);
                box_of(CONTROLLER_FRONT_WALL_BOX);
                controller_rails();
            }
            controller_bay_cutters();
        }
        controller_ledges();
        controller_tongue();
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

// The deck over the control chamber with its holes and openings. Every cutter reaches past the top of the deck; a cutter
// that starts at the underside of the deck also reaches past it, and the counterbore of the sensor ends at its floor.
module controller_deck() {
    difference() {
        box_of(CONTROLLER_DECK_BOX);
        for (hole = CONTROLLER_DECK_HOLES)
            rod(hole, open_start = hole[0][2] == CONTROLLER_DECK_BOX[2][0], open_end = true);
        for (opening = CONTROLLER_DECK_OPENINGS)
            box_of(opening);
    }
}

// The two bosses of the PowerBoost on the compartment wall, up to the deck, with a 45 degree underside.
module controller_bosses() {
    for (boss = CONTROLLER_BOSSES) {
        box_of(boss[0]);
        profile_prism(boss[1], boss[2][0], boss[2][1]);
    }
}

// Everything cut from the tray behind the control chamber: the battery bay, the window of the plug, the way of the lead
// from the bay to the window, the screwdriver holes and the pilot holes of the bosses.
module controller_bay_cutters() {
    profile_prism(CONTROLLER_BAY_PROFILE, CONTROLLER_BAY_Y_SPAN[0], CONTROLLER_BAY_Y_SPAN[1]);
    box_of(CONTROLLER_PLUG_WINDOW);
    cross_prism(CONTROLLER_LEAD_WAY[0], CONTROLLER_LEAD_WAY[1]);
    for (hole = CONTROLLER_ACCESS_HOLES)
        rod(hole, open_start = true, open_end = true);
    for (hole = CONTROLLER_BOSS_HOLES)
        rod(hole, open_end = true);
}

// The two 45 degree ledges of the battery, less the room for a finger nail beside the tip of the tongue.
module controller_ledges() {
    difference() {
        union() {
            for (ledge = CONTROLLER_LEDGES)
                profile_prism(ledge[0], ledge[1][0], ledge[1][1]);
        }
        box_of(CONTROLLER_SCOOP_CUTTER);
    }
}

// The retaining tongue: the flat cantilever, the block at its root and the lip at its tip.
module controller_tongue() {
    for (part_box = CONTROLLER_TONGUE_BOXES)
        box_of(part_box);
    cross_prism(CONTROLLER_TONGUE_LIP[0], CONTROLLER_TONGUE_LIP[1]);
}

// A prism of a (Y, Z) outline between two values of X: the prism of common.scad with its first two axes exchanged.
module cross_prism(outline, x_span) {
    multmatrix([[0, 1, 0, 0],
                [1, 0, 0, 0],
                [0, 0, 1, 0]])
        profile_prism(outline, x_span[0], x_span[1]);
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
