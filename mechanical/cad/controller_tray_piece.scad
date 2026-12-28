// controller_tray_piece.scad - one printable piece of the controller tray, in its print frame (Z = 0 is the print bed).
//
// The controller tray is printed in three pieces: back (controller board end), middle and front. It has no light
// pipes. The middle and front piece stand on the bed the same way they stand on the box floor (print frame = row
// frame); the back piece lies deck down, the top of its deck on the bed.
//
// Parameters:
//   piece   "back", "middle" or "front"
//
// The project exports the three pieces with:  .venv\Scripts\python.exe -m lit_card_tray.mechanical.export

include <dimensions.scad>
include <lib/colors.scad>
use <lib/controller_tray.scad>

piece = "back";

color(BODY_COLOR) {
    // A half turn about X (not a mirror): (x, y, z) -> (x, -y, WALL_TOP_Z - z).
    if (piece == "back")
        multmatrix([[1, 0, 0, 0],
                    [0, -1, 0, 0],
                    [0, 0, -1, WALL_TOP_Z]])
            controller_tray_back_body();
    if (piece == "middle") controller_tray_middle_body();
    if (piece == "front") controller_tray_front_body();
}
