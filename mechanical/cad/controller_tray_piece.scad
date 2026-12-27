// controller_tray_piece.scad - one printable piece of the controller tray, in the print frame (its row frame: Z = 0 is the
// box floor).
//
// The controller tray is printed in three pieces: back (controller board end), middle and front. It has no light
// pipes. Each piece stands on the bed the same way it stands on the box floor.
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
    if (piece == "back") controller_tray_back_body();
    if (piece == "middle") controller_tray_middle_body();
    if (piece == "front") controller_tray_front_body();
}
