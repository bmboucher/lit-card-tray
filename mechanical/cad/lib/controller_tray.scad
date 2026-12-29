// controller_tray.scad - the controller tray and its three printed pieces, in its own row frame (X, Y, Z).
//
// The back piece is the back end of the regular tray up to the front face of the compartment wall: the compartment
// under a flat ceiling of its own, lugs with their 45 degree faces on top, one connector notch with a sloped bottom,
// the wire window, the solder reliefs and the rails beside the compartment. In front of that wall it has the deck and
// its grille, the two PowerBoost bosses and two PowerBoost lugs, two locating tenons and the two lower joint lugs; through it
// the holes of the two upper joint screws, the opening above the board's programming header and the pocket behind its
// solder joints. It is printed deck down.
//
// The middle and the front piece are one solid, the card part, cut into two with cut regions like those of the regular tray:
// side walls and floor from the compartment wall on, the slanted wall on which the cards lean with its head under the
// deck, the battery bay through both side walls with its cradle and retaining tongue, the lead notch, the inlet slots,
// the insert bosses of the joint and the pads of the lower joint screws, and the card bin.

include <../dimensions.scad>
use <common.scad>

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
            controller_powerboost_lugs();
            controller_tenons();
            controller_lower_joint_lugs();
        }
        controller_back_cutters();
    }
}

// The middle piece (slanted wall, battery bay and the start of the card bin).
module controller_tray_middle_body() {
    intersection() {
        controller_card_part();
        controller_back_region();
    }
}

// The front piece (the far end of the card bin).
module controller_tray_front_body() {
    intersection() {
        controller_card_part();
        controller_front_region();
    }
}

// The middle and front piece before they are cut apart.
module controller_card_part() {
    union() {
        difference() {
            union() {
                intersection() {
                    union() {
                        controller_side_walls();
                        controller_rails();
                    }
                    box_of(CONTROLLER_CARD_PART_CLIP_BOX);
                }
                box_of(CONTROLLER_BIN_FLOOR_BOX);
                box_of(CONTROLLER_FRONT_WALL_BOX);
                profile_prism(CONTROLLER_WALL_PROFILE, CONTROLLER_WALL_Y_SPAN[0], CONTROLLER_WALL_Y_SPAN[1]);
                profile_prism(CONTROLLER_CRADLE_PROFILE, CONTROLLER_CRADLE_Y_SPAN[0], CONTROLLER_CRADLE_Y_SPAN[1]);
                controller_joint_bosses();
                for (pad = CONTROLLER_LOWER_JOINT_PADS)
                    box_of(pad);
            }
            controller_card_part_cutters();
        }
        controller_tongue();
    }
}

// Everything behind the cut surface between the middle and the front piece (the middle piece's cut, JOINT_GAP
// behind the front's).
module controller_back_region() {
    loft(CONTROLLER_BACK_CUT_RINGS, CONTROLLER_CUT_LEVELS);
}

// Everything in front of that cut surface, as its own solid.
module controller_front_region() {
    loft(CONTROLLER_FRONT_CUT_RINGS, CONTROLLER_CUT_LEVELS);
}

// --------------------------------------------------------------- the body ---

// Both long side walls of the controller tray, full length.
module controller_side_walls() {
    for (y_span = both_sides(INNER_HALF_WIDTH, HALF_WIDTH))
        block([TRAY_START_X, TRAY_END_X], y_span, [CONTROLLER_BODY_BOTTOM_Z, WALL_TOP_Z]);
}

// The compartment of the controller board with its wall and lugs, and both side walls over the full length of the tray,
// thinner beside the compartment.
module controller_back_end() {
    difference() {
        union() {
            difference() {
                union() {
                    box_of(CONTROLLER_BACK_BLOCK_BOX);
                    controller_side_walls();
                }
                profile_prism(CONTROLLER_COMPARTMENT_CUTTER_PROFILE,
                              -DRIVER_COMPARTMENT_HALF_WIDTH, DRIVER_COMPARTMENT_HALF_WIDTH);
            }
            controller_lugs();
        }
        controller_late_cutters();
    }
}

// The driver board insert holes, the wire window, the one connector notch and the two solder reliefs.
module controller_late_cutters() {
    for (hole = DRIVER_SCREW_HOLES)
        rod(hole, open_start = true, open_end = true);
    block([CONTROLLER_WIRE_WINDOW[0][0] - CUTTER_EPSILON, CONTROLLER_WIRE_WINDOW[0][1] + CUTTER_EPSILON],
          CONTROLLER_WIRE_WINDOW[1],
          [CONTROLLER_WIRE_WINDOW[2][0] - CUTTER_EPSILON, CONTROLLER_WIRE_WINDOW[2][1]]);
    profile_prism(CONTROLLER_NOTCH_CUTTER_PROFILE, CONTROLLER_NOTCH_Y_SPAN[0], CONTROLLER_NOTCH_Y_SPAN[1]);
    for (relief = SOLDER_RELIEF_CUTTERS)
        box_of(relief);
}

// The four lugs that seat the controller board, each with a 45 degree face on top.
module controller_lugs() {
    for (lug = CONTROLLER_LUGS) {
        box_of(lug[0]);
        profile_prism(lug[1], lug[2][0], lug[2][1]);
    }
}

// The deck with the button hole, the seat of the sensor, the obround USB opening and the slits of the grille. Every
// cutter reaches past the faces of the deck that it opens.
module controller_deck() {
    difference() {
        profile_prism(CONTROLLER_DECK_PROFILE, CONTROLLER_DECK_Y_SPAN[0], CONTROLLER_DECK_Y_SPAN[1]);
        for (hole = CONTROLLER_DECK_HOLES)
            rod(hole, open_start = true, open_end = true);
        loft(CONTROLLER_SENSOR_HOLE[0], CONTROLLER_SENSOR_HOLE[1]);
        hull() {
            for (cap = CONTROLLER_USB_OPENING)
                rod(cap, open_start = true, open_end = true);
        }
        for (slit = CONTROLLER_GRILLE_SLITS)
            profile_prism(slit[0], slit[1][0], slit[1][1]);
    }
}

// The two bosses of the PowerBoost on the compartment wall, up to the deck.
module controller_bosses() {
    for (boss = CONTROLLER_BOSSES)
        box_of(boss);
}

// The two PowerBoost lugs on the compartment wall, each with a 45 degree gusset over its ridge.
module controller_powerboost_lugs() {
    for (lug = CONTROLLER_POWERBOOST_LUGS)
        cross_prism(lug[0], lug[1]);
    for (gusset = CONTROLLER_POWERBOOST_LUG_GUSSETS)
        profile_prism(gusset[0], gusset[1][0], gusset[1][1]);
}

// The two locating tenons on the compartment wall, their upper ends cut back at 45 degrees.
module controller_tenons() {
    for (tenon = CONTROLLER_TENONS)
        profile_prism(tenon[0], tenon[1][0], tenon[1][1]);
}

// The two lugs that take the inserts of the lower joint screws.
module controller_lower_joint_lugs() {
    for (lug = CONTROLLER_LOWER_JOINT_LUGS)
        profile_prism(lug[0], lug[1][0], lug[1][1]);
}

// What is cut from the back piece after it is assembled: the insert holes of the PowerBoost bosses and lugs and of the
// lower joint lugs, the opening above the programming header, the pocket behind its solder joints and the holes of the upper joint
// screws.
module controller_back_cutters() {
    for (hole = CONTROLLER_BOSS_INSERT_HOLES)
        rod(hole, open_end = true);
    for (hole = CONTROLLER_LOWER_JOINT_INSERT_HOLES)
        rod(hole, open_start = true);
    box_of(CONTROLLER_PROGRAM_OPENING_CUTTER);
    box_of(CONTROLLER_PROGRAM_RELIEF_CUTTER);
    for (hole = CONTROLLER_JOINT_HOLES)
        rod(hole, open_start = true, open_end = true);
}

// The two insert bosses of the joint on the side walls of the middle piece.
module controller_joint_bosses() {
    for (boss = CONTROLLER_JOINT_BOSSES)
        cross_prism(boss[0], boss[1]);
}

// Everything cut from the card part: the seat of the deck, the battery bay, the channel of the tongue, the room for a
// finger nail, the lead notch, the inlet slots, the insert holes of the joint (open at the back face) and the head
// recesses and holes of the lower joint screws.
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
    for (recess = CONTROLLER_LOWER_JOINT_RECESSES)
        rod(recess, open_start = true);
    for (hole = CONTROLLER_LOWER_JOINT_HOLES)
        rod(hole, open_start = true, open_end = true);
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
