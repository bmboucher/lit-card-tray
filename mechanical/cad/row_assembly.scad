// row_assembly.scad - one complete card row in the row frame (X, Y, Z).
//
//   X runs along the row from the inside face of the driver-end box wall,
//   Y runs across the row (zero on its centreline),
//   Z is up from the box floor.
//
// From the floor up: the tray (two printed pieces) stands on the box floor on its rails, which are printed as
// part of the tray. The 24 acrylic divider sheets slide into their grooves from above. The two LED boards (identical, A at the driver end and B at the far end) are screwed up
// against the underside of the tray's floor between the rails, with six M2 screws each coming from below into
// heat-set inserts in the floor; they hang clear of the box floor and do not carry the tray. The driver board
// stands behind the back block on four lugs, with its components toward the box wall, and four screws from
// the back. Two chain connectors on the driver board, a socket at its +Y edge and a pin header at its -Y edge
// (pins pointing toward -Y), pass through notches in the side walls and join the driver board of the
// neighbouring row. Four solder links join the two LED boards across the seam, and eight wires join J4 on the
// driver board to the back-end pads of LED board A.
//
// Parameters (override with -D name=value):
//   part             "all", or the name of one part to export (see PART NAMES)
//   show_cards       show the card stacks
//   show_box         show the box floor and end walls
//   show_lid         show the lid
//   show_neighbours  also draw, one row pitch to each side (Y = +ROW_PITCH and Y = -ROW_PITCH), the back piece of
//                    the tray body, the driver board with its components and its chain connectors of the
//                    neighbouring rows, so that the mated connectors can be looked at
//   explode          spacing between layers in mm (0 = assembled); the layers also move apart along X
//
// PART NAMES
//   tray_back_body, tray_front_body,
//   sheet_00 ... sheet_23 (the acrylic divider over the LEDs of that row slot),
//   led_board_a, leds_a, resistors_a, pads_a   (and the same with _b),
//   inserts_a, screws_a   (and the same with _b; the 6 inserts and 6 screws of that LED board),
//   seam_links, driver_wires,
//   driver_board, driver_components, driver_link_pads, chain_socket, chain_header, chain_joints,
//   inserts_driver, screws_driver,
//   card_00 ... card_23 (row slot number; empty slots have no card),
//   box_floor, box_wall_driver_end, box_wall_far_end, box_lid

include <dimensions.scad>
include <lib/colors.scad>
use <lib/tray.scad>
use <lib/led_board.scad>
use <lib/driver_board.scad>
use <lib/small_parts.scad>
use <lib/box.scad>

part = "all";
show_cards = true;
show_box = true;
show_lid = true;
show_neighbours = false;
explode = 0;

// Explode layers, from the bottom: box, LED screws, boards, trays, sheets, cards, lid.
LAYER_BOX = -3;
LAYER_SCREWS = -2;
LAYER_BOARDS = -1;
LAYER_TRAYS = 1;
LAYER_SHEETS = 2;
LAYER_CARDS = 3;
LAYER_LID = 4;

// Explode shift along X, in units of `explode`: the back half toward the driver end, the front half away
// from it, the driver board group and its end wall further back.
SHIFT_BACK = -0.5;
SHIFT_FRONT = 0.5;
SHIFT_DRIVER = -1.5;
SHIFT_DRIVER_SCREWS = -2.0;
SHIFT_DRIVER_WALL = -3.0;
SHIFT_FAR_WALL = 1.5;

// ------------------------------------------------------------ assembly ---

placed(LAYER_TRAYS, SHIFT_BACK) {
    selected("tray_back_body") color(BODY_COLOR) tray_back_body();
    selected("inserts_a") color(INSERT_COLOR) inserts(FASTENERS_BOARD_A);
}
placed(LAYER_TRAYS, SHIFT_FRONT) {
    selected("tray_front_body") color(BODY_COLOR) tray_front_body();
    selected("inserts_b") color(INSERT_COLOR) inserts(FASTENERS_BOARD_B);
}
placed(LAYER_TRAYS, SHIFT_BACK)
    selected("inserts_driver") color(INSERT_COLOR) inserts(FASTENERS_DRIVER);

placed(LAYER_BOARDS, SHIFT_BACK) board_in_row(BOARD_A_ORIGIN_X, "a");
placed(LAYER_BOARDS, SHIFT_FRONT) board_in_row(BOARD_B_ORIGIN_X, "b");
placed(LAYER_BOARDS, 0) selected("seam_links") color(LINK_COLOR) seam_links();
placed(LAYER_SCREWS, SHIFT_BACK) selected("screws_a") color(SCREW_COLOR) screws(FASTENERS_BOARD_A);
placed(LAYER_SCREWS, SHIFT_FRONT) selected("screws_b") color(SCREW_COLOR) screws(FASTENERS_BOARD_B);

// The wires run under LED board A and are soldered to it, so they travel with it.
placed(LAYER_BOARDS, SHIFT_BACK) selected("driver_wires") color(WIRE_COLOR) driver_wires();

placed(LAYER_BOARDS, SHIFT_DRIVER) driver_board_parts();
placed(LAYER_BOARDS, SHIFT_DRIVER_SCREWS)
    selected("screws_driver") color(SCREW_COLOR) screws(FASTENERS_DRIVER);

// The neighbouring rows (drawn only with show_neighbours; never part of a named part).
if (show_neighbours && part == "all")
    for (offset = [-ROW_PITCH, ROW_PITCH])
        translate([0, offset, 0]) {
            placed(LAYER_TRAYS, SHIFT_BACK) color(BODY_COLOR) tray_back_body();
            placed(LAYER_BOARDS, SHIFT_DRIVER) driver_board_parts();
        }

for (slot_index = [0 : SLOTS_PER_ROW - 1])
    placed(LAYER_SHEETS, slot_index < SPLIT_DIVIDER_INDEX ? SHIFT_BACK : SHIFT_FRONT)
        selected(sheet_name(slot_index)) color(SHEET_COLOR) divider_sheet(slot_index);

if (show_cards)
    for (slot_index = [0 : SLOTS_PER_ROW - 1])
        if (!is_empty_slot(slot_index))
            placed(LAYER_CARDS, slot_index < SPLIT_DIVIDER_INDEX ? SHIFT_BACK : SHIFT_FRONT)
                selected(card_name(slot_index)) color(CARD_COLOR) card_stack(slot_index);

if (show_box) {
    placed(LAYER_BOX, 0) selected("box_floor") color(BOX_COLOR) box_floor();
    placed(LAYER_BOX, SHIFT_DRIVER_WALL) selected("box_wall_driver_end") color(BOX_COLOR) box_end_wall(0);
    placed(LAYER_BOX, SHIFT_FAR_WALL) selected("box_wall_far_end") color(BOX_COLOR) box_end_wall(1);
}

if (show_lid)
    placed(LAYER_LID, 0) selected("box_lid") color(LID_COLOR) box_lid();

// ------------------------------------------------------------- helpers ---

// Whether the named part is rendered ("all" renders everything).
module selected(name) {
    if (part == "all" || part == name) children();
}

// Lifts its children to an explode layer and shifts them along X by a multiple of `explode`.
module placed(layer, shift) {
    translate([shift * explode, 0, layer * explode]) children();
}

function is_empty_slot(row_slot) = len([for (empty = EMPTY_ROW_SLOTS) if (empty == row_slot) empty]) > 0;

function card_name(row_slot) = str("card_", row_slot < 10 ? "0" : "", row_slot);
function sheet_name(row_slot) = str("sheet_", row_slot < 10 ? "0" : "", row_slot);

// An LED board with everything on it, placed in the row: the frame is translated to the board's back
// edge and lifted to the board's back face. Both boards are placed by translation only.
module board_in_row(origin_x, suffix) {
    translate([origin_x, 0, LED_BOARD_BOTTOM_Z]) {
        selected(str("led_board_", suffix)) color(BOARD_COLOR) led_board_plate();
        selected(str("leds_", suffix)) color(LED_COLOR) led_board_leds();
        selected(str("resistors_", suffix)) color(RESISTOR_COLOR) led_board_resistors();
        selected(str("pads_", suffix)) color(PAD_COLOR) led_board_pads();
    }
}

// The driver board with everything on it (row frame).
module driver_board_parts() {
    selected("driver_board") color(BOARD_COLOR) driver_board_plate();
    selected("driver_components") color(DRIVER_COMPONENT_COLOR) driver_board_components();
    selected("driver_link_pads") color(PAD_COLOR) driver_board_link_pads();
    selected("chain_socket") color(CHAIN_COLOR) chain_socket_body();
    selected("chain_header") color(CHAIN_COLOR) chain_header_body();
    selected("chain_joints") color(JOINT_COLOR) chain_joint_room();
}
