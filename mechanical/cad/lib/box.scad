// box.scad - the modelled box: floor, two end walls and the lid, in the row frame (X, Y, Z).
//
// Only one row's width of the box is modelled (ROW_PITCH across Y).

include <../dimensions.scad>
use <common.scad>

// Floor plate under the row, from the outside of one end wall to the other.
module box_floor() {
    block([-BOX_WALL_THICKNESS, BOX_INNER_LENGTH + BOX_WALL_THICKNESS],
          [-ROW_PITCH / 2, ROW_PITCH / 2],
          [-BOX_FLOOR_THICKNESS, 0]);
}

// The end wall next to the driver board (side 0) or the far end wall (side 1).
module box_end_wall(side) {
    wall_x_span = (side == 0)
        ? [-BOX_WALL_THICKNESS, 0]
        : [BOX_INNER_LENGTH, BOX_INNER_LENGTH + BOX_WALL_THICKNESS];
    block(wall_x_span, [-ROW_PITCH / 2, ROW_PITCH / 2], [0, BOX_INNER_HEIGHT]);
}

// The closed lid, resting on the end walls.
module box_lid() {
    block([-BOX_WALL_THICKNESS, BOX_INNER_LENGTH + BOX_WALL_THICKNESS],
          [-ROW_PITCH / 2, ROW_PITCH / 2],
          [BOX_INNER_HEIGHT, BOX_INNER_HEIGHT + BOX_LID_THICKNESS]);
}
