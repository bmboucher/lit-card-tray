// tray_piece.scad - one printable piece of the tray, in the print frame (the row frame: Z = 0 is the box floor).
//
// The tray is printed in four pieces: a back (driver end) and a front (far end) half of the body and of the
// light pipes. The body and the light pipes of one half share one origin, so a slicer can load them as two
// parts of one object.
//
// Each body piece stands on the bed on its rails (the foot under the side walls and across the tray), the
// same way it stands on the box floor, so the print frame is the row frame and nothing is shifted. The
// floor of the tray between the rails is BODY_BOTTOM_Z above the bed and needs support there.
//
// Parameters:
//   piece   "back" (driver end) or "front" (far end)
//   part    "body", "light_pipes", or "both" (body and light pipes in two colours, for viewing)
//
// Opened with its defaults it shows the back body with its light pipes. To export one piece, name the file
// after the pieces of the project: tray_<piece>_body, tray_<piece>_light_pipes.
//
// Command line examples. Git Bash keeps the quotes inside single quotes:
//   openscad -o tray_back_body.3mf -D 'piece="back"' -D 'part="body"' tray_piece.scad
// Windows PowerShell 5.1 drops the inner quotes, so escape them there:
//   openscad -o tray_back_body.3mf -D 'piece=\"back\"' -D 'part=\"body\"' tray_piece.scad
// The project exports all four pieces with:  .venv\Scripts\python.exe -m lit_card_tray.mechanical.export

include <dimensions.scad>
include <lib/colors.scad>
use <lib/tray.scad>

piece = "back";
part = "both";

if (part == "body" || part == "both")
    color(BODY_COLOR) {
        if (piece == "back") tray_back_body(); else tray_front_body();
    }
if (part == "light_pipes" || part == "both")
    color(LIGHT_PIPE_COLOR) {
        if (piece == "back") tray_back_light_pipes(); else tray_front_light_pipes();
    }
