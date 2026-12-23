// tray.scad - the leaning-slot tray and its two printed pieces, in the row frame (X, Y, Z).
//
// The tray is designed as one shape: a back block, a floor zone and 23 leaning dividers between two side
// walls, a solid front block, a hollow under the first divider, and a closed driver compartment in the
// back block. Under the floor zone's underside (Z = BODY_BOTTOM_Z) it has a foot of rails and foot blocks
// (nine boxes) that stand on the box floor (Z = 0): a rail under each side wall (beside the driver
// compartment only as thick as the thinner walls there), rails across the tray under the compartment wall,
// behind the LED board compartment, and at its front end, and two foot blocks in the open space between
// the driver board and the board rail, which give the print more contact with the bed. The back end has no rail across it: the
// wire passage between the foot blocks is open from the back end to the LED boards. The two rails under the
// compartment wall and at the back of the LED board compartment have a gap for the wire window, as wide as
// the passage. The two lower lugs of the driver board reach down to the box floor. Two connector notches go
// through the side walls beside the driver compartment, and two solder reliefs go through the compartment
// wall behind the rows of holes of the chain connectors. The shape is cut into two pieces at the rear face of divider D_12.
// Each piece has an opaque BODY and translucent LIGHT PIPES (the tile of each slot and the seat ramp on it).
//
// The cards lean toward -X.
//
// Every solid is a cube, a cylinder or a polyhedron with the exact points of dimensions.scad (see
// common.scad), so faces that are nominally in one plane are in one plane. The part above the rails is
// built and cut first (its cutters may reach CUTTER_EPSILON below Z = BODY_BOTTOM_Z, past the underside
// of the floor), and the rails are added afterwards, so no cutter bites into them.

include <../dimensions.scad>
use <common.scad>

// ---------------------------------------------------------------- public ---

// The opaque body of the whole tray, before it is cut into pieces: the body above the rails and the rails.
module tray_body() {
    union() {
        body_above_rails();
        tray_rails();
    }
}

// Everything of the body except the rails (the lower lugs reach down to the box floor).
module body_above_rails() {
    difference() {
        union() {
            difference() {
                union() {
                    difference() {
                        interior_solid();
                        interior_cutters();
                    }
                    side_walls();
                }
                compartment_cutter();
            }
            driver_lugs();
        }
        late_cutters();
    }
}

// The translucent light pipes of the given slots of the whole tray.
module tray_light_pipes(slots) {
    for (slot_index = slots)
        profile_prism(LIGHT_PIPE_PROFILES[slot_index], -INNER_HALF_WIDTH, INNER_HALF_WIDTH);
}

// Everything behind the cut surface between the two pieces (the back piece's cut, JOINT_GAP behind the front's).
module back_region() {
    loft(BACK_CUT_RINGS, CUT_LEVELS);
}

// Everything in front of the cut surface. It is built as its own solid, so the front piece is an
// intersection like the back piece: the preview draws a difference with the back region wrongly from below.
module front_region() {
    loft(FRONT_CUT_RINGS, CUT_LEVELS);
}

// The back piece (driver end): everything behind the cut.
module tray_back_body() {
    intersection() {
        tray_body();
        back_region();
    }
}

module tray_back_light_pipes() {
    intersection() {
        tray_light_pipes(BACK_PIECE_SLOTS);
        back_region();
    }
}

// The front piece (far end): everything in front of the cut.
module tray_front_body() {
    intersection() {
        tray_body();
        front_region();
    }
}

module tray_front_light_pipes() {
    intersection() {
        tray_light_pipes(FRONT_PIECE_SLOTS);
        front_region();
    }
}

// --------------------------------------------------------------- the body ---

// Back block, floor zone, dividers D_1 to D_23 and front block, between the side walls.
module interior_solid() {
    profile_prism(BACK_BLOCK_PROFILE, -INNER_HALF_WIDTH, INNER_HALF_WIDTH);
    block(FLOOR_ZONE_X_SPAN, [-INNER_HALF_WIDTH, INNER_HALF_WIDTH], [BODY_BOTTOM_Z, CARD_SEAT_Z]);
    for (outline = DIVIDER_PROFILES)
        profile_prism(outline, -INNER_HALF_WIDTH, INNER_HALF_WIDTH);
    profile_prism(FRONT_BLOCK_PROFILE, -INNER_HALF_WIDTH, INNER_HALF_WIDTH);
}

// Both long side walls, full length.
module side_walls() {
    for (y_span = both_sides(INNER_HALF_WIDTH, HALF_WIDTH))
        block([TRAY_START_X, TRAY_END_X], y_span, [BODY_BOTTOM_Z, WALL_TOP_Z]);
}

// ---------------------------------------------------------------- cutters ---

// What is cut out of the interior: the pockets of the light pipes, the LED cavities, the hollow and the
// insert holes of the LED boards. They reach past the side faces of the interior, which have no walls yet.
module interior_cutters() {
    reach = INNER_HALF_WIDTH + CUTTER_EPSILON;
    for (span = TILE_X_SPANS)
        block(span, [-reach, reach], [RIB_TOP_Z, CARD_SEAT_Z]);
    // Each cavity reaches CUTTER_EPSILON up into the pocket of its light pipe, so that the two cutters overlap.
    for (span = CAVITY_X_SPANS)
        block(span, [-LED_CAVITY_WIDTH / 2, LED_CAVITY_WIDTH / 2],
              [BODY_BOTTOM_Z - CUTTER_EPSILON, RIB_TOP_Z + CUTTER_EPSILON]);
    profile_prism(HOLLOW_CUTTER_PROFILE, -reach, reach);
    for (hole = LED_INSERT_HOLES)
        rod(hole, open_start = true);
}

// The driver compartment, open at the back face and at the underside. It is wider than the interior,
// so the side walls are thinner beside it.
module compartment_cutter() {
    profile_prism(COMPARTMENT_CUTTER_PROFILE, -DRIVER_COMPARTMENT_HALF_WIDTH, DRIVER_COMPARTMENT_HALF_WIDTH);
}

// The four lugs that seat the driver board. An upper lug has a 45 degree gusset under it.
module driver_lugs() {
    for (lug = LUGS) {
        box_of(lug[0]);
        if (len(lug[1]) > 0)
            profile_prism(lug[1], lug[0][1][0], lug[0][1][1]);
    }
}

// The foot of the tray: the rails and the foot blocks (nine boxes) on the box floor (side rails, rails
// beside the driver compartment, front, board and wall rails, two foot blocks), minus the wire gaps of the
// board rail and the wall rail.
// The gaps cut the rails alone, so their cutters may reach past the rails in every direction.
module tray_rails() {
    difference() {
        union() {
            for (rail = RAIL_SOLIDS)
                box_of(rail);
        }
        for (gap = RAIL_GAP_CUTTERS)
            box_of(gap);
    }
}

// What is cut out after the lugs are added: the driver board insert holes, the wire window, the two
// connector notches and the two solder reliefs. The notches go through the side walls with overshoot on
// both faces and at the back end; the reliefs end exactly at the front face of the compartment wall.
module late_cutters() {
    for (hole = DRIVER_SCREW_HOLES)
        rod(hole, open_start = true, open_end = true);
    block([WIRE_WINDOW[0][0] - CUTTER_EPSILON, WIRE_WINDOW[0][1] + CUTTER_EPSILON],
          WIRE_WINDOW[1],
          [WIRE_WINDOW[2][0] - CUTTER_EPSILON, WIRE_WINDOW[2][1]]);
    for (y_span = CONNECTOR_NOTCH_Y_SPANS)
        profile_prism(CONNECTOR_NOTCH_CUTTER_PROFILE, y_span[0], y_span[1]);
    for (relief = SOLDER_RELIEF_CUTTERS)
        box_of(relief);
}
