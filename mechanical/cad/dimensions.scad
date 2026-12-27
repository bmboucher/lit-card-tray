// dimensions.scad - GENERATED FILE, DO NOT EDIT BY HAND.
//
// Every dimension used by the OpenSCAD models, taken from lit_card_tray/constants.py
// lit_card_tray/layout and the PCB placement files. To change a dimension, edit constants.py and regenerate:
//     .venv\Scripts\python.exe -m lit_card_tray.mechanical.export
//
// Lengths are millimetres. Spans are [start, end]; points are [first, second] coordinates.
// Frames: row (X, Y, Z), LED board (x, y), driver board (x, y);
// see the docstring of constants.py for their definitions.

// ===== BOX AND CARDS =====

// Interior box dimension along a card row (row frame X).
BOX_INNER_LENGTH = 289.0;

// Interior box dimension across all rows.
BOX_INNER_WIDTH = 473.0;

// Interior box height from floor to the underside of the closed lid.
BOX_INNER_HEIGHT = 93.6;

// Number of card rows across the box.
ROW_COUNT = 7;

// Centre-to-centre spacing of adjacent rows (about 67.57).
ROW_PITCH = 67.571428571;

// Card dimension across the row.
CARD_WIDTH = 59.0;

// Card dimension along its leaning slot.
CARD_HEIGHT = 91.0;

// Thickness of one unsleeved card.
CARD_THICKNESS = 0.3;

// Cards in a typical card pile, used for the fit-check model.
PILE_CARD_COUNT = 10;

// ===== ROW AND TRAY ENVELOPE =====

// Gap between each end of the tray and the box wall.
ROW_END_CLEARANCE = 0.3;

// Total side-to-side slack allowed per row.
ROW_SIDE_CLEARANCE = 0.3;

// Outside width of the tray (ROW_PITCH minus ROW_SIDE_CLEARANCE, rounded down).
TRAY_WIDTH = 67.27;

// Row-frame X of the back end of the tray.
TRAY_START_X = 0.3;

// Row-frame X of the front end of the tray.
TRAY_END_X = 288.7;

// LED boards per row (A at the driver end, B at the far end; identical, placed by translation).
LED_BOARD_COUNT = 2;

// Card slots lit by one LED board, and LED groups on it.
SLOTS_PER_BOARD = 12;

// Card slots in a full row.
SLOTS_PER_ROW = 24;

// ===== LEVELS OF THE TRAY (ROW FRAME Z) =====

// Row-frame Z of the box floor, on which the rails of the tray stand.
BOX_FLOOR_Z = 0.0;

// Row-frame Z of the underside of the LED boards: the clearance above the box floor for screw heads and solder.
LED_BOARD_BOTTOM_Z = 4.0;

// Finished thickness of the LED board: the standard 1.6 mm, at which the boards were ordered.
LED_BOARD_THICKNESS = 1.6;

// Row-frame Z of the underside of the tray's floor and of the tops of the LED boards, and of the tops of the rails of the
// tray (its foot, Z 0 to BODY_BOTTOM_Z).
BODY_BOTTOM_Z = 5.6;

// Height of the cavities that hold the LEDs and resistors, from the body underside to the light tiles: what is left
// between the top of the 1.6 mm LED board and the light tiles, so that the card seat stays at 10.0.
LED_CAVITY_HEIGHT = 3.4;

// Thickness of the translucent tile that forms each slot floor.
LIGHT_TILE_THICKNESS = 1.0;

// Row-frame Z of the back, lowest, edge of each seat: the top of the light tile and the foot of the divider
// behind the slot. The seat itself is a ramp perpendicular to the dividers that rises from there.
CARD_SEAT_Z = 10.0;

// Row-frame Z of the tops of the side walls, dividers and the deck of the front block.
WALL_TOP_Z = 56.0;

// ===== LEANING SLOTS =====

// Angle of the slot faces and of the leaning cards from vertical; card tops lean toward -X.
LEAN_ANGLE = 30.0;

// Clear width of a slot, perpendicular to its leaning faces.
SLOT_THICKNESS = 6.0;

// Centre-to-centre spacing of adjacent slots along X, and the length of a cell.
SLOT_PITCH = 10.0;

// Row-frame X of the centre of the floor of slot 0, at the back of the row; slot k is SLOT_PITCH * k further on.
FIRST_SLOT_CENTER_X = 51.0;

// Row-frame X where the cells begin; cell k holds slot k and is SLOT_PITCH long.
ROW_CELLS_START_X = 46.0;

// Unsleeved cards that fill a slot (SLOT_THICKNESS divided by CARD_THICKNESS).
FULL_SLOT_CARD_COUNT = 20;

// Thickness of each long side wall; thick enough for the joint keys.
SIDE_WALL_THICKNESS = 3.4;

// Clear width between the side walls (60.47).
POCKET_WIDTH = 60.47;

// ===== FLOOR, LIGHT TILES AND LED CAVITIES =====

// Length along X of the cavity under each slot that holds the LEDs, resistors and rails.
LED_CAVITY_LENGTH = 4.0;

// Width across the row of each LED cavity.
LED_CAVITY_WIDTH = 58.4;

// Thickness of the printed bridge that roofs the hollow under the first divider.
HOLLOW_ROOF_THICKNESS = 2.0;

// ===== RIM AND BOARD COMPARTMENT =====

// Gap between the first and last cell and the rails of the tray that close the LED board compartment.
BOARD_COMPARTMENT_END_CLEARANCE = 0.9;

// Length along X of the rail at the back end of the board compartment (the board rail), which is part of the tray.
CROSS_RAIL_WIDTH = 1.6;

// Half-width across the row of the wire window in the compartment wall and of the wire gaps (full height of the rail)
// in the board rail and the wall rail of the tray.
WIRE_WINDOW_HALF_WIDTH = 10.5;

// Row-frame Z of the top of the wire window in the compartment wall.
WIRE_WINDOW_TOP_Z = 10.0;

// Gap between the top of the foot blocks (the two blocks on the box floor between the driver board and the board
// rail, which give the print more contact with the bed) and the bottom edge of the driver board.
FOOT_BLOCK_BOARD_CLEARANCE = 0.5;

// ===== HEAT-SET INSERTS AND SCREWS (M2) =====

// Diameter of the holes in the tray for the M2 heat-set inserts (and of an installed insert).
INSERT_HOLE_DIAMETER = 3.2;

// Length of an M2 heat-set insert.
INSERT_LENGTH = 3.0;

// Depth of the insert holes in the underside of the tray ribs: the length of the insert and 0.2 beyond it. The ribs
// are only LED_CAVITY_HEIGHT high, so a hole this deep ends 0.2 below the light tiles.
LED_INSERT_HOLE_DEPTH = 3.2;

// Thread diameter of the M2 screws.
SCREW_DIAMETER = 2.0;

// Length of an M2 screw under the head.
SCREW_LENGTH = 4.0;

// Largest height of the pan or button head of a screw.
SCREW_HEAD_HEIGHT = 1.6;

// Largest diameter of the head of a screw.
SCREW_HEAD_DIAMETER = 4.0;

// Diameter of the unplated screw holes in both PCBs.
MOUNT_HOLE_DIAMETER = 2.6;

// Index within a board of the cell boundaries (counted from the board's back edge) where its three screws are.
LED_SCREW_CELLS = [1, 6, 11];

// Distance from the centreline of the LED board screws (there are two at each position).
LED_SCREW_Y = 20.0;

// ===== SPLIT OF THE TRAY INTO PRINTED PIECES =====

// Index of the divider whose rear face is the cut between the back and the front piece of the body.
SPLIT_DIVIDER_INDEX = 12;

// How far the trapezoid key in each side wall reaches forward past the cut (flanks at 45 degrees). The key is centred
// in the wall and the cut is flat on each side of it (the shoulder, ``joints.key_shoulder_width``).
JOINT_KEY_DEPTH = 0.6;

// Width across the wall of the flat tip of the key.
JOINT_KEY_TIP_WIDTH = 1.0;

// Clearance between the two pieces: the back piece's cut is this far toward -X.
JOINT_GAP = 0.1;

// ===== LED BOARD =====

// LED board dimension across the row.
LED_BOARD_WIDTH = 59.5;

// Gap between each end of an LED board and the end of its 12 cells.
LED_BOARD_END_INSET = 0.1;

// LED board dimension along the row (119.8).
LED_BOARD_LENGTH = 119.8;

// Outline corner radius of the LED board.
LED_BOARD_CORNER_RADIUS = 0.5;

// LEDs (each with its own series resistor) lighting one slot.
LEDS_PER_SLOT = 3;

// Charlieplex lines per LED board; four lines address twelve slots.
CHARLIEPLEX_LINE_COUNT = 4;

// LED board frame x of the first slot; the slots follow at SLOT_PITCH.
LED_BOARD_FIRST_SLOT_X = 4.9;

// y coordinates of the three LEDs under each slot.
LED_Y_POSITIONS = [-20.5, 0.0, 20.5];

// Offset along y of each series resistor centre from its LED centre. Both lie along y
// (anode toward -y, cathode toward +y), so the LED cathode pad and the resistor's near pad are neighbours.
RESISTOR_OFFSET_Y = 3.0;

// Distance along x of each slot's anode rail (toward the back edge) and cathode rail from the slot centre.
RAIL_OFFSET_X = 1.2;

// Pitch of the solder pads along both short edges of the LED board.
EDGE_PAD_PITCH = 2.54;

// Prefix of the net names of an LED board's own charlieplex lines (L0 to L3).
LINE_NET_PREFIX = "L";

// Prefix of the net names of the lines an LED board passes through to the next board (P0 to P3).
PASS_NET_PREFIX = "P";

// Net on each back-end solder pad in order of decreasing y (from +Y to -Y in the row frame). L0-L3 are this board's
// own charlieplex lines and P0-P3 are passed through to the front end.
BACK_END_PAD_NAMES = ["L0", "P0", "L1", "P1", "L2", "P2", "L3", "P3"];

// Net on each front-end solder pad. Pad Pk lies at the y of the back-end pad Lk, so it faces the next board's Lk.
FRONT_END_PAD_NAMES = ["P0", "P1", "P2", "P3"];

// y coordinates of the back-end solder pads, in the same order as BACK_END_PAD_NAMES (8.89 down to -8.89).
EDGE_PAD_Y_POSITIONS = [8.89, 6.35, 3.81, 1.27, -1.27, -3.81, -6.35, -8.89];

// Width along y of each edge solder pad (back copper layer only).
EDGE_PAD_WIDTH = 1.9;

// Length along x of each edge solder pad.
EDGE_PAD_LENGTH = 2.0;

// Distance from the board edge to the start of each edge solder pad.
EDGE_PAD_PULLBACK = 0.3;

// Radius around an LED board mounting hole centre kept free of copper on the front layer.
LED_HOLE_FRONT_KEEPOUT_RADIUS = 1.6;

// Radius around an LED board mounting hole centre kept free of copper on the back layer (the screw head).
LED_HOLE_BACK_KEEPOUT_RADIUS = 2.5;

// Distance from a 0603 part centre to each pad centre (envelope of KiCad's
// R_0603_1608Metric and LED_0603_1608Metric land patterns).
CHIP_0603_PAD_CENTER_OFFSET = 0.825;

// Pad size along the long axis of a 0603 part (envelope of the same land patterns).
CHIP_0603_PAD_LENGTH = 0.875;

// Pad size across the long axis of a 0603 part.
CHIP_0603_PAD_WIDTH = 0.95;

// Courtyard length of the KiCad 0603 land patterns along the part's long axis.
CHIP_0603_COURTYARD_LENGTH = 2.96;

// Width of the traces that carry the charlieplex lines along the LED board.
LANE_WIDTH = 0.5;

// Width of the top-layer traces that join the three LEDs of a slot.
RAIL_WIDTH = 0.4;

// Via drill diameter.
VIA_DRILL = 0.3;

// Via pad diameter.
VIA_DIAMETER = 0.6;

// ===== DRIVER BOARD =====

// Finished thickness of the driver board.
DRIVER_BOARD_THICKNESS = 1.6;

// Driver board dimension across the row (Y).
DRIVER_BOARD_WIDTH = 62.4;

// Driver board dimension up the row frame Z.
DRIVER_BOARD_HEIGHT = 40.0;

// Row-frame Z of the bottom (J4) edge of the driver board: FOOT_BLOCK_BOARD_CLEARANCE above the foot blocks, so that
// the board slides in over them. Beside the compartment the side rails are only as thick as the compartment side walls,
// so no rail lies under the board's edges.
DRIVER_BOARD_BOTTOM_Z = 5.1;

// Gap between the tray's back end and the tallest part on the driver board's component side.
DRIVER_COMPONENT_MARGIN = 0.525;

// Height of the tallest part envelope above the component face of the driver board.
DRIVER_COMPONENT_HEIGHT = 6.025;

// How far the lugs stand proud of the compartment wall: the distance from the driver board's back face to the wall.
DRIVER_STANDOFF = 1.5;

// Row-frame X of the driver board's back (non-component) face, which rests on the lugs (8.45).
DRIVER_BOARD_BACK_X = 8.45;

// Distance of the driver board's mounting holes from its edges.
DRIVER_HOLE_INSET = 3.5;

// Radius around a driver board mounting hole centre kept free of copper on the front (component) layer (screw head).
DRIVER_HOLE_FRONT_KEEPOUT_RADIUS = 2.5;

// Distance from the wall of a driver board mounting hole kept free of copper on the back layer.
DRIVER_HOLE_BACK_WALL_CLEARANCE = 0.5;

// Component keep-out along each side edge of the driver board. The two chain connectors are the exception: their
// bodies lie in these strips and reach past the edges, through the connector notches of the tray.
DRIVER_EDGE_KEEPOUT = 1.5;

// Diameter of the round copper pad (both layers) of each LED-link plated hole (the J4 holes) on the driver board.
DRIVER_LINK_PAD_DIAMETER = 1.7;

// Drill diameter of each LED-link plated hole (the hand-soldered wire enters from the back face).
DRIVER_LINK_HOLE_DRILL = 1.0;

// Height of the centres of the LED-link holes above the driver board's bottom edge.
DRIVER_LINK_HOLE_HEIGHT = 1.55;

// Diameter of each round pogo-pin programming pad (J5) on the back of the driver board (the face that rests on the tray).
DRIVER_POGO_PAD_DIAMETER = 2.0;

// Pitch of the three pogo-pin programming pads (J5), the pitch of the UPDI header J3.
DRIVER_POGO_PAD_PITCH = 2.54;

// Diameter of the round test pads TP1 to TP29 on the back of the driver board (bare copper with a mask opening, no paste).
DRIVER_TEST_PAD_DIAMETER = 1.5;

// Smallest centre distance between two test contacts (the test pads and the J5 pads) on the back of the driver board,
// so that a jig with 100-mil pogo pins fits.
DRIVER_TEST_PAD_MIN_PITCH = 2.54;

// Smallest distance from a test contact centre on the back of the driver board to the centre of a plated component
// hole (J1, J2, J3 and J4) or a mounting hole: it leaves room in the jig plate for reliefs around the connector tails, a
// fitted J3 header and the J4 wires and joints, and for alignment pins.
DRIVER_TEST_PAD_HOLE_CLEARANCE = 3.5;

// References of the four drivers of the driver board from left to right (they drive L0 P0, L1 P1, L2 P2, L3 P3 in that order).
DRIVER_BOARD_DRIVER_REFERENCES = ["U4", "U5", "U3", "U2"];

// x of the centre of each driver of ``DRIVER_BOARD_DRIVER_REFERENCES``. The placement and the test points behind each driver
// derive from it.
DRIVER_BOARD_DRIVER_X = [15.6, 26.5, 38.4, 52.4];

// Height above the bottom edge kept free of components for the LED-link solder joints.
DRIVER_LINK_KEEPOUT_HEIGHT = 4.5;

// I2C address of a driver board with no address jumpers closed.
I2C_ADDRESS_BASE = 32;

// ===== CHAIN CONNECTORS (DRIVER BOARD TO DRIVER BOARD) =====

// Pins of each of the two right-angle 2.54 mm connectors that join the driver boards of neighbouring rows: a socket
// (J1, female) at the left edge of the board and a pin header (J2, male) at the right edge, as seen from the component
// side. Both are through-hole parts that sit on the component side and are soldered by hand.
CHAIN_PIN_COUNT = 6;

// Pin spacing of the chain connectors.
CHAIN_PIN_PITCH = 2.54;

// Net of each pin of both chain connectors, from pin 1 (the top pin) to pin 6. Pin k of the pin header of one board
// enters pin k of the socket of the next board.
CHAIN_PIN_NETS = ["GND", "VBUS", "SDA", "SCL", "VBUS", "GND"];

// The supply nets among CHAIN_PIN_NETS. Their pins are mirrored about the middle of the connector (GND on the outer
// pins, VBUS next to them), so two boards plugged together with one of them turned over swap SDA and SCL but cannot
// short the supply.
CHAIN_SUPPLY_NETS = ["GND", "VBUS"];

// Driver board y of the middle of the pin rows of both chain connectors.
CHAIN_CENTER_Y = 23.0;

// Driver board x of the row of holes of the pin header (J2); its pins point toward +x, past the right edge. The row is
// far enough from the edge that the front 5 V pour passes between the pads and the edge strip: a strip 1.0 mm wide
// (60.9 - (58.75 + 0.85 + 0.3), the pour box ending 1.5 mm from the edge and 0.3 mm of pour clearance).
CHAIN_HEADER_ROW_X = 58.75;

// Driver board x of the row of holes of the socket (J1); it opens toward -x, past the left edge. It lies 1.65 mm left of
// its earlier position (7.9), the same shift as ``CHAIN_HEADER_ROW_X``: the socket moves with the header, so the header of
// one row and the socket of the next keep the mating distance between rows. The socket face therefore stands out of the
// side face of the tray.
CHAIN_SOCKET_ROW_X = 6.25;

// Height of the body of both chain connectors above the component face of the driver board.
CHAIN_BODY_HEIGHT = 2.54;

// Diameter of the plated pads of the chain connectors (the pads of the stock 2.54 mm footprints).
CHAIN_PAD_SIZE = 1.7;

// Diameter of the holes of the chain connectors' pads.
CHAIN_PAD_DRILL = 1.0;

// Height above the component face of the axis of the header pins and of the socket contacts. They are equal, so the
// connectors of two boards that lie in one plane meet.
CHAIN_PIN_AXIS_HEIGHT = 1.27;

// Distance from the row of holes of the pin header to the near face of its body.
CHAIN_HEADER_BODY_OFFSET = 1.5;

// Size of the body of the pin header along its pins.
CHAIN_HEADER_BODY_DEPTH = 2.54;

// Length of the pins of the pin header beyond the far face of its body (the mating length).
CHAIN_HEADER_PIN_LENGTH = 6.0;

// Side of the square pins of the pin header.
CHAIN_HEADER_PIN_WIDTH = 0.64;

// Distance from the row of holes of the socket to the near face of its body.
CHAIN_SOCKET_BODY_OFFSET = 1.52;

// Size of the body of the socket along its contacts, from its near face to its entry face.
CHAIN_SOCKET_BODY_DEPTH = 8.51;

// Room kept behind the back face of the driver board at each chain connector hole for the pin tail and its solder
// joint. KiCad's 3D models put the tails 1.4 mm (pin header) and 1.7 mm (socket) beyond a 1.6 mm board.
CHAIN_JOINT_LENGTH = 2.0;

// Radius of that room around the axis of each hole (the pads are 1.7 in diameter).
CHAIN_JOINT_RADIUS = 1.0;

// Row-frame X where the connector notch through each side wall ends. The notch is open at the tray's back end, so
// the driver board slides in with its connectors soldered on.
CHAIN_NOTCH_END_X = 7.15;

// Row-frame Z of the flat bottom of the connector notches.
CHAIN_NOTCH_BOTTOM_Z = 19.8;

// Row-frame Z of the top of the connector notches at CHAIN_NOTCH_END_X; from there the roof rises toward the back end.
CHAIN_NOTCH_TOP_Z = 36.4;

// Angle from horizontal at which the roof of the connector notches rises toward the tray's back end (toward -X), so
// that it prints without support.
CHAIN_NOTCH_ROOF_ANGLE = 45.0;

// Half-width across the row of each solder relief: the window through the compartment wall behind the row of holes
// of a chain connector.
CHAIN_RELIEF_HALF_WIDTH = 1.5;

// How far each solder relief reaches above the axis of the top hole and below the axis of the bottom hole of its row.
CHAIN_RELIEF_END_MARGIN = 1.5;

// ===== DRIVER COMPARTMENT =====

// Thickness along X of the wall between the driver compartment and the hollow under the first divider.
COMPARTMENT_WALL_THICKNESS = 1.6;

// Half-width across the row of the driver compartment (the side walls are thinner there).
DRIVER_COMPARTMENT_HALF_WIDTH = 31.7;

// Row-frame Z of the ceiling of the driver compartment where it meets the compartment wall (X 9.95). The ceiling rises at
// DRIVER_CEILING_ANGLE from this height to Z 54.6 at the tray's back end, 1.4 below the top of the deck.
DRIVER_CEILING_Z = 44.95;

// Angle from horizontal at which the compartment ceiling rises toward the back (toward -X).
DRIVER_CEILING_ANGLE = 45.0;

// Half the size of a lug around its screw hole, in Y and Z.
DRIVER_LUG_HALF_SIZE = 3.2;

// ===== CONTROLLER TRAY =====

// Length along X of the control chamber under the deck, from the compartment wall to the chamber front wall.
CONTROLLER_CHAMBER_LENGTH = 11.6;

// Thickness along X of the partition between the control chamber and the battery bay.
CONTROLLER_PARTITION_THICKNESS = 2.0;

// Thickness of the deck over the control chamber.
CONTROLLER_DECK_THICKNESS = 3.0;

// Thickness of the floor of the card bin, which lies on the box floor.
CONTROLLER_FLOOR_THICKNESS = 2.0;

// Thickness along X of the front wall of the card bin.
CONTROLLER_FRONT_WALL_THICKNESS = 3.4;

// Row-frame Y of the push button in the deck.
CONTROLLER_BUTTON_ROW_Y = -18.0;

// Diameter of the hole through the deck for the bush of a push button.
CONTROLLER_BUTTON_HOLE_DIAMETER = 7.2;

// Largest diameter of the body of a push button, under the deck.
CONTROLLER_BUTTON_BODY_DIAMETER = 10.0;

// Room for the body and the wires of a push button below the deck.
CONTROLLER_BUTTON_BODY_DEPTH = 20.0;

// Row-frame Y of the light sensor in the deck.
CONTROLLER_SENSOR_ROW_Y = -6.0;

// Diameter of the counterbore in the top of the deck that holds the 5 mm light sensor.
CONTROLLER_SENSOR_SEAT_DIAMETER = 5.4;

// Depth of the counterbore of the light sensor below the top of the deck.
CONTROLLER_SENSOR_SEAT_DEPTH = 2.2;

// Diameter of the hole for the sensor leads, from the bottom of the counterbore through the deck.
CONTROLLER_SENSOR_LEAD_HOLE_DIAMETER = 4.0;

// ===== CONTROLLER BATTERY BAY =====

// Length of the battery pack (along Y in the tray), without its lead.
CONTROLLER_BATTERY_LENGTH = 66.0;

// Length of the battery pack with the power lead that leaves one end (the +Y end).
CONTROLLER_BATTERY_LENGTH_WITH_LEAD = 67.5;

// Height of the battery pack: its two cells, one above the other.
CONTROLLER_BATTERY_HEIGHT = 37.2;

// Thickness of the battery pack (along X in the tray), which is the diameter of its two cells.
CONTROLLER_BATTERY_THICKNESS = 18.9;

// Width along X of the flat web between the two cells.
CONTROLLER_BATTERY_WEB_WIDTH = 8.0;

// Row-frame Z of the lowest line of the pack, at which it lies on the ledges.
CONTROLLER_BATTERY_BOTTOM_Z = 3.01;

// Distance of the -Y end of the battery inside the -Y face of the tray, which faces the next tray.
CONTROLLER_BATTERY_END_MARGIN = 0.1;

// Clearance of the battery to each of the two walls of the bay along X.
CONTROLLER_BAY_CLEARANCE = 0.35;

// Row-frame Z of the top of the vertical walls of the bay; above it they close at 45 degrees.
CONTROLLER_BAY_SIDE_Z = 35.1;

// Width along X of the flat top of the bay (a printed bridge).
CONTROLLER_BAY_ROOF_WIDTH = 8.0;

// Thickness along X of the wall between the battery bay and the card bin.
CONTROLLER_BAY_FRONT_WALL_THICKNESS = 2.0;

// Width along X and height of each of the two 45 degree ledges at the bottom of the walls of the bay.
CONTROLLER_BAY_LEDGE_WIDTH = 8.89;

// Width along X of the gap between the toes of the two ledges, in which the tongue lies.
CONTROLLER_BAY_CHANNEL_WIDTH = 9.2;

// Width along X of the retaining tongue.
CONTROLLER_TONGUE_WIDTH = 8.0;

// Thickness along Z of the retaining tongue.
CONTROLLER_TONGUE_THICKNESS = 2.2;

// Row-frame Y of the fixed end of the tongue; it reaches from there toward +Y.
CONTROLLER_TONGUE_ROOT_Y = -11.0;

// Length along Y of the block that joins the root of the tongue to both ledges.
CONTROLLER_TONGUE_ROOT_LENGTH = 4.0;

// Distance from the +Y end of the battery to the lip of the tongue.
CONTROLLER_LIP_GAP = 0.5;

// Length along Y of the lip, which is also the depth of its flat top. Both its faces are upright: it has no lead-in, so
// the tongue is held down while the pack goes in.
CONTROLLER_LIP_LENGTH = 1.2;

// Row-frame Z of the top of the lip.
CONTROLLER_LIP_TOP_Z = 6.01;

// How far below the lowest line of the pack the top of the lip is bent to free the pack.
CONTROLLER_RELEASE_MARGIN = 0.3;

// Width along X of the room cut from the ledges at the +Y face, beside the tip of the tongue, for a finger nail.
CONTROLLER_SCOOP_WIDTH = 11.0;

// Length along Y of that room, inward from the face.
CONTROLLER_SCOOP_LENGTH = 3.0;

// Envelope of the battery plug mated with the PowerBoost's socket (along Y, along Z, along X).
CONTROLLER_PLUG_SIZE = [8.0, 8.0, 6.0];

// Room round the plug in the window, on each side along X and above.
CONTROLLER_PLUG_MARGIN = 1.0;

// Row-frame Z of the bottom of the window through the +Y side wall for the plug and the lead.
CONTROLLER_WINDOW_BOTTOM_Z = 30.0;

// Depth along Y, inward from the +Y face, of the opening that joins the window to the battery bay, for the lead.
CONTROLLER_LEAD_WAY_WIDTH = 4.0;

// ===== CONTROLLER POWERBOOST =====

// Length of the PowerBoost board (vertical in the tray).
POWERBOOST_LENGTH = 36.07;

// Width of the PowerBoost board (along Y in the tray).
POWERBOOST_WIDTH = 22.86;

// Thickness of the PowerBoost board.
POWERBOOST_THICKNESS = 1.6;

// Diameter of the two mounting holes of the PowerBoost.
POWERBOOST_HOLE_DIAMETER = 2.5;

// Board (x, y) of the two mounting holes.
POWERBOOST_HOLES = [[2.54, 2.54], [2.54, 20.32]];

// Board y of the middle of the micro-B connector, which is flush with the edge at x = 0.
POWERBOOST_USB_CENTER_Y = 11.43;

// Micro-B shell: length along board x, width along board y, height above the board.
POWERBOOST_USB_SIZE = [5.6, 7.5, 3.0];

// Board (x, y) of the battery socket (JST-PH), which opens toward the edge at y = POWERBOOST_WIDTH.
POWERBOOST_JST_CENTER = [10.67, 19.3];

// Battery socket: size along board x and y, and height; it is cut off at the board edge.
POWERBOOST_JST_SIZE = [8.0, 7.6, 6.0];

// Board (x, y) of the inductor.
POWERBOOST_INDUCTOR_CENTER = [24.4, 15.9];

// Inductor: size along board x and y, and height.
POWERBOOST_INDUCTOR_SIZE = [5.0, 5.0, 4.5];

// Board x span and y span of the block that stands for all other parts.
POWERBOOST_PARTS_AREA = [[5.6, 34.0], [3.0, 19.0]];

// Height of that block.
POWERBOOST_PARTS_HEIGHT = 3.0;

// Row-frame Y of the middle of the PowerBoost.
CONTROLLER_POWERBOOST_ROW_Y = 13.5;

// Row-frame Z of the edge of the PowerBoost with the micro-B connector.
CONTROLLER_POWERBOOST_TOP_Z = 52.6;

// Height of the two bosses of the PowerBoost in front of the compartment wall: room for solder tails, and the depth of
// the pilot holes, which therefore end at the face of the wall and leave the compartment wall whole.
CONTROLLER_POWERBOOST_STANDOFF = 3.2;

// Diameter of the pilot hole of a boss, in which an M2 screw cuts its own thread.
CONTROLLER_BOSS_PILOT_DIAMETER = 1.6;

// Half the size in Y and Z of a boss of the PowerBoost round its hole.
CONTROLLER_BOSS_HALF_SIZE = 3.2;

// Diameter of the holes for the screwdriver (and the screw) through the partition, the solid above the battery bay and
// its front wall, on the axes of the two screws of the PowerBoost.
CONTROLLER_ACCESS_HOLE_DIAMETER = 5.0;

// Size (along X, along Y) of the opening in the deck over the micro-B connector, for the body of the plug.
CONTROLLER_USB_OPENING_SIZE = [10.5, 12.6];

// Largest size (along X, along Y) assumed for the plastic body of a micro-B plug.
CONTROLLER_USB_PLUG_SIZE = [8.5, 11.0];

// Row-frame X span of the vent slots in the deck.
CONTROLLER_VENT_X_SPAN = [15.5, 21.5];

// Row-frame Y of the middle of each vent slot.
CONTROLLER_VENT_ROW_Y = [22.6, 25.4, 28.2];

// Width along Y of a vent slot.
CONTROLLER_VENT_WIDTH = 1.2;

// ===== MECHANICAL FIT-CHECK MODEL =====

// Placeholder LED body size along its long axis (along y on the board).
LED_BODY_LENGTH = 1.6;

// Placeholder LED body size across its long axis (along x on the board).
LED_BODY_WIDTH = 0.8;

// LED body height above the board (KT-0603W datasheet: 0.6 with a tolerance of 0.1).
LED_BODY_HEIGHT = 0.6;

// Placeholder resistor body size along its long axis (along y on the board).
RESISTOR_BODY_LENGTH = 1.6;

// Placeholder resistor body size across its long axis (along x on the board).
RESISTOR_BODY_WIDTH = 0.8;

// Placeholder resistor body height above the board.
RESISTOR_BODY_HEIGHT = 0.45;

// Row slot numbers left without cards so the lit floor is visible in renders.
EMPTY_ROW_SLOTS = [3, 4, 17];

// Thickness of the modelled box floor, below row Z = 0.
BOX_FLOOR_THICKNESS = 2.0;

// Thickness of the modelled box end walls, outside X = 0 and X = BOX_INNER_LENGTH.
BOX_WALL_THICKNESS = 2.0;

// Thickness of the modelled lid plate, starting at Z = BOX_INNER_HEIGHT.
BOX_LID_THICKNESS = 2.0;

// How far outside a part's fabrication box the exported board STL is searched for its body.
PCB_BODY_MATCH_MARGIN = 0.3;

// Fraction of a part's placement body height that the exported board STL must reach above the board.
PCB_BODY_MATCH_HEIGHT_FRACTION = 0.5;

// Faces of an exported board STL closer than this to the board surface count as board or copper, not components.
DETAILED_BOARD_COPPER_MARGIN = 0.2;

// Largest difference between a measured clearance and the value the design expects.
EXPECTATION_TOLERANCE_MM = 0.001;

// Length along X of each solder link between the facing back-end and front-end pads of the two LED boards (on their back faces).
SEAM_LINK_LENGTH = 3.0;

// Width along Y of each seam solder link.
SEAM_LINK_WIDTH = 0.8;

// Height of each seam solder link below the back face of the LED boards.
SEAM_LINK_HEIGHT = 0.9;

// Distance a drawn card stack is kept from the divider face and the seat ramp it rests on, so that the
// single-precision meshes of surfaces that touch on a slope do not report rounding as interference.
CARD_STACK_CLEARANCE = 0.02;

// Height of the solder pads in the fit-check model (copper plus mask opening, for display).
PAD_MODEL_THICKNESS = 0.05;

// Diameter of each of the eight hand-made wires between J4 on the driver board and the back-end pads of LED board A.
DRIVER_WIRE_DIAMETER = 0.8;

// How far a driver link wire runs straight beyond the hollow side of the compartment wall before it slopes down.
DRIVER_WIRE_EXIT_LENGTH = 1.5;

// Length along X of the slope with which a driver link wire descends from the window height to the run height.
DRIVER_WIRE_SLOPE_LENGTH = 4.0;

// Length added to the run of a driver link wire when it is cut: the stripped ends and slack for handling. The notes
// of the boards give the run (from the layout) and the length to cut (run plus this allowance).
DRIVER_WIRE_CUT_ALLOWANCE = 6.0;

// Distance a cutter in the OpenSCAD model overshoots a surface that opens into air.
CUTTER_EPSILON = 0.01;

// How far the region behind the cut surface extends beyond the tray in the OpenSCAD model.
CUT_REGION_MARGIN = 20.0;

// Facets used by OpenSCAD for the round insert holes and screws.
ROUND_FACETS = 48;

// Convexity given to the profile extrusions in OpenSCAD. It only affects the preview (F5), not the render or the STL.
PROFILE_CONVEXITY = 60;

// Convexity given to the extrusions of the cut region in OpenSCAD. It only affects the preview, not the render.
CUT_REGION_CONVEXITY = 6;

// ===== PUBLICATION AND RELEASE =====

// Name of the project in file names: the release archive and its top folder.
PROJECT_SLUG = "lit-card-tray";

// Public source repository: full documentation, assembly and corresponding source.
REPOSITORY_URL = "https://github.com/bmboucher/lit-card-tray";

// Author, printed on the back of every board.
AUTHOR_NAME = "Brian Boucher";

// Public contact address, printed on the back of every board.
AUTHOR_EMAIL = "bmboucher@gmail.com";

// Date of the board designs, printed on the back of every board.
BOARD_DATE = "2026-12-22";

// Distance between the author lines.
PCB_MARKS_LINE_PITCH = 1.9;

// Largest deviation of the printed logo from its specified centre and height.
PCB_MARKS_TOLERANCE = 0.1;

// Copyright line of the project.
COPYRIGHT_NOTICE = "(c) 2026 Brian Boucher";

// Folder that receives the release archive and its checksum.
RELEASE_OUTPUT_DIR = "dist";

// ===== DERIVED FROM layout =====

// Half of the outside width of the tray.
HALF_WIDTH = 33.635;

// Half of the clear width between the side walls.
INNER_HALF_WIDTH = 30.235;

// Tangent of the lean angle.
LEAN_TAN = 0.577350269;

// Row-frame Z of the top of the ribs and the underside of the light tiles.
RIB_TOP_Z = 9.0;

// Row-frame X of the back end of the floor of each slot (24 values).
SLOT_FLOOR_STARTS = [
    47.535898385,
    57.535898385,
    67.535898385,
    77.535898385,
    87.535898385,
    97.535898385,
    107.535898385,
    117.535898385,
    127.535898385,
    137.535898385,
    147.535898385,
    157.535898385,
    167.535898385,
    177.535898385,
    187.535898385,
    197.535898385,
    207.535898385,
    217.535898385,
    227.535898385,
    237.535898385,
    247.535898385,
    257.535898385,
    267.535898385,
    277.535898385
];

// X extent of the light tile of each slot (24 spans).
TILE_X_SPANS = [
    [47.535898385, 54.464101615],
    [57.535898385, 64.464101615],
    [67.535898385, 74.464101615],
    [77.535898385, 84.464101615],
    [87.535898385, 94.464101615],
    [97.535898385, 104.464101615],
    [107.535898385, 114.464101615],
    [117.535898385, 124.464101615],
    [127.535898385, 134.464101615],
    [137.535898385, 144.464101615],
    [147.535898385, 154.464101615],
    [157.535898385, 164.464101615],
    [167.535898385, 174.464101615],
    [177.535898385, 184.464101615],
    [187.535898385, 194.464101615],
    [197.535898385, 204.464101615],
    [207.535898385, 214.464101615],
    [217.535898385, 224.464101615],
    [227.535898385, 234.464101615],
    [237.535898385, 244.464101615],
    [247.535898385, 254.464101615],
    [257.535898385, 264.464101615],
    [267.535898385, 274.464101615],
    [277.535898385, 284.464101615]
];

// X extent of the LED cavity of each slot (24 spans).
CAVITY_X_SPANS = [
    [49.0, 53.0],
    [59.0, 63.0],
    [69.0, 73.0],
    [79.0, 83.0],
    [89.0, 93.0],
    [99.0, 103.0],
    [109.0, 113.0],
    [119.0, 123.0],
    [129.0, 133.0],
    [139.0, 143.0],
    [149.0, 153.0],
    [159.0, 163.0],
    [169.0, 173.0],
    [179.0, 183.0],
    [189.0, 193.0],
    [199.0, 203.0],
    [209.0, 213.0],
    [219.0, 223.0],
    [229.0, 233.0],
    [239.0, 243.0],
    [249.0, 253.0],
    [259.0, 263.0],
    [269.0, 273.0],
    [279.0, 283.0]
];

// X extent of the floor zone of the body.
FLOOR_ZONE_X_SPAN = [43.5, 288.7];

// Section (X, Z) of the back block, before the hollow and the compartment are cut out of it.
BACK_BLOCK_PROFILE = [[0.3, 5.6], [47.535898385, 5.6], [47.535898385, 10.0], [20.977786002, 56.0], [0.3, 56.0]];

// Section (X, Z) of the dividers D_1 to D_23 (23 parallelograms, from the card seat to the wall top).
DIVIDER_PROFILES = [
    [[54.464101615, 10.0], [57.535898385, 10.0], [30.977786002, 56.0], [27.905989232, 56.0]],
    [[64.464101615, 10.0], [67.535898385, 10.0], [40.977786002, 56.0], [37.905989232, 56.0]],
    [[74.464101615, 10.0], [77.535898385, 10.0], [50.977786002, 56.0], [47.905989232, 56.0]],
    [[84.464101615, 10.0], [87.535898385, 10.0], [60.977786002, 56.0], [57.905989232, 56.0]],
    [[94.464101615, 10.0], [97.535898385, 10.0], [70.977786002, 56.0], [67.905989232, 56.0]],
    [[104.464101615, 10.0], [107.535898385, 10.0], [80.977786002, 56.0], [77.905989232, 56.0]],
    [[114.464101615, 10.0], [117.535898385, 10.0], [90.977786002, 56.0], [87.905989232, 56.0]],
    [[124.464101615, 10.0], [127.535898385, 10.0], [100.977786002, 56.0], [97.905989232, 56.0]],
    [[134.464101615, 10.0], [137.535898385, 10.0], [110.977786002, 56.0], [107.905989232, 56.0]],
    [[144.464101615, 10.0], [147.535898385, 10.0], [120.977786002, 56.0], [117.905989232, 56.0]],
    [[154.464101615, 10.0], [157.535898385, 10.0], [130.977786002, 56.0], [127.905989232, 56.0]],
    [[164.464101615, 10.0], [167.535898385, 10.0], [140.977786002, 56.0], [137.905989232, 56.0]],
    [[174.464101615, 10.0], [177.535898385, 10.0], [150.977786002, 56.0], [147.905989232, 56.0]],
    [[184.464101615, 10.0], [187.535898385, 10.0], [160.977786002, 56.0], [157.905989232, 56.0]],
    [[194.464101615, 10.0], [197.535898385, 10.0], [170.977786002, 56.0], [167.905989232, 56.0]],
    [[204.464101615, 10.0], [207.535898385, 10.0], [180.977786002, 56.0], [177.905989232, 56.0]],
    [[214.464101615, 10.0], [217.535898385, 10.0], [190.977786002, 56.0], [187.905989232, 56.0]],
    [[224.464101615, 10.0], [227.535898385, 10.0], [200.977786002, 56.0], [197.905989232, 56.0]],
    [[234.464101615, 10.0], [237.535898385, 10.0], [210.977786002, 56.0], [207.905989232, 56.0]],
    [[244.464101615, 10.0], [247.535898385, 10.0], [220.977786002, 56.0], [217.905989232, 56.0]],
    [[254.464101615, 10.0], [257.535898385, 10.0], [230.977786002, 56.0], [227.905989232, 56.0]],
    [[264.464101615, 10.0], [267.535898385, 10.0], [240.977786002, 56.0], [237.905989232, 56.0]],
    [[274.464101615, 10.0], [277.535898385, 10.0], [250.977786002, 56.0], [247.905989232, 56.0]]
];

// Section (X, Z) of the solid front block above the card seat.
FRONT_BLOCK_PROFILE = [[284.464101615, 10.0], [288.7, 10.0], [288.7, 56.0], [257.905989232, 56.0]];

// Section (X, Z) of the light pipe of each slot: tile and seat ramp (24 profiles).
LIGHT_PIPE_PROFILES = [
    [
        [47.535898385, 9.0],
        [54.464101615, 9.0],
        [54.464101615, 10.0],
        [52.732050808, 13.0],
        [47.535898385, 10.0]
    ],
    [
        [57.535898385, 9.0],
        [64.464101615, 9.0],
        [64.464101615, 10.0],
        [62.732050808, 13.0],
        [57.535898385, 10.0]
    ],
    [
        [67.535898385, 9.0],
        [74.464101615, 9.0],
        [74.464101615, 10.0],
        [72.732050808, 13.0],
        [67.535898385, 10.0]
    ],
    [
        [77.535898385, 9.0],
        [84.464101615, 9.0],
        [84.464101615, 10.0],
        [82.732050808, 13.0],
        [77.535898385, 10.0]
    ],
    [
        [87.535898385, 9.0],
        [94.464101615, 9.0],
        [94.464101615, 10.0],
        [92.732050808, 13.0],
        [87.535898385, 10.0]
    ],
    [
        [97.535898385, 9.0],
        [104.464101615, 9.0],
        [104.464101615, 10.0],
        [102.732050808, 13.0],
        [97.535898385, 10.0]
    ],
    [
        [107.535898385, 9.0],
        [114.464101615, 9.0],
        [114.464101615, 10.0],
        [112.732050808, 13.0],
        [107.535898385, 10.0]
    ],
    [
        [117.535898385, 9.0],
        [124.464101615, 9.0],
        [124.464101615, 10.0],
        [122.732050808, 13.0],
        [117.535898385, 10.0]
    ],
    [
        [127.535898385, 9.0],
        [134.464101615, 9.0],
        [134.464101615, 10.0],
        [132.732050808, 13.0],
        [127.535898385, 10.0]
    ],
    [
        [137.535898385, 9.0],
        [144.464101615, 9.0],
        [144.464101615, 10.0],
        [142.732050808, 13.0],
        [137.535898385, 10.0]
    ],
    [
        [147.535898385, 9.0],
        [154.464101615, 9.0],
        [154.464101615, 10.0],
        [152.732050808, 13.0],
        [147.535898385, 10.0]
    ],
    [
        [157.535898385, 9.0],
        [164.464101615, 9.0],
        [164.464101615, 10.0],
        [162.732050808, 13.0],
        [157.535898385, 10.0]
    ],
    [
        [167.535898385, 9.0],
        [174.464101615, 9.0],
        [174.464101615, 10.0],
        [172.732050808, 13.0],
        [167.535898385, 10.0]
    ],
    [
        [177.535898385, 9.0],
        [184.464101615, 9.0],
        [184.464101615, 10.0],
        [182.732050808, 13.0],
        [177.535898385, 10.0]
    ],
    [
        [187.535898385, 9.0],
        [194.464101615, 9.0],
        [194.464101615, 10.0],
        [192.732050808, 13.0],
        [187.535898385, 10.0]
    ],
    [
        [197.535898385, 9.0],
        [204.464101615, 9.0],
        [204.464101615, 10.0],
        [202.732050808, 13.0],
        [197.535898385, 10.0]
    ],
    [
        [207.535898385, 9.0],
        [214.464101615, 9.0],
        [214.464101615, 10.0],
        [212.732050808, 13.0],
        [207.535898385, 10.0]
    ],
    [
        [217.535898385, 9.0],
        [224.464101615, 9.0],
        [224.464101615, 10.0],
        [222.732050808, 13.0],
        [217.535898385, 10.0]
    ],
    [
        [227.535898385, 9.0],
        [234.464101615, 9.0],
        [234.464101615, 10.0],
        [232.732050808, 13.0],
        [227.535898385, 10.0]
    ],
    [
        [237.535898385, 9.0],
        [244.464101615, 9.0],
        [244.464101615, 10.0],
        [242.732050808, 13.0],
        [237.535898385, 10.0]
    ],
    [
        [247.535898385, 9.0],
        [254.464101615, 9.0],
        [254.464101615, 10.0],
        [252.732050808, 13.0],
        [247.535898385, 10.0]
    ],
    [
        [257.535898385, 9.0],
        [264.464101615, 9.0],
        [264.464101615, 10.0],
        [262.732050808, 13.0],
        [257.535898385, 10.0]
    ],
    [
        [267.535898385, 9.0],
        [274.464101615, 9.0],
        [274.464101615, 10.0],
        [272.732050808, 13.0],
        [267.535898385, 10.0]
    ],
    [
        [277.535898385, 9.0],
        [284.464101615, 9.0],
        [284.464101615, 10.0],
        [282.732050808, 13.0],
        [277.535898385, 10.0]
    ]
];

// Outline (X, Z) of the hollow under the first divider; it reaches below the body underside, which it opens.
HOLLOW_CUTTER_PROFILE = [[11.55, 5.59], [43.5, 5.59], [43.5, 11.669872981], [19.060689771, 54.0], [11.55, 54.0]];

// The 12 insert holes of the LED boards in the ribs, as rods; they start at the body underside.
LED_INSERT_HOLES = [
    [[56.0, -20.0, 5.6], [56.0, -20.0, 8.8], 3.2],
    [[56.0, 20.0, 5.6], [56.0, 20.0, 8.8], 3.2],
    [[106.0, -20.0, 5.6], [106.0, -20.0, 8.8], 3.2],
    [[106.0, 20.0, 5.6], [106.0, 20.0, 8.8], 3.2],
    [[156.0, -20.0, 5.6], [156.0, -20.0, 8.8], 3.2],
    [[156.0, 20.0, 5.6], [156.0, 20.0, 8.8], 3.2],
    [[176.0, -20.0, 5.6], [176.0, -20.0, 8.8], 3.2],
    [[176.0, 20.0, 5.6], [176.0, 20.0, 8.8], 3.2],
    [[226.0, -20.0, 5.6], [226.0, -20.0, 8.8], 3.2],
    [[226.0, 20.0, 5.6], [226.0, 20.0, 8.8], 3.2],
    [[276.0, -20.0, 5.6], [276.0, -20.0, 8.8], 3.2],
    [[276.0, 20.0, 5.6], [276.0, 20.0, 8.8], 3.2]
];

// Outline (X, Z) of the driver compartment; it reaches past the back face and below the underside, which it opens.
COMPARTMENT_CUTTER_PROFILE = [[0.29, 5.59], [9.95, 5.59], [9.95, 44.95], [0.29, 54.61]];

// Outline (X, Z) of a connector notch; it reaches past the back face, which it opens.
CONNECTOR_NOTCH_CUTTER_PROFILE = [[0.29, 19.8], [7.15, 19.8], [7.15, 36.4], [0.29, 43.26]];

// Y spans of the two connector notches, from inside the compartment to past the outer face of the side wall.
CONNECTOR_NOTCH_Y_SPANS = [[31.69, 33.645], [-33.645, -31.69]];

// Boxes of the two solder reliefs through the compartment wall, socket first; they reach past the wall's back face, which they open, and end exactly at its front face.
SOLDER_RELIEF_CUTTERS = [[[9.94, 11.55], [23.45, 26.45], [20.25, 35.95]], [[9.94, 11.55], [-29.05, -26.05], [20.25, 35.95]]];

// The four lugs that seat the driver board: [block, gusset outline (X, Z), empty for a lower lug].
LUGS = [
    [[[8.45, 9.95], [24.5, 31.7], [0.0, 11.8]], []],
    [[[8.45, 9.95], [-31.7, -24.5], [0.0, 11.8]], []],
    [[[8.45, 9.95], [24.5, 31.7], [38.4, 44.8]], [[9.95, 36.9], [9.95, 38.4], [8.45, 38.4]]],
    [[[8.45, 9.95], [-31.7, -24.5], [38.4, 44.8]], [[9.95, 36.9], [9.95, 38.4], [8.45, 38.4]]]
];

// The four insert holes of the driver board through the lugs and the compartment wall, as rods.
DRIVER_SCREW_HOLES = [
    [[8.45, 27.7, 8.6], [11.55, 27.7, 8.6], 3.2],
    [[8.45, -27.7, 8.6], [11.55, -27.7, 8.6], 3.2],
    [[8.45, 27.7, 41.6], [11.55, 27.7, 41.6], 3.2],
    [[8.45, -27.7, 41.6], [11.55, -27.7, 41.6], 3.2]
];

// Box of the wire window through the compartment wall.
WIRE_WINDOW = [[9.95, 11.55], [-10.5, 10.5], [5.6, 10.0]];

// Z levels of the cut regions that define the printed pieces: below the body, card seat, wall top, just above it.
CUT_LEVELS = [-14.4, 10.0, 56.0, 56.01];

// Plan outlines (X, Y) of the region behind the cut, one per level of CUT_LEVELS (the back piece's cut, JOINT_GAP behind the front piece's).
BACK_CUT_RINGS = [
    [
        [-19.7, -53.635],
        [164.364101615, -53.635],
        [164.364101615, -33.635],
        [164.364101615, -33.035],
        [164.964101615, -32.435],
        [164.964101615, -31.435],
        [164.364101615, -30.835],
        [164.364101615, -30.235],
        [164.364101615, 30.235],
        [164.364101615, 30.835],
        [164.964101615, 31.435],
        [164.964101615, 32.435],
        [164.364101615, 33.035],
        [164.364101615, 33.635],
        [164.364101615, 53.635],
        [-19.7, 53.635]
    ],
    [
        [-19.7, -53.635],
        [164.364101615, -53.635],
        [164.364101615, -33.635],
        [164.364101615, -33.035],
        [164.964101615, -32.435],
        [164.964101615, -31.435],
        [164.364101615, -30.835],
        [164.364101615, -30.235],
        [164.364101615, 30.235],
        [164.364101615, 30.835],
        [164.964101615, 31.435],
        [164.964101615, 32.435],
        [164.364101615, 33.035],
        [164.364101615, 33.635],
        [164.364101615, 53.635],
        [-19.7, 53.635]
    ],
    [
        [-19.7, -53.635],
        [137.805989232, -53.635],
        [137.805989232, -33.635],
        [137.805989232, -33.035],
        [138.405989232, -32.435],
        [138.405989232, -31.435],
        [137.805989232, -30.835],
        [137.805989232, -30.235],
        [137.805989232, 30.235],
        [137.805989232, 30.835],
        [138.405989232, 31.435],
        [138.405989232, 32.435],
        [137.805989232, 33.035],
        [137.805989232, 33.635],
        [137.805989232, 53.635],
        [-19.7, 53.635]
    ],
    [
        [-19.7, -53.635],
        [137.80021573, -53.635],
        [137.80021573, -33.635],
        [137.80021573, -33.035],
        [138.40021573, -32.435],
        [138.40021573, -31.435],
        [137.80021573, -30.835],
        [137.80021573, -30.235],
        [137.80021573, 30.235],
        [137.80021573, 30.835],
        [138.40021573, 31.435],
        [138.40021573, 32.435],
        [137.80021573, 33.035],
        [137.80021573, 33.635],
        [137.80021573, 53.635],
        [-19.7, 53.635]
    ]
];

// Plan outlines (X, Y) of the region in front of the cut, one per level of CUT_LEVELS.
FRONT_CUT_RINGS = [
    [
        [164.464101615, -53.635],
        [308.7, -53.635],
        [308.7, 53.635],
        [164.464101615, 53.635],
        [164.464101615, 33.635],
        [164.464101615, 33.035],
        [165.064101615, 32.435],
        [165.064101615, 31.435],
        [164.464101615, 30.835],
        [164.464101615, 30.235],
        [164.464101615, -30.235],
        [164.464101615, -30.835],
        [165.064101615, -31.435],
        [165.064101615, -32.435],
        [164.464101615, -33.035],
        [164.464101615, -33.635]
    ],
    [
        [164.464101615, -53.635],
        [308.7, -53.635],
        [308.7, 53.635],
        [164.464101615, 53.635],
        [164.464101615, 33.635],
        [164.464101615, 33.035],
        [165.064101615, 32.435],
        [165.064101615, 31.435],
        [164.464101615, 30.835],
        [164.464101615, 30.235],
        [164.464101615, -30.235],
        [164.464101615, -30.835],
        [165.064101615, -31.435],
        [165.064101615, -32.435],
        [164.464101615, -33.035],
        [164.464101615, -33.635]
    ],
    [
        [137.905989232, -53.635],
        [308.7, -53.635],
        [308.7, 53.635],
        [137.905989232, 53.635],
        [137.905989232, 33.635],
        [137.905989232, 33.035],
        [138.505989232, 32.435],
        [138.505989232, 31.435],
        [137.905989232, 30.835],
        [137.905989232, 30.235],
        [137.905989232, -30.235],
        [137.905989232, -30.835],
        [138.505989232, -31.435],
        [138.505989232, -32.435],
        [137.905989232, -33.035],
        [137.905989232, -33.635]
    ],
    [
        [137.90021573, -53.635],
        [308.7, -53.635],
        [308.7, 53.635],
        [137.90021573, 53.635],
        [137.90021573, 33.635],
        [137.90021573, 33.035],
        [138.50021573, 32.435],
        [138.50021573, 31.435],
        [137.90021573, 30.835],
        [137.90021573, 30.235],
        [137.90021573, -30.235],
        [137.90021573, -30.835],
        [138.50021573, -31.435],
        [138.50021573, -32.435],
        [137.90021573, -33.035],
        [137.90021573, -33.635]
    ]
];

// Slots whose light pipes belong to the back piece.
BACK_PIECE_SLOTS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];

// Slots whose light pipes belong to the front piece.
FRONT_PIECE_SLOTS = [12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23];

// Boxes of the rails and the foot blocks of the tray (nine boxes) before the wire gaps are cut: two side rails, two rails beside the driver compartment, front rail, board rail, wall rail, two foot blocks.
RAIL_SOLIDS = [
    [[9.95, 288.7], [30.235, 33.635], [0.0, 5.6]],
    [[9.95, 288.7], [-33.635, -30.235], [0.0, 5.6]],
    [[0.3, 9.95], [31.7, 33.635], [0.0, 5.6]],
    [[0.3, 9.95], [-33.635, -31.7], [0.0, 5.6]],
    [[286.9, 288.7], [-30.235, 30.235], [0.0, 5.6]],
    [[0.3, 43.5], [10.5, 33.635], [0.0, 4.6]],
    [[0.3, 43.5], [-33.635, -10.5], [0.0, 4.6]],
    [[43.5, 45.1], [-30.235, 30.235], [0.0, 5.6]],
    [[9.95, 11.55], [-30.235, 30.235], [0.0, 5.6]]
];

// Boxes of the two wire gaps (the board rail and the wall rail), over the full height of the rails and past it in every direction, so that they cut the rails alone.
RAIL_GAP_CUTTERS = [[[43.49, 45.11], [-10.5, 10.5], [-0.01, 5.61]], [[9.94, 11.56], [-10.5, 10.5], [-0.01, 5.61]]];

// Row-frame X of the origin of the LED board A frame.
BOARD_A_ORIGIN_X = 46.1;

// Row-frame X of the origin of the LED board B frame.
BOARD_B_ORIGIN_X = 166.1;

// Mounting holes of an LED board [x, y] (LED board frame).
LED_BOARD_HOLES = [[9.9, -20.0], [9.9, 20.0], [59.9, -20.0], [59.9, 20.0], [109.9, -20.0], [109.9, 20.0]];

// LED sites of an LED board: [slot, LED index, LED x, LED y, resistor x, resistor y] (LED board frame).
LED_SITES = [
    [0, 0, 4.9, -20.5, 4.9, -17.5],
    [0, 1, 4.9, 0.0, 4.9, 3.0],
    [0, 2, 4.9, 20.5, 4.9, 23.5],
    [1, 0, 14.9, -20.5, 14.9, -17.5],
    [1, 1, 14.9, 0.0, 14.9, 3.0],
    [1, 2, 14.9, 20.5, 14.9, 23.5],
    [2, 0, 24.9, -20.5, 24.9, -17.5],
    [2, 1, 24.9, 0.0, 24.9, 3.0],
    [2, 2, 24.9, 20.5, 24.9, 23.5],
    [3, 0, 34.9, -20.5, 34.9, -17.5],
    [3, 1, 34.9, 0.0, 34.9, 3.0],
    [3, 2, 34.9, 20.5, 34.9, 23.5],
    [4, 0, 44.9, -20.5, 44.9, -17.5],
    [4, 1, 44.9, 0.0, 44.9, 3.0],
    [4, 2, 44.9, 20.5, 44.9, 23.5],
    [5, 0, 54.9, -20.5, 54.9, -17.5],
    [5, 1, 54.9, 0.0, 54.9, 3.0],
    [5, 2, 54.9, 20.5, 54.9, 23.5],
    [6, 0, 64.9, -20.5, 64.9, -17.5],
    [6, 1, 64.9, 0.0, 64.9, 3.0],
    [6, 2, 64.9, 20.5, 64.9, 23.5],
    [7, 0, 74.9, -20.5, 74.9, -17.5],
    [7, 1, 74.9, 0.0, 74.9, 3.0],
    [7, 2, 74.9, 20.5, 74.9, 23.5],
    [8, 0, 84.9, -20.5, 84.9, -17.5],
    [8, 1, 84.9, 0.0, 84.9, 3.0],
    [8, 2, 84.9, 20.5, 84.9, 23.5],
    [9, 0, 94.9, -20.5, 94.9, -17.5],
    [9, 1, 94.9, 0.0, 94.9, 3.0],
    [9, 2, 94.9, 20.5, 94.9, 23.5],
    [10, 0, 104.9, -20.5, 104.9, -17.5],
    [10, 1, 104.9, 0.0, 104.9, 3.0],
    [10, 2, 104.9, 20.5, 104.9, 23.5],
    [11, 0, 114.9, -20.5, 114.9, -17.5],
    [11, 1, 114.9, 0.0, 114.9, 3.0],
    [11, 2, 114.9, 20.5, 114.9, 23.5]
];

// Edge pads on the back face: [net, edge, x span, y] (LED board frame).
EDGE_PADS = [
    ["L0", "back", [0.3, 2.3], 8.89],
    ["P0", "back", [0.3, 2.3], 6.35],
    ["L1", "back", [0.3, 2.3], 3.81],
    ["P1", "back", [0.3, 2.3], 1.27],
    ["L2", "back", [0.3, 2.3], -1.27],
    ["P2", "back", [0.3, 2.3], -3.81],
    ["L3", "back", [0.3, 2.3], -6.35],
    ["P3", "back", [0.3, 2.3], -8.89],
    ["P0", "front", [117.5, 119.5], 8.89],
    ["P1", "front", [117.5, 119.5], 3.81],
    ["P2", "front", [117.5, 119.5], -1.27],
    ["P3", "front", [117.5, 119.5], -6.35]
];

// The four solder links across the seam, on the back faces of the boards, as boxes (row frame).
SEAM_LINK_BOXES = [
    [[164.5, 167.5], [8.49, 9.29], [3.05, 3.95]],
    [[164.5, 167.5], [3.41, 4.21], [3.05, 3.95]],
    [[164.5, 167.5], [-1.67, -0.87], [3.05, 3.95]],
    [[164.5, 167.5], [-6.75, -5.95], [3.05, 3.95]]
];

// The driver board as a box (row frame).
DRIVER_BOARD_BOX = [[6.85, 8.45], [-31.2, 31.2], [5.1, 45.1]];

// Mounting holes of the driver board [row Y, row Z]; the axes run along X.
DRIVER_HOLE_POSITIONS = [[27.7, 8.6], [-27.7, 8.6], [27.7, 41.6], [-27.7, 41.6]];

// J4 pads on the back of the driver board: [net, row Y, Z start, Z end].
DRIVER_LINK_PADS = [
    ["L0", 8.89, 5.8, 7.5],
    ["P0", 6.35, 5.8, 7.5],
    ["L1", 3.81, 5.8, 7.5],
    ["P1", 1.27, 5.8, 7.5],
    ["L2", -1.27, 5.8, 7.5],
    ["P2", -3.81, 5.8, 7.5],
    ["L3", -6.35, 5.8, 7.5],
    ["P3", -8.89, 5.8, 7.5]
];

// Driver link wires: [net, row Y, diameter, [[X, Z] of the four centre line points]].
DRIVER_WIRES = [
    ["L0", 8.89, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 3.55], [48.4, 3.55]]],
    ["P0", 6.35, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 3.55], [48.4, 3.55]]],
    ["L1", 3.81, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 3.55], [48.4, 3.55]]],
    ["P1", 1.27, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 3.55], [48.4, 3.55]]],
    ["L2", -1.27, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 3.55], [48.4, 3.55]]],
    ["P2", -3.81, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 3.55], [48.4, 3.55]]],
    ["L3", -6.35, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 3.55], [48.4, 3.55]]],
    ["P3", -8.89, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 3.55], [48.4, 3.55]]]
];

// Driver board components from pcb/driver_board/placement.json: [reference, centre x, centre y, size x, size y, height] (driver board frame).
DRIVER_BOARD_COMPONENTS = [
    ["C1", 27.5, 38.4, 2.1, 1.35, 1.45],
    ["C2", 31.199999, 17.0, 1.35, 2.1, 1.45],
    ["C3", 45.4, 17.0, 1.35, 2.1, 1.45],
    ["C4", 25.0, 36.0, 1.7, 0.9, 0.9],
    ["C5", 18.0, 34.2, 1.7, 0.9, 0.9],
    ["C6", 31.199999, 32.3, 1.7, 0.9, 0.9],
    ["C7", 37.5, 23.9, 0.9, 1.7, 0.9],
    ["C8", 52.4, 17.0, 0.9, 1.7, 0.9],
    ["C9", 38.4, 17.0, 0.9, 1.7, 0.9],
    ["C10", 15.6, 17.0, 0.9, 1.7, 0.9],
    ["C11", 26.5, 17.0, 0.9, 1.7, 0.9],
    ["C12", 50.3, 17.0, 0.9, 1.7, 0.9],
    ["C13", 36.3, 17.0, 0.9, 1.7, 0.9],
    ["C14", 13.5, 17.0, 0.9, 1.7, 0.9],
    ["C15", 24.4, 17.0, 0.9, 1.7, 0.9],
    ["C16", 54.5, 17.0, 0.9, 1.7, 0.9],
    ["C17", 40.5, 17.0, 0.9, 1.7, 0.9],
    ["C18", 17.7, 17.0, 0.9, 1.7, 0.9],
    ["C19", 28.6, 17.0, 0.9, 1.7, 0.9],
    ["D1", 31.6, 38.4, 2.9, 1.9, 1.35],
    ["D2", 39.4, 38.6, 1.7, 0.9, 0.8],
    ["R1", 36.2, 38.6, 1.7, 0.925, 0.55],
    ["R2", 43.0, 38.6, 1.7, 0.925, 0.55],
    ["U1", 31.199999, 25.5, 7.1, 7.1, 1.2],
    ["U2", 52.4, 10.5, 5.1, 4.5, 1.2],
    ["U3", 38.4, 10.5, 5.1, 4.5, 1.2],
    ["U4", 15.6, 10.5, 5.1, 4.5, 1.2],
    ["U5", 26.5, 10.5, 5.1, 4.5, 1.2],
    ["U6", 21.5, 36.0, 1.4, 3.0, 1.3]
];

// Body of the socket (J1) of the driver board's chain connector as a box (row frame).
CHAIN_SOCKET_BODY_BOX = [[4.31, 6.85], [26.47, 34.98], [20.48, 35.72]];

// Body of the pin header (J2) of the driver board's chain connector as a box (row frame).
CHAIN_HEADER_BODY_BOX = [[4.31, 6.85], [-31.59, -29.05], [20.48, 35.72]];

// The six pins of the pin header beyond its body, pin 1 first, as boxes (row frame).
CHAIN_HEADER_PIN_BOXES = [
    [[5.26, 5.9], [-37.59, -31.59], [34.13, 34.77]],
    [[5.26, 5.9], [-37.59, -31.59], [31.59, 32.23]],
    [[5.26, 5.9], [-37.59, -31.59], [29.05, 29.69]],
    [[5.26, 5.9], [-37.59, -31.59], [26.51, 27.15]],
    [[5.26, 5.9], [-37.59, -31.59], [23.97, 24.61]],
    [[5.26, 5.9], [-37.59, -31.59], [21.43, 22.07]]
];

// Room for the six solder joints of the socket behind the driver board, as rods along X.
CHAIN_SOCKET_JOINT_RODS = [
    [[8.45, 24.95, 34.45], [10.45, 24.95, 34.45], 2.0],
    [[8.45, 24.95, 31.91], [10.45, 24.95, 31.91], 2.0],
    [[8.45, 24.95, 29.37], [10.45, 24.95, 29.37], 2.0],
    [[8.45, 24.95, 26.83], [10.45, 24.95, 26.83], 2.0],
    [[8.45, 24.95, 24.29], [10.45, 24.95, 24.29], 2.0],
    [[8.45, 24.95, 21.75], [10.45, 24.95, 21.75], 2.0]
];

// Room for the six solder joints of the pin header behind the driver board, as rods along X.
CHAIN_HEADER_JOINT_RODS = [
    [[8.45, -27.55, 34.45], [10.45, -27.55, 34.45], 2.0],
    [[8.45, -27.55, 31.91], [10.45, -27.55, 31.91], 2.0],
    [[8.45, -27.55, 29.37], [10.45, -27.55, 29.37], 2.0],
    [[8.45, -27.55, 26.83], [10.45, -27.55, 26.83], 2.0],
    [[8.45, -27.55, 24.29], [10.45, -27.55, 24.29], 2.0],
    [[8.45, -27.55, 21.75], [10.45, -27.55, 21.75], 2.0]
];

// The 6 fasteners of LED board A, each [insert rod, screw shaft rod, screw head rod].
FASTENERS_BOARD_A = [
    [
        [[56.0, -20.0, 5.6], [56.0, -20.0, 8.6], 3.2],
        [[56.0, -20.0, 4.0], [56.0, -20.0, 8.0], 2.0],
        [[56.0, -20.0, 2.4], [56.0, -20.0, 4.0], 4.0]
    ],
    [
        [[56.0, 20.0, 5.6], [56.0, 20.0, 8.6], 3.2],
        [[56.0, 20.0, 4.0], [56.0, 20.0, 8.0], 2.0],
        [[56.0, 20.0, 2.4], [56.0, 20.0, 4.0], 4.0]
    ],
    [
        [[106.0, -20.0, 5.6], [106.0, -20.0, 8.6], 3.2],
        [[106.0, -20.0, 4.0], [106.0, -20.0, 8.0], 2.0],
        [[106.0, -20.0, 2.4], [106.0, -20.0, 4.0], 4.0]
    ],
    [
        [[106.0, 20.0, 5.6], [106.0, 20.0, 8.6], 3.2],
        [[106.0, 20.0, 4.0], [106.0, 20.0, 8.0], 2.0],
        [[106.0, 20.0, 2.4], [106.0, 20.0, 4.0], 4.0]
    ],
    [
        [[156.0, -20.0, 5.6], [156.0, -20.0, 8.6], 3.2],
        [[156.0, -20.0, 4.0], [156.0, -20.0, 8.0], 2.0],
        [[156.0, -20.0, 2.4], [156.0, -20.0, 4.0], 4.0]
    ],
    [
        [[156.0, 20.0, 5.6], [156.0, 20.0, 8.6], 3.2],
        [[156.0, 20.0, 4.0], [156.0, 20.0, 8.0], 2.0],
        [[156.0, 20.0, 2.4], [156.0, 20.0, 4.0], 4.0]
    ]
];

// The 6 fasteners of LED board B, each [insert rod, screw shaft rod, screw head rod].
FASTENERS_BOARD_B = [
    [
        [[176.0, -20.0, 5.6], [176.0, -20.0, 8.6], 3.2],
        [[176.0, -20.0, 4.0], [176.0, -20.0, 8.0], 2.0],
        [[176.0, -20.0, 2.4], [176.0, -20.0, 4.0], 4.0]
    ],
    [
        [[176.0, 20.0, 5.6], [176.0, 20.0, 8.6], 3.2],
        [[176.0, 20.0, 4.0], [176.0, 20.0, 8.0], 2.0],
        [[176.0, 20.0, 2.4], [176.0, 20.0, 4.0], 4.0]
    ],
    [
        [[226.0, -20.0, 5.6], [226.0, -20.0, 8.6], 3.2],
        [[226.0, -20.0, 4.0], [226.0, -20.0, 8.0], 2.0],
        [[226.0, -20.0, 2.4], [226.0, -20.0, 4.0], 4.0]
    ],
    [
        [[226.0, 20.0, 5.6], [226.0, 20.0, 8.6], 3.2],
        [[226.0, 20.0, 4.0], [226.0, 20.0, 8.0], 2.0],
        [[226.0, 20.0, 2.4], [226.0, 20.0, 4.0], 4.0]
    ],
    [
        [[276.0, -20.0, 5.6], [276.0, -20.0, 8.6], 3.2],
        [[276.0, -20.0, 4.0], [276.0, -20.0, 8.0], 2.0],
        [[276.0, -20.0, 2.4], [276.0, -20.0, 4.0], 4.0]
    ],
    [
        [[276.0, 20.0, 5.6], [276.0, 20.0, 8.6], 3.2],
        [[276.0, 20.0, 4.0], [276.0, 20.0, 8.0], 2.0],
        [[276.0, 20.0, 2.4], [276.0, 20.0, 4.0], 4.0]
    ]
];

// The 4 fasteners of the driver board, each [insert rod, screw shaft rod, screw head rod].
FASTENERS_DRIVER = [
    [
        [[8.45, 27.7, 8.6], [11.45, 27.7, 8.6], 3.2],
        [[6.85, 27.7, 8.6], [10.85, 27.7, 8.6], 2.0],
        [[5.25, 27.7, 8.6], [6.85, 27.7, 8.6], 4.0]
    ],
    [
        [[8.45, -27.7, 8.6], [11.45, -27.7, 8.6], 3.2],
        [[6.85, -27.7, 8.6], [10.85, -27.7, 8.6], 2.0],
        [[5.25, -27.7, 8.6], [6.85, -27.7, 8.6], 4.0]
    ],
    [
        [[8.45, 27.7, 41.6], [11.45, 27.7, 41.6], 3.2],
        [[6.85, 27.7, 41.6], [10.85, 27.7, 41.6], 2.0],
        [[5.25, 27.7, 41.6], [6.85, 27.7, 41.6], 4.0]
    ],
    [
        [[8.45, -27.7, 41.6], [11.45, -27.7, 41.6], 3.2],
        [[6.85, -27.7, 41.6], [10.85, -27.7, 41.6], 2.0],
        [[5.25, -27.7, 41.6], [6.85, -27.7, 41.6], 4.0]
    ]
];

// Controller tray: the block at the back end, before the compartment is cut.
CONTROLLER_BACK_BLOCK_BOX = [[0.3, 11.55], [-30.235, 30.235], [5.6, 56.0]];

// Controller tray: the deck over the control chamber, before its holes.
CONTROLLER_DECK_BOX = [[11.55, 23.15], [-30.235, 30.235], [53.0, 56.0]];

// Controller tray: the block from the partition to the front wall of the battery bay, before its cuts.
CONTROLLER_BAY_BLOCK_BOX = [[23.15, 46.75], [-30.235, 30.235], [0.0, 56.0]];

// Controller tray: the floor of the card bin.
CONTROLLER_BIN_FLOOR_BOX = [[46.75, 285.3], [-30.235, 30.235], [0.0, 2.0]];

// Controller tray: the front wall of the card bin.
CONTROLLER_FRONT_WALL_BOX = [[285.3, 288.7], [-30.235, 30.235], [0.0, 56.0]];

// Controller tray: rails and foot blocks before the wire gap is cut.
CONTROLLER_RAIL_SOLIDS = [
    [[9.95, 288.7], [30.235, 33.635], [0.0, 5.6]],
    [[9.95, 288.7], [-33.635, -30.235], [0.0, 5.6]],
    [[0.3, 9.95], [31.7, 33.635], [0.0, 5.6]],
    [[0.3, 9.95], [-33.635, -31.7], [0.0, 5.6]],
    [[0.3, 11.55], [10.5, 33.635], [0.0, 4.6]],
    [[0.3, 11.55], [-33.635, -10.5], [0.0, 4.6]],
    [[9.95, 11.55], [-30.235, 30.235], [0.0, 5.6]]
];

// Controller tray: the wire gap of the rail under the compartment wall, past the rail along X and Z.
CONTROLLER_RAIL_GAP_CUTTER = [[9.94, 11.56], [-10.5, 10.5], [-0.01, 5.61]];

// Controller tray: Y span of its one connector notch (-Y side).
CONTROLLER_NOTCH_Y_SPAN = [-33.645, -31.69];

// Controller tray: the holes through the deck, as vertical rods: the button hole, then the sensor's counterbore and lead hole.
CONTROLLER_DECK_HOLES = [
    [[17.35, -18.0, 53.0], [17.35, -18.0, 56.0], 7.2],
    [[17.35, -6.0, 53.8], [17.35, -6.0, 56.0], 5.4],
    [[17.35, -6.0, 53.0], [17.35, -6.0, 53.8], 4.0]
];

// Controller tray: the USB opening and the vent slots through the deck.
CONTROLLER_DECK_OPENINGS = [
    [[12.6, 23.1], [7.2, 19.8], [52.99, 56.01]],
    [[15.5, 21.5], [22.0, 23.2], [52.99, 56.01]],
    [[15.5, 21.5], [24.8, 26.0], [52.99, 56.01]],
    [[15.5, 21.5], [27.6, 28.8], [52.99, 56.01]]
];

// Controller tray: outline (X, Z) of the battery bay, cut over the whole width.
CONTROLLER_BAY_PROFILE = [[25.15, -0.01], [44.75, -0.01], [44.75, 35.1], [38.95, 40.9], [30.95, 40.9], [25.15, 35.1]];

// Controller tray: Y span of the cutter of the battery bay.
CONTROLLER_BAY_Y_SPAN = [-33.645, 33.645];

// Controller tray: the two ledges of the battery, each [outline (X, Z), Y span].
CONTROLLER_LEDGES = [
    [[[25.14, 0.0], [30.35, 0.0], [30.35, 3.69], [25.14, 8.89]], [-33.635, 33.635]],
    [[[44.76, 0.0], [39.55, 0.0], [39.55, 3.69], [44.76, 8.89]], [-33.635, 33.635]]
];

// Controller tray: the room cut from the ledges for a finger nail.
CONTROLLER_SCOOP_CUTTER = [[29.45, 40.45], [30.635, 33.645], [-0.01, 8.9]];

// Controller tray: the retaining tongue and the block at its root.
CONTROLLER_TONGUE_BOXES = [[[30.95, 38.95], [-11.0, 34.165], [0.0, 2.2]], [[29.85, 40.05], [-15.0, -11.0], [0.0, 2.2]]];

// Controller tray: the lip of the tongue, [outline (Y, Z), X span].
CONTROLLER_TONGUE_LIP = [[[32.965, 2.2], [34.165, 2.2], [34.165, 6.01], [32.965, 6.01]], [30.95, 38.95]];

// Controller tray: the window of the battery plug through the +Y side wall.
CONTROLLER_PLUG_WINDOW = [[15.35, 23.35], [24.93, 33.645], [30.0, 46.93]];

// Controller tray: the way of the lead from the bay to the window, [outline (Y, Z), X span].
CONTROLLER_LEAD_WAY = [[[29.635, 30.0], [33.645, 30.0], [33.645, 39.1], [29.635, 35.1]], [23.35, 29.15]];

// Controller tray: the two cells of the battery, each [start of its axis, diameter, length along Y] (display model).
CONTROLLER_BATTERY_CELLS = [[[34.95, -33.535, 12.46], 18.9, 66.0], [[34.95, -33.535, 30.76], 18.9, 66.0]];

// Controller tray: the web of the battery and its lead (display model).
CONTROLLER_BATTERY_BOXES = [
    [[30.95, 38.95], [-33.535, 32.465], [12.46, 30.76]],
    [[31.5, 37.5], [32.465, 33.965], [31.01, 35.01]]
];

// Controller tray: the plug of the battery lead in the PowerBoost's socket (display model).
CONTROLLER_PLUG_BOX = [[16.35, 22.35], [24.93, 32.93], [37.93, 45.93]];

// Controller tray: the push button as [body rod, bush rod] (display model).
CONTROLLER_BUTTON = [
    [[17.35, -18.0, 33.0], [17.35, -18.0, 53.0], 10.0],
    [[17.35, -18.0, 53.0], [17.35, -18.0, 56.0], 7.2]
];

// Controller tray: the light sensor in its counterbore (display model).
CONTROLLER_SENSOR = [[17.35, -6.0, 53.8], [17.35, -6.0, 56.0], 5.0];

// Controller tray: the bosses of the PowerBoost, each [box, gusset outline (X, Z), Y span].
CONTROLLER_BOSSES = [
    [
        [[11.55, 14.75], [1.41, 7.81], [46.86, 53.0]],
        [[11.55, 43.66], [14.75, 46.86], [11.55, 46.86]],
        [1.41, 7.81]
    ],
    [
        [[11.55, 14.75], [19.19, 25.59], [46.86, 53.0]],
        [[11.55, 43.66], [14.75, 46.86], [11.55, 46.86]],
        [19.19, 25.59]
    ]
];

// Controller tray: the pilot holes through the bosses, as rods along X.
CONTROLLER_BOSS_HOLES = [
    [[11.55, 4.61, 50.06], [14.75, 4.61, 50.06], 1.6],
    [[11.55, 22.39, 50.06], [14.75, 22.39, 50.06], 1.6]
];

// Controller tray: the screwdriver holes, as rods along X.
CONTROLLER_ACCESS_HOLES = [
    [[23.15, 4.61, 50.06], [46.75, 4.61, 50.06], 5.0],
    [[23.15, 22.39, 50.06], [46.75, 22.39, 50.06], 5.0]
];

// PowerBoost: its board (display model).
POWERBOOST_PLATE_BOX = [[14.75, 16.35], [2.07, 24.93], [16.53, 52.6]];

// PowerBoost: the holes of its board, as rods along X.
POWERBOOST_PLATE_HOLES = [
    [[14.75, 4.61, 50.06], [16.35, 4.61, 50.06], 2.5],
    [[14.75, 22.39, 50.06], [16.35, 22.39, 50.06], 2.5]
];

// PowerBoost: its parts (display model).
POWERBOOST_COMPONENT_BOXES = [
    [[16.35, 19.35], [9.75, 17.25], [47.0, 52.6]],
    [[16.35, 22.35], [17.57, 24.93], [37.93, 45.93]],
    [[16.35, 20.85], [15.47, 20.47], [25.7, 30.7]],
    [[16.35, 19.35], [5.07, 21.07], [18.6, 47.0]]
];

// PowerBoost: the shafts and heads of its two screws, as rods along X.
POWERBOOST_SCREW_RODS = [
    [[12.35, 4.61, 50.06], [16.35, 4.61, 50.06], 2.0],
    [[12.35, 22.39, 50.06], [16.35, 22.39, 50.06], 2.0],
    [[16.35, 4.61, 50.06], [17.95, 4.61, 50.06], 4.0],
    [[16.35, 22.39, 50.06], [17.95, 22.39, 50.06], 4.0]
];

// Controller board parts from pcb/controller_board/placement.json: [reference, centre x, centre y, size x, size y, height] (driver board frame).
CONTROLLER_BOARD_COMPONENTS = [
    ["C1", 11.8, 11.2, 6.7, 6.7, 5.7],
    ["C2", 17.4, 6.2, 2.1, 1.35, 1.45],
    ["C3", 14.8, 16.4, 2.1, 1.35, 1.45],
    ["C4", 17.4, 21.0, 0.9, 1.7, 0.9],
    ["C5", 22.7, 10.3, 1.7, 0.9, 0.9],
    ["C6", 31.199999, 27.8, 1.7, 0.9, 0.9],
    ["C7", 37.5, 19.4, 0.9, 1.7, 0.9],
    ["C8", 53.0, 17.9, 1.35, 2.1, 1.45],
    ["C9", 50.6, 11.2, 6.7, 6.7, 5.7],
    ["C10", 18.4, 10.7, 2.1, 1.35, 1.45],
    ["C11", 37.2, 13.0, 0.9, 1.7, 0.9],
    ["C12", 29.199999, 13.0, 0.9, 1.7, 0.9],
    ["C13", 32.199999, 10.4, 1.7, 0.9, 0.9],
    ["C14", 40.4, 13.0, 0.9, 1.7, 0.9],
    ["D1", 49.6, 35.400001, 1.7, 0.9, 0.8],
    ["Q1", 21.8, 7.4, 1.4, 3.0, 1.3],
    ["Q2", 23.3, 15.0, 3.0, 1.4, 1.3],
    ["R1", 18.4, 13.4, 0.925, 1.7, 0.55],
    ["R3", 18.2, 8.6, 1.7, 0.925, 0.55],
    ["R4", 22.7, 12.1, 1.7, 0.925, 0.55],
    ["R5", 22.6, 18.6, 1.7, 0.925, 0.55],
    ["R6", 49.6, 17.2, 1.7, 0.925, 0.55],
    ["R7", 51.3, 24.27, 1.7, 0.925, 0.55],
    ["R8", 51.3, 21.73, 1.7, 0.925, 0.55],
    ["R9", 46.0, 35.400001, 1.7, 0.925, 0.55],
    ["R10", 35.3, 10.4, 1.7, 0.925, 0.55],
    ["R11", 26.8, 13.9, 1.7, 0.925, 0.55],
    ["R12", 26.8, 12.1, 1.7, 0.925, 0.55],
    ["R13", 35.6, 13.0, 0.925, 1.7, 0.55],
    ["R14", 30.8, 13.0, 0.925, 1.7, 0.55],
    ["R15", 34.0, 13.0, 0.925, 1.7, 0.55],
    ["R16", 42.0, 13.0, 0.925, 1.7, 0.55],
    ["R17", 32.4, 13.0, 0.925, 1.7, 0.55],
    ["R18", 38.8, 13.0, 0.925, 1.7, 0.55],
    ["U1", 31.199999, 21.0, 7.1, 7.1, 1.2],
    ["U2", 18.4, 17.4, 3.0, 1.4, 1.3]
];

// Room for the solder joint of every plated hole of the controller board behind it, as rods along X.
CONTROLLER_JOINT_RODS = [
    [[8.45, -27.55, 21.75], [10.45, -27.55, 21.75], 2.0],
    [[8.45, -27.55, 24.29], [10.45, -27.55, 24.29], 2.0],
    [[8.45, -27.55, 26.83], [10.45, -27.55, 26.83], 2.0],
    [[8.45, -27.55, 29.37], [10.45, -27.55, 29.37], 2.0],
    [[8.45, -27.55, 31.91], [10.45, -27.55, 31.91], 2.0],
    [[8.45, -27.55, 34.45], [10.45, -27.55, 34.45], 2.0],
    [[8.45, -8.889999, 6.65], [10.45, -8.889999, 6.65], 2.0],
    [[8.45, -6.349999, 6.65], [10.45, -6.349999, 6.65], 2.0],
    [[8.45, -3.809999, 6.65], [10.45, -3.809999, 6.65], 2.0],
    [[8.45, -1.269999, 6.65], [10.45, -1.269999, 6.65], 2.0],
    [[8.45, 1.270001, 6.65], [10.45, 1.270001, 6.65], 2.0],
    [[8.45, 3.810001, 6.65], [10.45, 3.810001, 6.65], 2.0],
    [[8.45, 6.350001, 6.65], [10.45, 6.350001, 6.65], 2.0],
    [[8.45, 8.890001, 6.65], [10.45, 8.890001, 6.65], 2.0]
];

