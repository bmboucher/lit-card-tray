// controller_assembly.scad - the controller tray with its board and what is on it, in the row frame of the controller tray
// (X along the row, Y across it, zero on the tray's centreline, Z up from the box floor).
//
// The controller board has the outline, the mounting holes and the place of the driver board. It has the pin header of the
// chain at its -Y edge and no socket. The push button and the light sensor sit in the deck; the PowerBoost stands in the
// control chamber and the battery in its bay.
//
// Parameters (override with -D name=value):
//   part   "all", or the name of one part to export:
//          controller_tray_back_body, controller_tray_front_body, controller_board, controller_components,
//          controller_header, controller_joints, controller_inserts, controller_screws, controller_button,
//          controller_sensor, controller_battery, controller_battery_plug, controller_powerboost,
//          controller_powerboost_parts, controller_powerboost_screws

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
selected("controller_button") color(CHAIN_COLOR) { rod(CONTROLLER_BUTTON[0]); rod(CONTROLLER_BUTTON[1]); }
selected("controller_sensor") color(LED_COLOR) rod(CONTROLLER_SENSOR);
selected("controller_battery") color(BOARD_COLOR) controller_battery();
selected("controller_battery_plug") color(CHAIN_COLOR) box_of(CONTROLLER_PLUG_BOX);
selected("controller_powerboost") color(BOARD_COLOR) powerboost_plate();
selected("controller_powerboost_parts") color(DRIVER_COMPONENT_COLOR)
    for (part_box = POWERBOOST_COMPONENT_BOXES) box_of(part_box);
selected("controller_powerboost_screws") color(SCREW_COLOR) for (screw_part = POWERBOOST_SCREW_RODS) rod(screw_part);

// The battery: its two cells (axes along Y), the flat web between them and the lead at its +Y end.
module controller_battery() {
    for (cell = CONTROLLER_BATTERY_CELLS)
        translate(cell[0])
            rotate([-90, 0, 0])
                cylinder(d = cell[1], h = cell[2], $fn = ROUND_FACETS);
    for (part_box = CONTROLLER_BATTERY_BOXES)
        box_of(part_box);
}

// The board of the PowerBoost with its two mounting holes.
module powerboost_plate() {
    difference() {
        box_of(POWERBOOST_PLATE_BOX);
        for (hole = POWERBOOST_PLATE_HOLES) rod(hole, open_start = true, open_end = true);
    }
}

// Whether the named part is rendered ("all" renders everything).
module selected(name) {
    if (part == "all" || part == name) children();
}
