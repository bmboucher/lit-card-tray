// tray_piece.scad - one printable piece of the tray, in the print frame (the row frame: Z = 0 is the box floor).
//
// The tray is printed in two pieces: a back (driver end) and a front (far end) half. The divider sheets
// are laser cut from acrylic and are not printed.
//
// Each piece stands on the bed on its rails (the foot under the side walls and across the tray), the
// same way it stands on the box floor, so the print frame is the row frame and nothing is shifted. The
// floor of the tray between the rails is BODY_BOTTOM_Z above the bed and needs support there.
//
// Parameters:
//   piece   "back" (driver end) or "front" (far end)
//
// Opened with its defaults it shows the back piece. To export one piece, name the file after the pieces of
// the project: tray_<piece>_body.
//
// Command line examples. Git Bash keeps the quotes inside single quotes:
//   openscad -o tray_back_body.3mf -D 'piece="back"' tray_piece.scad
// Windows PowerShell 5.1 drops the inner quotes, so escape them there:
//   openscad -o tray_back_body.3mf -D 'piece=\"back\"' tray_piece.scad
// The project exports both pieces with:  .venv\Scripts\python.exe -m lit_card_tray.mechanical.export

include <dimensions.scad>
include <lib/colors.scad>
use <lib/tray.scad>

piece = "back";

color(BODY_COLOR) {
    if (piece == "back") tray_back_body(); else tray_front_body();
}
