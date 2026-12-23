// controller_assembly.scad - the controller tray with its board and what is on it, in the row frame of the controller tray
// (X along the row, Y across it, zero on the tray's centreline, Z up from the box floor).
//
// The controller board has the outline, the mounting holes and the place of the driver board. It has the pin header of the
// chain at its -Y edge and no socket. The push button and the light sensor sit in the deck.
//
// Parameters (override with -D name=value):
//   part   "all", or the name of one part to export:
//          controller_tray_back_body, controller_tray_front_body, controller_board, controller_components,
//          controller_header, controller_joints, controller_inserts, controller_screws, controller_button,
//          controller_sensor

include <dimensions.scad>
include <lib/colors.scad>
use <lib/common.scad>
use <lib/controller_tray.scad>
use <lib/driver_board.scad>
use <lib/small_parts.scad>

part = "all";

selected("controller_tray_back_body") color(BODY_COLOR) controller_tray_back_body();
selected("controller_tray_front_body") color(BODY_COLOR) controller_tray_front_body();
selected("controller_board") color(BOARD_COLOR) driver_board_plate();
selected("controller_components") color(DRIVER_COMPONENT_COLOR) driver_board_components(CONTROLLER_BOARD_COMPONENTS);
selected("controller_header") color(CHAIN_COLOR) chain_header_body();
selected("controller_joints") color(JOINT_COLOR) for (joint = CONTROLLER_JOINT_RODS) rod(joint);
selected("controller_inserts") color(INSERT_COLOR) inserts(FASTENERS_DRIVER);
selected("controller_screws") color(SCREW_COLOR) screws(FASTENERS_DRIVER);
selected("controller_button") color(CHAIN_COLOR) for (button = CONTROLLER_BUTTONS) { rod(button[0]); rod(button[1]); }
selected("controller_sensor") color(LED_COLOR) rod(CONTROLLER_SENSOR);

// Whether the named part is rendered ("all" renders everything).
module selected(name) {
    if (part == "all" || part == name) children();
}
