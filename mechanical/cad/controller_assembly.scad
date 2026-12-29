// controller_assembly.scad - the controller tray with its board and what is on it, in the row frame of the controller tray
// (X along the row, Y across it, zero on the tray's centreline, Z up from the box floor).
//
// The controller board has the outline, the mounting holes and the place of the driver board. It has the pin header of the
// chain at its -Y edge and no socket. The push button and the light sensor sit in the deck; the PowerBoost stands in front
// of the compartment wall under the deck and the battery leans in its bay behind the slanted wall.
//
// Parameters (override with -D name=value):
//   part   "all", or the name of one part to export:
//          controller_tray_back_body, controller_tray_middle_body, controller_tray_front_body, controller_board,
//          controller_components, controller_header, controller_joints, controller_inserts, controller_screws,
//          controller_button, controller_sensor, controller_battery, controller_battery_lead, controller_battery_plug,
//          controller_powerboost, controller_powerboost_parts, controller_powerboost_screws,
//          controller_powerboost_inserts, controller_powerboost_joints, controller_joint_inserts,
//          controller_joint_screws, controller_lower_joint_inserts, controller_lower_joint_screws,
//          controller_program_socket

include <dimensions.scad>
include <lib/colors.scad>
use <lib/common.scad>
use <lib/controller_tray.scad>
use <lib/driver_board.scad>
use <lib/small_parts.scad>

part = "all";

selected("controller_tray_back_body") color(BODY_COLOR) controller_tray_back_body();
selected("controller_tray_middle_body") color(BODY_COLOR) controller_tray_middle_body();
selected("controller_tray_front_body") color(BODY_COLOR) controller_tray_front_body();
selected("controller_board") color(BOARD_COLOR) driver_board_plate();
selected("controller_components") color(DRIVER_COMPONENT_COLOR) {
    driver_board_components(CONTROLLER_BOARD_COMPONENTS);
    for (header_box = CONTROLLER_PROGRAM_HEADER_BOXES) box_of(header_box);
}
selected("controller_header") color(CHAIN_COLOR) chain_header_body();
selected("controller_joints") color(JOINT_COLOR) for (joint = CONTROLLER_JOINT_RODS) rod(joint);
selected("controller_inserts") color(INSERT_COLOR) inserts(FASTENERS_DRIVER);
selected("controller_screws") color(SCREW_COLOR) screws(FASTENERS_DRIVER);
selected("controller_button") color(CHAIN_COLOR) { rod(CONTROLLER_BUTTON[0]); rod(CONTROLLER_BUTTON[1]); }
selected("controller_sensor") color(LED_COLOR) rod(CONTROLLER_SENSOR);
selected("controller_battery") color(BOARD_COLOR) controller_battery();
selected("controller_battery_lead") color(CHAIN_COLOR) controller_battery_lead();
selected("controller_battery_plug") color(CHAIN_COLOR) box_of(CONTROLLER_PLUG_BOX);
selected("controller_powerboost") color(BOARD_COLOR) powerboost_plate();
selected("controller_powerboost_parts") color(DRIVER_COMPONENT_COLOR)
    for (part_box = POWERBOOST_COMPONENT_BOXES) box_of(part_box);
selected("controller_powerboost_screws") color(SCREW_COLOR) for (screw_part = POWERBOOST_SCREW_RODS) rod(screw_part);
selected("controller_powerboost_inserts") color(INSERT_COLOR)
    for (insert = CONTROLLER_BOSS_INSERTS) tube(insert, SCREW_DIAMETER);
selected("controller_powerboost_joints") color(JOINT_COLOR) for (joint = POWERBOOST_JOINT_RODS) rod(joint);
selected("controller_joint_inserts") color(INSERT_COLOR)
    for (insert = CONTROLLER_JOINT_INSERTS) tube(insert, SCREW_DIAMETER);
selected("controller_joint_screws") color(SCREW_COLOR) for (screw_part = CONTROLLER_JOINT_SCREWS) rod(screw_part);
selected("controller_lower_joint_inserts") color(INSERT_COLOR)
    for (insert = CONTROLLER_LOWER_JOINT_INSERTS) tube(insert, SCREW_DIAMETER);
selected("controller_lower_joint_screws") color(SCREW_COLOR)
    for (screw_part = CONTROLLER_LOWER_JOINT_SCREWS) rod(screw_part);
selected("controller_program_socket") color(CHAIN_COLOR) difference() {
    box_of(CONTROLLER_PROGRAM_SOCKET[0]);
    for (bore = CONTROLLER_PROGRAM_SOCKET[1]) box_of(bore);
}

// The battery pack: one obround sleeve, hollow at both ends down to its insulating inserts.
module controller_battery() {
    difference() {
        profile_prism(CONTROLLER_BATTERY_SECTION, CONTROLLER_BATTERY_Y_SPAN[0], CONTROLLER_BATTERY_Y_SPAN[1]);
        profile_prism(CONTROLLER_BATTERY_INSERT_SECTION, CONTROLLER_BATTERY_RECESS_SPANS[0][0] - CUTTER_EPSILON,
                      CONTROLLER_BATTERY_RECESS_SPANS[0][1]);
        profile_prism(CONTROLLER_BATTERY_INSERT_SECTION, CONTROLLER_BATTERY_RECESS_SPANS[1][0],
                      CONTROLLER_BATTERY_RECESS_SPANS[1][1] + CUTTER_EPSILON);
    }
}

// The battery lead: the two runs on the pack and the free run to the plug.
module controller_battery_lead() {
    for (run = CONTROLLER_BATTERY_LEAD_BOXES)
        profile_prism(run[0], run[1][0], run[1][1]);
    for (index = [0 : len(CONTROLLER_BATTERY_LEAD_PATH) - 2])
        hull() {
            translate(CONTROLLER_BATTERY_LEAD_PATH[index]) cube(CONTROLLER_BATTERY_LEAD_NODE, center = true);
            translate(CONTROLLER_BATTERY_LEAD_PATH[index + 1]) cube(CONTROLLER_BATTERY_LEAD_NODE, center = true);
        }
}

// The board of the PowerBoost with its four screw holes.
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
