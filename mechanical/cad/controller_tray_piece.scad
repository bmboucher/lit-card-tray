// controller_tray_piece.scad - one printable piece of the controller tray, in the print frame (its row frame: Z = 0 is the
// box floor).
//
// The controller tray is printed in two pieces, a back (controller board end) and a front half of the body. It has no light
// pipes. Each piece stands on the bed the same way it stands on the box floor.
//
// Parameters:
//   piece   "back" or "front"
//
// The project exports both pieces with:  .venv\Scripts\python.exe -m lit_card_tray.mechanical.export

include <dimensions.scad>
include <lib/colors.scad>
use <lib/controller_tray.scad>

piece = "back";

color(BODY_COLOR) {
    if (piece == "back") controller_tray_back_body(); else controller_tray_front_body();
}
