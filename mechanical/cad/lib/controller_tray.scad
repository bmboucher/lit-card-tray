// controller_tray.scad - the controller tray and its three printed pieces, in its own row frame (X, Y, Z).
//
// The back piece is the back end of the regular tray without the connector notch on the +Y side (the compartment, the
// lugs, the wire window, the solder reliefs and the rails beside the compartment) up to the front face of the
// compartment wall, with the deck and its grille in front of that wall, the bosses of the PowerBoost and two locating
// tenons on it, the bores of the two joint screws, the opening above the board's programming header and the pocket
// behind its solder joints.
//
// The middle and the front piece are one solid, the card part, cut into two with the cut regions of the regular tray:
// side walls and floor from the compartment wall on, the slanted wall on which the cards lean with its head under the
// deck, the battery bay through both side walls with its cradle and retaining tongue, the lead notch, the inlet slots,
// the insert bosses of the joint, and the card bin.

include <../dimensions.scad>
use <common.scad>
use <tray.scad>

// ---------------------------------------------------------------- public ---

// The back piece (the controller board's end).
module controller_tray_back_body() {
    difference() {
        union() {
            intersection() {
                union() {
                    controller_back_end();
                    controller_rails();
                }
                box_of(CONTROLLER_BACK_CLIP_BOX);
            }
            controller_deck();
            controller_bosses();
            controller_tenons();
        }
        controller_back_cutters();
    }
}

// The middle piece (slanted wall, battery bay and the start of the card bin).
module controller_tray_middle_body() {
    intersection() {
        controller_card_part();
        back_region();
    }
}

// The front piece (the far end of the card bin).
module controller_tray_front_body() {
    intersection() {
        controller_card_part();
        front_region();
    }
}

// The middle and front piece before they are cut apart.
module controller_card_part() {
    union() {
        difference() {
            union() {
                intersection() {
                    union() {
                        side_walls();
                        controller_rails();
                    }
                    box_of(CONTROLLER_CARD_PART_CLIP_BOX);
                }
                box_of(CONTROLLER_BIN_FLOOR_BOX);
                box_of(CONTROLLER_FRONT_WALL_BOX);
                profile_prism(CONTROLLER_WALL_PROFILE, CONTROLLER_WALL_Y_SPAN[0], CONTROLLER_WALL_Y_SPAN[1]);
                profile_prism(CONTROLLER_CRADLE_PROFILE, CONTROLLER_CRADLE_Y_SPAN[0], CONTROLLER_CRADLE_Y_SPAN[1]);
                controller_joint_bosses();
            }
            controller_card_part_cutters();
        }
        controller_tongue();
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

// The deck with its holes and the slits of the grille (the USB opening is cut from the whole back piece). Every cutter
// reaches past the top of the deck; a cutter that starts at the underside of the deck also reaches past it, and the counterbore of the sensor ends at its
// floor.
module controller_deck() {
    difference() {
        profile_prism(CONTROLLER_DECK_PROFILE, CONTROLLER_DECK_Y_SPAN[0], CONTROLLER_DECK_Y_SPAN[1]);
        for (hole = CONTROLLER_DECK_HOLES)
            rod(hole, open_start = hole[0][2] == CONTROLLER_DECK_PROFILE[0][1], open_end = true);
        for (slit = CONTROLLER_GRILLE_SLITS)
            profile_prism(slit[0], slit[1][0], slit[1][1]);
    }
}

// The two bosses of the PowerBoost on the compartment wall, up to the deck, with a 45 degree underside.
module controller_bosses() {
    for (boss = CONTROLLER_BOSSES) {
        box_of(boss[0]);
        profile_prism(boss[1], boss[2][0], boss[2][1]);
    }
}

// The two locating tenons on the compartment wall, with a 45 degree underside.
module controller_tenons() {
    for (tenon = CONTROLLER_TENONS) {
        box_of(tenon[0]);
        profile_prism(tenon[1], tenon[2][0], tenon[2][1]);
    }
}

// What is cut from the back piece after it is assembled: the room of the USB plug through the deck and the inner corners
// of the bosses, the insert holes of the bosses, the opening above the programming header and the pocket behind its
// solder joints, and the bores and holes of the joint screws, open at the back end.
module controller_back_cutters() {
    for (opening = CONTROLLER_DECK_OPENINGS)
        box_of(opening);
    for (hole = CONTROLLER_BOSS_INSERT_HOLES)
        rod(hole, open_end = true);
    box_of(CONTROLLER_PROGRAM_OPENING_CUTTER);
    box_of(CONTROLLER_PROGRAM_RELIEF_CUTTER);
    for (bore = CONTROLLER_JOINT_BORES)
        rod(bore, open_start = true);
    for (hole = CONTROLLER_JOINT_HOLES)
        rod(hole, open_start = true, open_end = true);
}

// The two insert bosses of the joint on the side walls of the middle piece.
module controller_joint_bosses() {
    for (boss = CONTROLLER_JOINT_BOSSES)
        cross_prism(boss[0], boss[1]);
}

// Everything cut from the card part: the seat of the deck, the battery bay, the channel of the tongue, the room for a
// finger nail, the lead notch, the inlet slots and the insert holes of the joint, open at the back face.
module controller_card_part_cutters() {
    profile_prism(CONTROLLER_DECK_SEAT_PROFILE, CONTROLLER_DECK_SEAT_Y_SPAN[0], CONTROLLER_DECK_SEAT_Y_SPAN[1]);
    profile_prism(CONTROLLER_BAY_PROFILE, CONTROLLER_BAY_Y_SPAN[0], CONTROLLER_BAY_Y_SPAN[1]);
    box_of(CONTROLLER_TONGUE_CHANNEL);
    box_of(CONTROLLER_SCOOP_CUTTER);
    profile_prism(CONTROLLER_LEAD_NOTCH[0], CONTROLLER_LEAD_NOTCH[1][0], CONTROLLER_LEAD_NOTCH[1][1]);
    for (slot = CONTROLLER_INLET_SLOTS)
        profile_prism(slot[0], slot[1][0], slot[1][1]);
    for (hole = CONTROLLER_JOINT_INSERT_HOLES)
        rod(hole, open_start = true);
}

// The retaining tongue: the flat cantilever and the lip at its tip.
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
