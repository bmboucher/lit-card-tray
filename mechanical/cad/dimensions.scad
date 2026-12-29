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
// Measured on the soldered boards on 2026-12-28: the solder joints add at most ``LED_SOLDER_JOINT_HEIGHT`` under a board
// and the screw heads ``LED_SCREW_HEAD_MEASURED_HEIGHT``. The first tray had 4 here; 2 of it were given up.
LED_BOARD_BOTTOM_Z = 2.0;

// Largest height of a solder joint below an LED board, measured on 2026-12-28.
LED_SOLDER_JOINT_HEIGHT = 1.7;

// Height of the heads of the screws that hold the LED boards, measured on 2026-12-28.
LED_SCREW_HEAD_MEASURED_HEIGHT = 1.2;

// Finished thickness of the LED board: the standard 1.6 mm, at which the boards were ordered.
LED_BOARD_THICKNESS = 1.6;

// Row-frame Z of the underside of the tray's floor and of the tops of the LED boards, and of the tops of the rails of the
// tray (its foot, Z 0 to BODY_BOTTOM_Z).
BODY_BOTTOM_Z = 3.6;

// LED body height above the board (KT-0603W datasheet: 0.6 with a tolerance of 0.1).
LED_BODY_HEIGHT = 0.6;

// Height of the cavities that hold the LEDs and resistors, from the body underside to their roof.
LED_CAVITY_HEIGHT = 1.4;

// Row-frame Z of the tops of the side walls and of the decks of the back and front block.
WALL_TOP_Z = 56.0;

// ===== LEANING SLOTS =====

// Angle from vertical of the slot faces, the divider sheets and the leaning cards of the regular tray; card tops lean
// toward -X.
LEAN_ANGLE = 27.0;

// Centre-to-centre spacing of adjacent slots along X, and the length of a cell.
SLOT_PITCH = 10.0;

// Row-frame X of the centre of the floor of slot 0, at the back of the row; slot k is SLOT_PITCH * k further on.
FIRST_SLOT_CENTER_X = 51.0;

// Row-frame X where the cells begin; cell k holds slot k and is SLOT_PITCH long.
ROW_CELLS_START_X = 46.0;

// Thickness of each long side wall; thick enough for the joint keys.
SIDE_WALL_THICKNESS = 3.4;

// Clear width between the side walls (60.47).
POCKET_WIDTH = 60.47;

// ===== FLOOR AND LED CAVITIES =====

// Length along X of the cavity under each divider sheet that holds the LEDs, resistors and rails.
LED_CAVITY_LENGTH = 4.0;

// Width across the row of each LED cavity.
LED_CAVITY_WIDTH = 58.4;

// Thickness of the printed bridge that roofs the hollow under the back block.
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

// Length of an M2 heat-set insert.
INSERT_LENGTH = 3.0;

// Outer diameter of the M2 heat-set insert in hand, measured over the knurls.
INSERT_OUTER_DIAMETER = 3.0;

// Diameter of the smooth lead-in end of the same insert, measured.
INSERT_PILOT_DIAMETER = 2.7;

// Diameter of the insert holes whose axis is horizontal when the piece is printed: the lugs of the driver board and of
// the controller board, the PowerBoost bosses and PowerBoost lugs and the upper joint bosses of the controller tray. Chosen from the insert fit
// coupon printed on 2026-12-28 with the inserts measured in ``INSERT_OUTER_DIAMETER`` and ``INSERT_PILOT_DIAMETER``. An
// installed insert is modelled as a cylinder that fills its hole: the knurls of the real insert melt into the wall.
INSERT_HOLE_DIAMETER_HORIZONTAL = 2.9;

// Diameter of the insert holes whose axis is vertical when the piece is printed: the LED board holes in the tray floor,
// the lower joint lugs of the back piece of the controller tray and the test jig spacer. Chosen from the insert fit coupon
// printed on 2026-12-28 with the inserts measured in ``INSERT_OUTER_DIAMETER`` and ``INSERT_PILOT_DIAMETER``. An installed
// insert is modelled as a cylinder that fills its hole: the knurls of the real insert melt into the wall.
INSERT_HOLE_DIAMETER_VERTICAL = 2.8;

// Depth of the insert holes in the underside of the tray's floor: the length of the insert and 0.2 beyond it. The holes
// end below the seat ramps of the slots.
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

// ===== ACRYLIC DIVIDER SHEETS =====

// Nominal thickness of the acrylic sheet.
DIVIDER_SHEET_THICKNESS = 3.0;

// Fraction by which the thickness of cast acrylic may differ from nominal.
DIVIDER_SHEET_THICKNESS_TOLERANCE = 0.1;

// Size of a divider sheet across the row: the pocket width plus the two side wall grooves, less the clearance.
DIVIDER_SHEET_WIDTH = 63.0;

// Finished size of a divider sheet up the lean, from its bottom edge to the tip of its bevelled top edge, which then
// lies at the top of the side walls.
DIVIDER_SHEET_LENGTH = 57.2;

// Extra length of the laser-cut blank at the top edge, removed when the bevel is sanded.
DIVIDER_SANDING_ALLOWANCE = 1.0;

// Angle between the bevelled top edge and the faces of the sheet. The bevel slopes down from the rear face (which looks
// at the card fronts of the lit pile) to the front face (which the next pile leans on).
DIVIDER_BEVEL_ANGLE = 30.0;

// Engraved heights of the matt band of the trial sheets with a square top edge, one drawing each. The band starts
// ``DIVIDER_MATT_BAND_INSET`` below the top edge.
DIVIDER_MATT_BAND_HEIGHTS = [6.0, 10.0];

// Distance kept between the outline of the engraved band and the cut edges of the sheet: Ponoko advises at least 1 mm
// between the elements of a drawing.
DIVIDER_MATT_BAND_INSET = 1.0;

// Folder under mechanical/ that holds the laser cutting drawings.
DIVIDER_DXF_DIR = "dxf";

// Width, perpendicular to the lean, of each groove in the side walls and of the slot through the floor that holds a
// divider sheet. The thickness of cast acrylic may differ from nominal by 10 percent.
DIVIDER_GROOVE_WIDTH = 3.5;

// Depth of the groove into each side wall.
DIVIDER_GROOVE_DEPTH = 1.5;

// Part of the groove width, measured back from the front wall of the groove, that the seat plane closes at the bottom:
// the bottom edge of the sheet stands on it. The rest of the width is open down to the LED cavity.
DIVIDER_LEDGE_WIDTH = 1.4;

// Vertical distance from the top of an LED up to the middle of the opening under its divider sheet.
LED_TO_DIVIDER_GAP = 1.3;

// Row-frame Z of the back, lowest, edge of each seat (6.385281): where the front face of a sheet of nominal thickness
// meets the seat plane of its groove. The seat of a slot is a ramp perpendicular to the sheets that rises from there.
CARD_SEAT_Z = 6.385281474;

// Perpendicular thickness of the printed wall between slot 0 and the hollow.
BACK_WALL_THICKNESS = 2.66;

// Unsleeved cards that fill the clear width of a slot between two divider sheets (19).
FULL_SLOT_CARD_COUNT = 19;

// File name, without extension, of the drawing of the blank that gets the sanded bevel.
DIVIDER_BEVEL_BLANK_STEM = "divider_bevel_blank";

// Start of the file names of the matt band drawings; the band height follows it.
DIVIDER_MATT_BAND_STEM = "divider_matt_band";

// File name of the picture of the drawings, in the renders folder.
DIVIDER_PICTURE_NAME = "divider_sheets.png";

// DXF version of the drawings (AutoCAD 2007), which Ponoko's help names as the most compatible.
DIVIDER_DXF_VERSION = "AC1021";

// Value of the DXF header variable $INSUNITS for millimetres.
DIVIDER_DXF_UNITS = 4;

// Value of the DXF header variable $MEASUREMENT for metric drawings.
DIVIDER_DXF_MEASUREMENT = 1;

// Layer of the cutting outline.
DIVIDER_DXF_CUT_LAYER = "CUT";

// Layer of the outline of an area engraving.
DIVIDER_DXF_ENGRAVE_LAYER = "ENGRAVE_AREA";

// AutoCAD colour index of cutting lines: blue.
DIVIDER_DXF_CUT_COLOR = 5;

// AutoCAD colour index of area engraving outlines: gray.
DIVIDER_DXF_ENGRAVE_COLOR = 8;

// ===== SPLIT OF THE TRAY INTO PRINTED PIECES =====

// Index of the first divider sheet of the front piece: the cut of the body runs between the groove before this
// one and this one.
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

// ===== UPDI HEADER (J3 OF BOTH BOARDS) =====

// Board (x, y) of the hole of pin 1 (UPDI) of J3, on the driver board and on the controller board. The other holes
// follow toward +x as seen from the front. The two boards share the places so that the tail relief of the test jig's spacer
// under the driver board's J3 takes the tails of the controller board's header.
UPDI_HEADER_PIN_1 = [35.0, 35.0];

// Pins of J3: UPDI, ground and 3.3 V.
UPDI_HEADER_PIN_COUNT = 3;

// Pin spacing of J3. The controller board's J3 is fitted: a right-angle 2.54 mm pin header of the same make as the
// chain's (``CHAIN_HEADER_*``, ``CHAIN_BODY_HEIGHT``, ``CHAIN_PIN_AXIS_HEIGHT``), its pins pointing up past the board's
// top edge.
UPDI_HEADER_PIN_PITCH = 2.54;

// ===== DRIVER COMPARTMENT =====

// Thickness along X of the wall between the driver compartment and the hollow under the back block.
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

// Lean from vertical of the cut and keys between the middle and front piece of the controller tray, the largest lean
// allowed for its cards, and the lean of the reference stack of ``CONTROLLER_LID_GAP``.
CONTROLLER_LEAN_ANGLE = 30.0;

// Z at and below which the cut between the middle and front piece is vertical; the card seat of the reference stack.
CONTROLLER_CARD_SEAT_Z = 10.0;

// Underside of the back end of the controller tray and the height of its rails (that of the first regular tray).
CONTROLLER_BODY_BOTTOM_Z = 5.6;

// Width of the slot behind the cut of the card bin, which places the cut (the slot width of the first regular tray).
CONTROLLER_SPLIT_THICKNESS = 6.0;

// X of the cut between the middle and front piece of the controller tray at and below its seat (164.464102).
CONTROLLER_SPLIT_X = 164.464101615;

// Gap to the lid of the card leaning in the controller tray (3.291675): that over a pile of ten in the first regular
// tray.
CONTROLLER_LID_GAP = 3.291688256;

// Thickness of the deck, which covers the chamber in front of the compartment wall.
CONTROLLER_DECK_THICKNESS = 3.0;

// Thickness of the floor of the card bin, which lies on the box floor.
CONTROLLER_FLOOR_THICKNESS = 2.0;

// Thickness along X of the front wall of the card bin.
CONTROLLER_FRONT_WALL_THICKNESS = 3.4;

// Row-frame Y of the push button in the deck.
CONTROLLER_BUTTON_ROW_Y = -19.0;

// Diameter of the hole through the deck for the bush of a push button.
CONTROLLER_BUTTON_HOLE_DIAMETER = 7.2;

// Largest diameter of the body of a push button, under the deck.
CONTROLLER_BUTTON_BODY_DIAMETER = 10.0;

// Room for the body and the wires of a push button below the deck.
CONTROLLER_BUTTON_BODY_DEPTH = 20.0;

// Row-frame Y of the light sensor in the deck.
CONTROLLER_SENSOR_ROW_Y = -8.0;

// Diameter of the seat in the top of the deck that holds the 5 mm light sensor, above the cone at its bottom.
CONTROLLER_SENSOR_SEAT_DIAMETER = 5.4;

// Depth below the top of the deck at which the 5 mm body meets the 45 degree cone of its seat.
CONTROLLER_SENSOR_SEAT_DEPTH = 2.2;

// Diameter of the hole for the sensor leads, from the bottom of the cone of the sensor's seat through the deck.
CONTROLLER_SENSOR_LEAD_HOLE_DIAMETER = 4.0;

// Depth of the blind pocket in the compartment face of the panel behind the holes of the controller board's programming
// header (J3). With the 1.5 mm between the board and the panel it gives the tails and joints CHAIN_JOINT_LENGTH of room
// and 0.5 mm beyond it, and it leaves 0.6 mm of the panel.
CONTROLLER_PROGRAM_RELIEF_DEPTH = 1.0;

// Housing of the 3-pin female connector (2.54 mm, "dupont") that is pushed down onto J3 to reflash the controller with
// the box assembled: across the row of pins (row X), along it (row Y) and its length (row Z).
CONTROLLER_PROGRAM_SOCKET_SIZE = [2.54, 7.62, 14.0];

// Gap on every side between that housing and the opening through the top of the back piece.
CONTROLLER_PROGRAM_SOCKET_CLEARANCE = 0.5;

// X of the line in which the front face of the slanted wall meets the floor of the card bin.
CONTROLLER_SLANT_FOOT_X = 52.2;

// Thickness of the slanted wall, perpendicular to its faces.
CONTROLLER_SLANT_WALL_THICKNESS = 2.0;

// Distance of the axes of the button and the sensor from the front face of the compartment wall.
CONTROLLER_DECK_HOLE_OFFSET = 5.8;

// Modelled gap between the back and the middle piece where they butt: the compartment wall against the side walls
// and floor, and the deck underside against the wall tops and the ledge.
CONTROLLER_SEAM_GAP = 0.1;

// Gap between the front edge of the deck and the head of the slanted wall (along X), and between each locating
// tenon and its side wall.
CONTROLLER_LAP_GAP = 0.15;

// Height of the vertical land at the bottom of the front edge of the deck.
CONTROLLER_LAP_LAND = 0.8;

// Width along X of the ledge of the slanted wall under the front edge of the deck.
CONTROLLER_LEDGE_WIDTH = 1.5;

// Z at which the gusset under the ledge leaves the back face of the slanted wall.
CONTROLLER_LEDGE_GUSSET_Z = 49.5;

// Z extent of the two locating tenons on the front face of the compartment wall.
CONTROLLER_TENON_Z_SPAN = [30.0, 40.0];

// How far a tenon stands out of the compartment wall (X); its upper end is cut back at 45 degrees over the same length.
CONTROLLER_TENON_LENGTH = 3.0;

// Width along Y of a tenon.
CONTROLLER_TENON_WIDTH = 1.5;

// Distance from the centreline of the two screws that join the back and the middle piece.
CONTROLLER_JOINT_SCREW_Y = 28.4;

// Row-frame Z of the two joint screws.
CONTROLLER_JOINT_SCREW_Z = 50.0;

// Diameter of the room kept free for the head of a joint screw and the screwdriver; also the diameter of the head
// recess of a lower joint screw.
CONTROLLER_JOINT_COUNTERBORE_DIAMETER = 4.4;

// Length along X of an insert boss of the joint.
CONTROLLER_JOINT_BOSS_LENGTH = 4.0;

// Wall of a joint boss beside its insert hole, toward the centreline.
CONTROLLER_JOINT_BOSS_WALL = 1.4;

// Wall of a joint boss below its insert hole.
CONTROLLER_JOINT_BOSS_FLOOR = 1.6;

// Distance from the centreline of the two screws from below that join the back and the middle piece.
CONTROLLER_LOWER_JOINT_SCREW_Y = 22.0;

// How far in front of the panel the axes of the lower joint screws are.
CONTROLLER_LOWER_JOINT_SCREW_OFFSET = 3.65;

// Half the width along Y of a lug of the back piece that takes the insert of a lower joint screw.
CONTROLLER_LOWER_JOINT_LUG_HALF_WIDTH = 3.2;

// Length along X of such a lug in front of the panel.
CONTROLLER_LOWER_JOINT_LUG_LENGTH = 6.65;

// Height of such a lug at its free end; from there its top rises at 45 degrees to the panel.
CONTROLLER_LOWER_JOINT_LUG_TIP_HEIGHT = 4.7;

// Row-frame Z of the top of the pad of the middle piece under such a lug.
CONTROLLER_LOWER_JOINT_PAD_TOP_Z = 3.2;

// Depth of the recess in the underside of the middle piece for the head of a lower joint screw.
CONTROLLER_LOWER_JOINT_HEAD_RECESS_DEPTH = 1.8;

// X of the back edge of each air inlet slot in the +Y side wall.
CONTROLLER_INLET_X = [13.6, 16.6, 19.6];

// Width along X of an inlet slot.
CONTROLLER_INLET_WIDTH = 1.6;

// Z extent of the straight part of an inlet slot; a 45 degree point of half its width closes it.
CONTROLLER_INLET_Z_SPAN = [8.0, 26.0];

// Width along X of a slit of the grille at the surfaces of the deck.
CONTROLLER_GRILLE_SLIT_WIDTH = 1.2;

// Distance along X from slit to slit.
CONTROLLER_GRILLE_PITCH = 2.4;

// How far a slit moves toward +X from the top of the deck to its underside.
CONTROLLER_GRILLE_SHIFT = 1.5;

// Length along Y of a slit between two cross ribs.
CONTROLLER_GRILLE_SEGMENT_LENGTH = 12.0;

// Width along Y of a cross rib.
CONTROLLER_GRILLE_CROSS_RIB = 1.6;

// Solid margin of the deck along the compartment wall and along its front edge.
CONTROLLER_GRILLE_EDGE_MARGIN = 2.0;

// Largest distance of a slit from the centreline.
CONTROLLER_GRILLE_SIDE_LIMIT = 28.0;

// A clipped slit shorter than this is left out.
CONTROLLER_GRILLE_MIN_SLIT_LENGTH = 3.0;

// Radius of the solid zone of the deck round the axis of the button.
CONTROLLER_BUTTON_ZONE_RADIUS = 9.0;

// Radius of the solid zone of the deck round the axis of the sensor.
CONTROLLER_SENSOR_ZONE_RADIUS = 5.5;

// Solid frame of the deck round the USB opening.
CONTROLLER_USB_FRAME = 2.0;

// Solid margin round the plan outline of the PowerBoost with its bosses, and of the joint bosses.
CONTROLLER_GRILLE_PART_MARGIN = 1.0;

// ===== CONTROLLER BATTERY BAY =====

// Length of the battery pack (along Y in the tray), without its lead.
CONTROLLER_BATTERY_LENGTH = 66.0;

// Length of the battery pack with the two wires that lie across the insulating insert of one end (the +Y end): the
// difference from CONTROLLER_BATTERY_LENGTH is the diameter of one wire.
CONTROLLER_BATTERY_LENGTH_WITH_LEAD = 67.5;

// Long side of the obround section of the pack's sleeve: its height, along the slant in the tray.
CONTROLLER_BATTERY_HEIGHT = 37.2;

// Short side of the obround section of the pack's sleeve, which is the diameter of its round edges.
CONTROLLER_BATTERY_THICKNESS = 18.9;

// Row-frame Z of the lowest line of the pack.
CONTROLLER_BATTERY_BOTTOM_Z = 3.01;

// Distance of the -Y end of the battery inside the -Y face of the tray, which faces the next tray.
CONTROLLER_BATTERY_END_MARGIN = 0.1;

// Clearance round the pack in the holes of the two side walls and at the slanted wall.
CONTROLLER_BAY_CLEARANCE = 0.35;

// Width along X of the flat top of the bay (a printed bridge).
CONTROLLER_BAY_ROOF_WIDTH = 8.0;

// Width along X of the channel in which the tongue lies, cut through the floor, the cradle and the +Y wall below the
// battery bay.
CONTROLLER_BAY_CHANNEL_WIDTH = 9.2;

// Width along X of the retaining tongue.
CONTROLLER_TONGUE_WIDTH = 8.0;

// Thickness along Z of the retaining tongue.
CONTROLLER_TONGUE_THICKNESS = 2.2;

// Row-frame Y of the fixed end of the tongue; it reaches from there toward +Y.
CONTROLLER_TONGUE_ROOT_Y = -11.0;

// Distance from the +Y end of the battery to the lip of the tongue.
CONTROLLER_LIP_GAP = 0.5;

// Length along Y of the lip, which is also the depth of its flat top. Both its faces are upright: it has no lead-in, so
// the tongue is held down while the pack goes in.
CONTROLLER_LIP_LENGTH = 1.0;

// Row-frame Z of the top of the lip.
CONTROLLER_LIP_TOP_Z = 6.01;

// How far below the lowest line of the pack the top of the lip is bent to free the pack.
CONTROLLER_RELEASE_MARGIN = 0.3;

// Width along X of the room cut from the cradle and the +Y wall beside the tip of the tongue, for a finger nail.
CONTROLLER_SCOOP_WIDTH = 11.0;

// Length along Y of that room, inward from the face.
CONTROLLER_SCOOP_LENGTH = 3.0;

// Envelope of the battery plug mated with the PowerBoost's socket (along Y, along Z, along X).
CONTROLLER_PLUG_SIZE = [8.0, 8.0, 6.0];

// Wall left on the -Y face of the tray, which closes the battery bay there.
CONTROLLER_BAY_SKIN_THICKNESS = 0.6;

// Half the width along X of the cradle behind the axis of the pack's lower round edge.
CONTROLLER_CRADLE_HALF_WIDTH = 8.0;

// Width of the lead notch in the +Y side wall, along the flat of the pack.
CONTROLLER_LEAD_NOTCH_WIDTH = 5.7;

// Depth of the lead notch, perpendicular to the flat of the pack.
CONTROLLER_LEAD_NOTCH_DEPTH = 2.2;

// Assumed length of the battery lead from the edge of the pack to its plug (not measured).
CONTROLLER_BATTERY_LEAD_FREE_LENGTH = 100.0;

// Assumed width of the two wires of the lead side by side (not measured).
CONTROLLER_BATTERY_WIRE_PAIR_WIDTH = 3.0;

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

// Board (x, y) of the two shield leg holes of the USB-A footprint, which hold the lower end of the board with screws:
// plated, 2.9 mm pads, on no net. From Adafruit's Eagle board file of the PowerBoost 1000C Rev B.
POWERBOOST_SHIELD_HOLES = [[33.909, 5.1775], [33.909, 18.3175]];

// Drill of the two shield leg holes, which an M2 screw passes. From Adafruit's Eagle board file of the PowerBoost 1000C
// Rev B.
POWERBOOST_SHIELD_HOLE_DIAMETER = 2.3;

// Board (x, y) of the four pin holes of the USB-A footprint (5V, D-, D+, GND), whose solder joints may stand out of the
// back face beside the lower screws. From Adafruit's Eagle board file of the PowerBoost 1000C Rev B.
POWERBOOST_USB_A_PIN_PADS = [[31.199, 8.2475], [31.199, 10.7475], [31.199, 12.7475], [31.199, 15.2475]];

// Board (x, y) of the two pads of the terminal block footprint (5V, GND), between the two shield leg holes. From
// Adafruit's Eagle board file of the PowerBoost 1000C Rev B.
POWERBOOST_TERMINAL_PADS = [[33.909, 10.0475], [33.909, 13.5475]];

// Board (x, y) of the eight pads of the header along the edge at y = 0 (pin 7 GND, pin 8 5V are the last two). From
// Adafruit's Eagle board file of the PowerBoost 1000C Rev B.
POWERBOOST_HEADER_PADS = [
    [12.827, 1.27],
    [15.367, 1.27],
    [17.907, 1.27],
    [20.447, 1.27],
    [22.987, 1.27],
    [25.527, 1.27],
    [28.067, 1.27],
    [30.607, 1.27]
];

// Room round the axis of a through-hole pad for its solder joint and wire on the back face of the PowerBoost. The pad
// positions it is used with are from Adafruit's Eagle board file of the PowerBoost 1000C Rev B.
POWERBOOST_BACK_JOINT_RADIUS = 1.1;

// How far such a solder joint stands out of the back face of the PowerBoost, taken as for the joints of the other
// boards.
POWERBOOST_BACK_JOINT_LENGTH = 2.0;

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

// Board x span and y span of the block that stands for all other parts. It ends at x = 30: the USB-A socket and the
// terminal block are not fitted, so nothing on the component face stands beyond x = 29.45 inside this y span, and the heads
// of the two lower screws lie there.
POWERBOOST_PARTS_AREA = [[5.6, 30.0], [3.0, 19.0]];

// Height of that block.
POWERBOOST_PARTS_HEIGHT = 3.0;

// Row-frame Y of the middle of the PowerBoost.
CONTROLLER_POWERBOOST_ROW_Y = 6.5;

// Row-frame Z of the edge of the PowerBoost with the micro-B connector.
CONTROLLER_POWERBOOST_TOP_Z = 50.1;

// Height of the two bosses and the two lugs of the PowerBoost in front of the compartment wall: room for solder tails,
// and the depth of the insert holes, which therefore end at the face of the wall and leave the compartment wall whole.
CONTROLLER_POWERBOOST_STANDOFF = 3.2;

// Half the size in Y and Z of a boss of the PowerBoost round its hole.
CONTROLLER_BOSS_HALF_SIZE = 3.2;

// Half the width in Y of a PowerBoost lug, and how far it reaches below the axis of its hole: 1.5 mm of wall
// beside and below the insert hole.
CONTROLLER_POWERBOOST_LUG_HALF_SIZE = 2.95;

// Height of the flat ridge of a PowerBoost lug above the axis of its hole. Its two shoulders fall from the ridge to its sides
// at 45 degrees, away from the solder joints of the pads beside it.
CONTROLLER_POWERBOOST_LUG_TOP_HEIGHT = 2.8;

// Half the width in Y of that ridge, and of the 45 degree gusset over it.
CONTROLLER_POWERBOOST_LUG_RIDGE_HALF_WIDTH = 0.8;

// Size (along X, along Y) of the plastic sheath of the micro-B plug, measured on the reference cable: a rectangle with
// two semicircular ends.
CONTROLLER_USB_PLUG_SHEATH_SIZE = [5.8, 10.1];

// Room round the sheath of the USB plug on each side in the opening of the deck.
CONTROLLER_USB_PLUG_MARGIN = 0.5;

// ===== MECHANICAL FIT-CHECK MODEL =====

// Placeholder LED body size along its long axis (along y on the board).
LED_BODY_LENGTH = 1.6;

// Placeholder LED body size across its long axis (along x on the board).
LED_BODY_WIDTH = 0.8;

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

// Largest overlap volume still treated as zero between bodies that touch on sloped faces: a divider sheet on the rear
// wall of its groove and on its seat, and the walls of the column under a face printed on support. The rounding of the
// meshes gives up to 0.005; a real interference of 0.01 mm over the 150 mm^2 of one groove face is 1.5 mm^3.
TOUCHING_OVERLAP_TOLERANCE_MM3 = 0.01;

// Largest difference between a measured clearance and the value the design expects.
EXPECTATION_TOLERANCE_MM = 0.001;

// Length along X of each solder link between the facing back-end and front-end pads of the two LED boards (on their back faces).
SEAM_LINK_LENGTH = 3.0;

// Width along Y of each seam solder link.
SEAM_LINK_WIDTH = 0.8;

// Height of each seam solder link below the back face of the LED boards.
SEAM_LINK_HEIGHT = 0.9;

// Distance a drawn card stack is kept from the face and the seat ramp it rests on, so that the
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

// Row-frame Z of the roof of the LED cavities.
CAVITY_TOP_Z = 5.0;

// Row-frame X of the back end of the floor of each slot (24 values).
SLOT_FLOOR_STARTS = [
    42.737462722,
    52.737462722,
    62.737462722,
    72.737462722,
    82.737462722,
    92.737462722,
    102.737462722,
    112.737462722,
    122.737462722,
    132.737462722,
    142.737462722,
    152.737462722,
    162.737462722,
    172.737462722,
    182.737462722,
    192.737462722,
    202.737462722,
    212.737462722,
    222.737462722,
    232.737462722,
    242.737462722,
    252.737462722,
    262.737462722,
    272.737462722
];

// X extent of the LED cavity of each sheet (24 spans).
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

// Section (X, Z) of the back block, before the hollow and the compartment are cut out of it.
BACK_BLOCK_PROFILE = [[0.3, 3.6], [42.737462722, 3.6], [42.737462722, 6.385281474], [17.457500964, 56.0], [0.3, 56.0]];

// Section (X, Z) of the floor between the back block and the front end, with its sawtooth of seat ramps.
FLOOR_PROFILE = [
    [42.737462722, 3.6],
    [42.737462722, 6.385281474],
    [48.003369411, 9.068394947],
    [50.06444315, 5.023309975],
    [58.003369411, 9.068394947],
    [60.06444315, 5.023309975],
    [68.003369411, 9.068394947],
    [70.06444315, 5.023309975],
    [78.003369411, 9.068394947],
    [80.06444315, 5.023309975],
    [88.003369411, 9.068394947],
    [90.06444315, 5.023309975],
    [98.003369411, 9.068394947],
    [100.06444315, 5.023309975],
    [108.003369411, 9.068394947],
    [110.06444315, 5.023309975],
    [118.003369411, 9.068394947],
    [120.06444315, 5.023309975],
    [128.003369411, 9.068394947],
    [130.06444315, 5.023309975],
    [138.003369411, 9.068394947],
    [140.06444315, 5.023309975],
    [148.003369411, 9.068394947],
    [150.06444315, 5.023309975],
    [158.003369411, 9.068394947],
    [160.06444315, 5.023309975],
    [168.003369411, 9.068394947],
    [170.06444315, 5.023309975],
    [178.003369411, 9.068394947],
    [180.06444315, 5.023309975],
    [188.003369411, 9.068394947],
    [190.06444315, 5.023309975],
    [198.003369411, 9.068394947],
    [200.06444315, 5.023309975],
    [208.003369411, 9.068394947],
    [210.06444315, 5.023309975],
    [218.003369411, 9.068394947],
    [220.06444315, 5.023309975],
    [228.003369411, 9.068394947],
    [230.06444315, 5.023309975],
    [238.003369411, 9.068394947],
    [240.06444315, 5.023309975],
    [248.003369411, 9.068394947],
    [250.06444315, 5.023309975],
    [258.003369411, 9.068394947],
    [260.06444315, 5.023309975],
    [268.003369411, 9.068394947],
    [270.06444315, 5.023309975],
    [278.003369411, 9.068394947],
    [280.06444315, 5.023309975],
    [283.182965984, 6.612276724],
    [288.7, 6.612276724],
    [288.7, 3.6]
];

// Section (X, Z) of the solid front block above the floor.
FRONT_BLOCK_PROFILE = [[283.182965984, 6.612276724], [288.7, 6.612276724], [288.7, 56.0], [258.018664083, 56.0]];

// Section (X, Z) of each divider sheet in place, with its bevelled top edge (24 profiles).
SHEET_PROFILES = [
    [
        [50.06444315, 5.023309975],
        [52.737462722, 6.385281474],
        [29.128209972, 52.721048949],
        [24.096186565, 55.988883159]
    ],
    [
        [60.06444315, 5.023309975],
        [62.737462722, 6.385281474],
        [39.128209972, 52.721048949],
        [34.096186565, 55.988883159]
    ],
    [
        [70.06444315, 5.023309975],
        [72.737462722, 6.385281474],
        [49.128209972, 52.721048949],
        [44.096186565, 55.988883159]
    ],
    [
        [80.06444315, 5.023309975],
        [82.737462722, 6.385281474],
        [59.128209972, 52.721048949],
        [54.096186565, 55.988883159]
    ],
    [
        [90.06444315, 5.023309975],
        [92.737462722, 6.385281474],
        [69.128209972, 52.721048949],
        [64.096186565, 55.988883159]
    ],
    [
        [100.06444315, 5.023309975],
        [102.737462722, 6.385281474],
        [79.128209972, 52.721048949],
        [74.096186565, 55.988883159]
    ],
    [
        [110.06444315, 5.023309975],
        [112.737462722, 6.385281474],
        [89.128209972, 52.721048949],
        [84.096186565, 55.988883159]
    ],
    [
        [120.06444315, 5.023309975],
        [122.737462722, 6.385281474],
        [99.128209972, 52.721048949],
        [94.096186565, 55.988883159]
    ],
    [
        [130.06444315, 5.023309975],
        [132.737462722, 6.385281474],
        [109.128209972, 52.721048949],
        [104.096186565, 55.988883159]
    ],
    [
        [140.06444315, 5.023309975],
        [142.737462722, 6.385281474],
        [119.128209972, 52.721048949],
        [114.096186565, 55.988883159]
    ],
    [
        [150.06444315, 5.023309975],
        [152.737462722, 6.385281474],
        [129.128209972, 52.721048949],
        [124.096186565, 55.988883159]
    ],
    [
        [160.06444315, 5.023309975],
        [162.737462722, 6.385281474],
        [139.128209972, 52.721048949],
        [134.096186565, 55.988883159]
    ],
    [
        [170.06444315, 5.023309975],
        [172.737462722, 6.385281474],
        [149.128209972, 52.721048949],
        [144.096186565, 55.988883159]
    ],
    [
        [180.06444315, 5.023309975],
        [182.737462722, 6.385281474],
        [159.128209972, 52.721048949],
        [154.096186565, 55.988883159]
    ],
    [
        [190.06444315, 5.023309975],
        [192.737462722, 6.385281474],
        [169.128209972, 52.721048949],
        [164.096186565, 55.988883159]
    ],
    [
        [200.06444315, 5.023309975],
        [202.737462722, 6.385281474],
        [179.128209972, 52.721048949],
        [174.096186565, 55.988883159]
    ],
    [
        [210.06444315, 5.023309975],
        [212.737462722, 6.385281474],
        [189.128209972, 52.721048949],
        [184.096186565, 55.988883159]
    ],
    [
        [220.06444315, 5.023309975],
        [222.737462722, 6.385281474],
        [199.128209972, 52.721048949],
        [194.096186565, 55.988883159]
    ],
    [
        [230.06444315, 5.023309975],
        [232.737462722, 6.385281474],
        [209.128209972, 52.721048949],
        [204.096186565, 55.988883159]
    ],
    [
        [240.06444315, 5.023309975],
        [242.737462722, 6.385281474],
        [219.128209972, 52.721048949],
        [214.096186565, 55.988883159]
    ],
    [
        [250.06444315, 5.023309975],
        [252.737462722, 6.385281474],
        [229.128209972, 52.721048949],
        [224.096186565, 55.988883159]
    ],
    [
        [260.06444315, 5.023309975],
        [262.737462722, 6.385281474],
        [239.128209972, 52.721048949],
        [234.096186565, 55.988883159]
    ],
    [
        [270.06444315, 5.023309975],
        [272.737462722, 6.385281474],
        [249.128209972, 52.721048949],
        [244.096186565, 55.988883159]
    ],
    [
        [280.06444315, 5.023309975],
        [282.737462722, 6.385281474],
        [259.128209972, 52.721048949],
        [254.096186565, 55.988883159]
    ]
];

// Outline (X, Z) of the hollow under the back block; it reaches below the body underside, which it opens.
HOLLOW_CUTTER_PROFILE = [
    [11.55, 3.59],
    [39.75207493, 3.59],
    [39.75207493, 6.385281474],
    [15.491164071, 54.0],
    [11.55, 54.0]
];

// The 12 insert holes of the LED boards in the floor, as rods; they start at the body underside.
LED_INSERT_HOLES = [
    [[56.0, -20.0, 3.6], [56.0, -20.0, 6.8], 2.8],
    [[56.0, 20.0, 3.6], [56.0, 20.0, 6.8], 2.8],
    [[106.0, -20.0, 3.6], [106.0, -20.0, 6.8], 2.8],
    [[106.0, 20.0, 3.6], [106.0, 20.0, 6.8], 2.8],
    [[156.0, -20.0, 3.6], [156.0, -20.0, 6.8], 2.8],
    [[156.0, 20.0, 3.6], [156.0, 20.0, 6.8], 2.8],
    [[176.0, -20.0, 3.6], [176.0, -20.0, 6.8], 2.8],
    [[176.0, 20.0, 3.6], [176.0, 20.0, 6.8], 2.8],
    [[226.0, -20.0, 3.6], [226.0, -20.0, 6.8], 2.8],
    [[226.0, 20.0, 3.6], [226.0, 20.0, 6.8], 2.8],
    [[276.0, -20.0, 3.6], [276.0, -20.0, 6.8], 2.8],
    [[276.0, 20.0, 3.6], [276.0, 20.0, 6.8], 2.8]
];

// Section (X, Z) of the groove of each sheet, from its seat plane to past the wall top (24 profiles).
GROOVE_CUTTER_PROFILES = [
    [
        [50.06444315, 5.023309975],
        [53.182965984, 6.612276724],
        [28.013568828, 56.01],
        [24.085426997, 56.01]
    ],
    [
        [60.06444315, 5.023309975],
        [63.182965984, 6.612276724],
        [38.013568828, 56.01],
        [34.085426997, 56.01]
    ],
    [
        [70.06444315, 5.023309975],
        [73.182965984, 6.612276724],
        [48.013568828, 56.01],
        [44.085426997, 56.01]
    ],
    [
        [80.06444315, 5.023309975],
        [83.182965984, 6.612276724],
        [58.013568828, 56.01],
        [54.085426997, 56.01]
    ],
    [
        [90.06444315, 5.023309975],
        [93.182965984, 6.612276724],
        [68.013568828, 56.01],
        [64.085426997, 56.01]
    ],
    [
        [100.06444315, 5.023309975],
        [103.182965984, 6.612276724],
        [78.013568828, 56.01],
        [74.085426997, 56.01]
    ],
    [
        [110.06444315, 5.023309975],
        [113.182965984, 6.612276724],
        [88.013568828, 56.01],
        [84.085426997, 56.01]
    ],
    [
        [120.06444315, 5.023309975],
        [123.182965984, 6.612276724],
        [98.013568828, 56.01],
        [94.085426997, 56.01]
    ],
    [
        [130.06444315, 5.023309975],
        [133.182965984, 6.612276724],
        [108.013568828, 56.01],
        [104.085426997, 56.01]
    ],
    [
        [140.06444315, 5.023309975],
        [143.182965984, 6.612276724],
        [118.013568828, 56.01],
        [114.085426997, 56.01]
    ],
    [
        [150.06444315, 5.023309975],
        [153.182965984, 6.612276724],
        [128.013568828, 56.01],
        [124.085426997, 56.01]
    ],
    [
        [160.06444315, 5.023309975],
        [163.182965984, 6.612276724],
        [138.013568828, 56.01],
        [134.085426997, 56.01]
    ],
    [
        [170.06444315, 5.023309975],
        [173.182965984, 6.612276724],
        [148.013568828, 56.01],
        [144.085426997, 56.01]
    ],
    [
        [180.06444315, 5.023309975],
        [183.182965984, 6.612276724],
        [158.013568828, 56.01],
        [154.085426997, 56.01]
    ],
    [
        [190.06444315, 5.023309975],
        [193.182965984, 6.612276724],
        [168.013568828, 56.01],
        [164.085426997, 56.01]
    ],
    [
        [200.06444315, 5.023309975],
        [203.182965984, 6.612276724],
        [178.013568828, 56.01],
        [174.085426997, 56.01]
    ],
    [
        [210.06444315, 5.023309975],
        [213.182965984, 6.612276724],
        [188.013568828, 56.01],
        [184.085426997, 56.01]
    ],
    [
        [220.06444315, 5.023309975],
        [223.182965984, 6.612276724],
        [198.013568828, 56.01],
        [194.085426997, 56.01]
    ],
    [
        [230.06444315, 5.023309975],
        [233.182965984, 6.612276724],
        [208.013568828, 56.01],
        [204.085426997, 56.01]
    ],
    [
        [240.06444315, 5.023309975],
        [243.182965984, 6.612276724],
        [218.013568828, 56.01],
        [214.085426997, 56.01]
    ],
    [
        [250.06444315, 5.023309975],
        [253.182965984, 6.612276724],
        [228.013568828, 56.01],
        [224.085426997, 56.01]
    ],
    [
        [260.06444315, 5.023309975],
        [263.182965984, 6.612276724],
        [238.013568828, 56.01],
        [234.085426997, 56.01]
    ],
    [
        [270.06444315, 5.023309975],
        [273.182965984, 6.612276724],
        [248.013568828, 56.01],
        [244.085426997, 56.01]
    ],
    [
        [280.06444315, 5.023309975],
        [283.182965984, 6.612276724],
        [258.013568828, 56.01],
        [254.085426997, 56.01]
    ]
];

// Section (X, Z) of the opening under each sheet; it reaches past the cavity roof and the seat plane, which it opens (24 profiles).
THROAT_CUTTER_PROFILES = [
    [
        [50.08141543, 4.99],
        [52.438300529, 4.99],
        [51.930461596, 5.986690025],
        [50.059347895, 5.033309975]
    ],
    [
        [60.08141543, 4.99],
        [62.438300529, 4.99],
        [61.930461596, 5.986690025],
        [60.059347895, 5.033309975]
    ],
    [
        [70.08141543, 4.99],
        [72.438300529, 4.99],
        [71.930461596, 5.986690025],
        [70.059347895, 5.033309975]
    ],
    [
        [80.08141543, 4.99],
        [82.438300529, 4.99],
        [81.930461596, 5.986690025],
        [80.059347895, 5.033309975]
    ],
    [
        [90.08141543, 4.99],
        [92.438300529, 4.99],
        [91.930461596, 5.986690025],
        [90.059347895, 5.033309975]
    ],
    [
        [100.08141543, 4.99],
        [102.438300529, 4.99],
        [101.930461596, 5.986690025],
        [100.059347895, 5.033309975]
    ],
    [
        [110.08141543, 4.99],
        [112.438300529, 4.99],
        [111.930461596, 5.986690025],
        [110.059347895, 5.033309975]
    ],
    [
        [120.08141543, 4.99],
        [122.438300529, 4.99],
        [121.930461596, 5.986690025],
        [120.059347895, 5.033309975]
    ],
    [
        [130.08141543, 4.99],
        [132.438300529, 4.99],
        [131.930461596, 5.986690025],
        [130.059347895, 5.033309975]
    ],
    [
        [140.08141543, 4.99],
        [142.438300529, 4.99],
        [141.930461596, 5.986690025],
        [140.059347895, 5.033309975]
    ],
    [
        [150.08141543, 4.99],
        [152.438300529, 4.99],
        [151.930461596, 5.986690025],
        [150.059347895, 5.033309975]
    ],
    [
        [160.08141543, 4.99],
        [162.438300529, 4.99],
        [161.930461596, 5.986690025],
        [160.059347895, 5.033309975]
    ],
    [
        [170.08141543, 4.99],
        [172.438300529, 4.99],
        [171.930461596, 5.986690025],
        [170.059347895, 5.033309975]
    ],
    [
        [180.08141543, 4.99],
        [182.438300529, 4.99],
        [181.930461596, 5.986690025],
        [180.059347895, 5.033309975]
    ],
    [
        [190.08141543, 4.99],
        [192.438300529, 4.99],
        [191.930461596, 5.986690025],
        [190.059347895, 5.033309975]
    ],
    [
        [200.08141543, 4.99],
        [202.438300529, 4.99],
        [201.930461596, 5.986690025],
        [200.059347895, 5.033309975]
    ],
    [
        [210.08141543, 4.99],
        [212.438300529, 4.99],
        [211.930461596, 5.986690025],
        [210.059347895, 5.033309975]
    ],
    [
        [220.08141543, 4.99],
        [222.438300529, 4.99],
        [221.930461596, 5.986690025],
        [220.059347895, 5.033309975]
    ],
    [
        [230.08141543, 4.99],
        [232.438300529, 4.99],
        [231.930461596, 5.986690025],
        [230.059347895, 5.033309975]
    ],
    [
        [240.08141543, 4.99],
        [242.438300529, 4.99],
        [241.930461596, 5.986690025],
        [240.059347895, 5.033309975]
    ],
    [
        [250.08141543, 4.99],
        [252.438300529, 4.99],
        [251.930461596, 5.986690025],
        [250.059347895, 5.033309975]
    ],
    [
        [260.08141543, 4.99],
        [262.438300529, 4.99],
        [261.930461596, 5.986690025],
        [260.059347895, 5.033309975]
    ],
    [
        [270.08141543, 4.99],
        [272.438300529, 4.99],
        [271.930461596, 5.986690025],
        [270.059347895, 5.033309975]
    ],
    [
        [280.08141543, 4.99],
        [282.438300529, 4.99],
        [281.930461596, 5.986690025],
        [280.059347895, 5.033309975]
    ]
];

// Outline (X, Z) of the driver compartment; it reaches past the back face and below the underside, which it opens.
COMPARTMENT_CUTTER_PROFILE = [[0.29, 3.59], [9.95, 3.59], [9.95, 44.95], [0.29, 54.61]];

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
    [[8.45, 27.7, 8.6], [11.55, 27.7, 8.6], 2.9],
    [[8.45, -27.7, 8.6], [11.55, -27.7, 8.6], 2.9],
    [[8.45, 27.7, 41.6], [11.55, 27.7, 41.6], 2.9],
    [[8.45, -27.7, 41.6], [11.55, -27.7, 41.6], 2.9]
];

// Box of the wire window through the compartment wall.
WIRE_WINDOW = [[9.95, 11.55], [-10.5, 10.5], [3.6, 10.0]];

// Z levels of the cut regions that define the printed pieces: below the body, start of the lean, wall top, just above it.
CUT_LEVELS = [-16.4, 7.840335836, 56.0, 56.01];

// Plan outlines (X, Y) of the region behind the cut, one per level of CUT_LEVELS (the back piece's cut, JOINT_GAP behind the front piece's).
BACK_CUT_RINGS = [
    [
        [-19.7, -53.635],
        [165.493167698, -53.635],
        [165.493167698, -33.635],
        [165.493167698, -33.035],
        [166.093167698, -32.435],
        [166.093167698, -31.435],
        [165.493167698, -30.835],
        [165.493167698, -30.235],
        [165.493167698, 30.235],
        [165.493167698, 30.835],
        [166.093167698, 31.435],
        [166.093167698, 32.435],
        [165.493167698, 33.035],
        [165.493167698, 33.635],
        [165.493167698, 53.635],
        [-19.7, 53.635]
    ],
    [
        [-19.7, -53.635],
        [165.493167698, -53.635],
        [165.493167698, -33.635],
        [165.493167698, -33.035],
        [166.093167698, -32.435],
        [166.093167698, -31.435],
        [165.493167698, -30.835],
        [165.493167698, -30.235],
        [165.493167698, 30.235],
        [165.493167698, 30.835],
        [166.093167698, 31.435],
        [166.093167698, 32.435],
        [165.493167698, 33.035],
        [165.493167698, 33.635],
        [165.493167698, 53.635],
        [-19.7, 53.635]
    ],
    [
        [-19.7, -53.635],
        [140.954593167, -53.635],
        [140.954593167, -33.635],
        [140.954593167, -33.035],
        [141.554593167, -32.435],
        [141.554593167, -31.435],
        [140.954593167, -30.835],
        [140.954593167, -30.235],
        [140.954593167, 30.235],
        [140.954593167, 30.835],
        [141.554593167, 31.435],
        [141.554593167, 32.435],
        [140.954593167, 33.035],
        [140.954593167, 33.635],
        [140.954593167, 53.635],
        [-19.7, 53.635]
    ],
    [
        [-19.7, -53.635],
        [140.949497912, -53.635],
        [140.949497912, -33.635],
        [140.949497912, -33.035],
        [141.549497912, -32.435],
        [141.549497912, -31.435],
        [140.949497912, -30.835],
        [140.949497912, -30.235],
        [140.949497912, 30.235],
        [140.949497912, 30.835],
        [141.549497912, 31.435],
        [141.549497912, 32.435],
        [140.949497912, 33.035],
        [140.949497912, 33.635],
        [140.949497912, 53.635],
        [-19.7, 53.635]
    ]
];

// Plan outlines (X, Y) of the region in front of the cut, one per level of CUT_LEVELS.
FRONT_CUT_RINGS = [
    [
        [165.593167698, -53.635],
        [308.7, -53.635],
        [308.7, 53.635],
        [165.593167698, 53.635],
        [165.593167698, 33.635],
        [165.593167698, 33.035],
        [166.193167698, 32.435],
        [166.193167698, 31.435],
        [165.593167698, 30.835],
        [165.593167698, 30.235],
        [165.593167698, -30.235],
        [165.593167698, -30.835],
        [166.193167698, -31.435],
        [166.193167698, -32.435],
        [165.593167698, -33.035],
        [165.593167698, -33.635]
    ],
    [
        [165.593167698, -53.635],
        [308.7, -53.635],
        [308.7, 53.635],
        [165.593167698, 53.635],
        [165.593167698, 33.635],
        [165.593167698, 33.035],
        [166.193167698, 32.435],
        [166.193167698, 31.435],
        [165.593167698, 30.835],
        [165.593167698, 30.235],
        [165.593167698, -30.235],
        [165.593167698, -30.835],
        [166.193167698, -31.435],
        [166.193167698, -32.435],
        [165.593167698, -33.035],
        [165.593167698, -33.635]
    ],
    [
        [141.054593167, -53.635],
        [308.7, -53.635],
        [308.7, 53.635],
        [141.054593167, 53.635],
        [141.054593167, 33.635],
        [141.054593167, 33.035],
        [141.654593167, 32.435],
        [141.654593167, 31.435],
        [141.054593167, 30.835],
        [141.054593167, 30.235],
        [141.054593167, -30.235],
        [141.054593167, -30.835],
        [141.654593167, -31.435],
        [141.654593167, -32.435],
        [141.054593167, -33.035],
        [141.054593167, -33.635]
    ],
    [
        [141.049497912, -53.635],
        [308.7, -53.635],
        [308.7, 53.635],
        [141.049497912, 53.635],
        [141.049497912, 33.635],
        [141.049497912, 33.035],
        [141.649497912, 32.435],
        [141.649497912, 31.435],
        [141.049497912, 30.835],
        [141.049497912, 30.235],
        [141.049497912, -30.235],
        [141.049497912, -30.835],
        [141.649497912, -31.435],
        [141.649497912, -32.435],
        [141.049497912, -33.035],
        [141.049497912, -33.635]
    ]
];

// Boxes of the rails and the foot blocks of the tray (nine boxes) before the wire gaps are cut: two side rails, two rails beside the driver compartment, front rail, board rail, wall rail, two foot blocks.
RAIL_SOLIDS = [
    [[9.95, 288.7], [30.235, 33.635], [0.0, 3.6]],
    [[9.95, 288.7], [-33.635, -30.235], [0.0, 3.6]],
    [[0.3, 9.95], [31.7, 33.635], [0.0, 3.6]],
    [[0.3, 9.95], [-33.635, -31.7], [0.0, 3.6]],
    [[286.9, 288.7], [-30.235, 30.235], [0.0, 3.6]],
    [[0.3, 43.5], [10.5, 33.635], [0.0, 4.6]],
    [[0.3, 43.5], [-33.635, -10.5], [0.0, 4.6]],
    [[43.5, 45.1], [-30.235, 30.235], [0.0, 3.6]],
    [[9.95, 11.55], [-30.235, 30.235], [0.0, 3.6]]
];

// Boxes of the two wire gaps (the board rail and the wall rail), over the full height of the rails and past it in every direction, so that they cut the rails alone.
RAIL_GAP_CUTTERS = [[[43.49, 45.11], [-10.5, 10.5], [-0.01, 3.61]], [[9.94, 11.56], [-10.5, 10.5], [-0.01, 3.61]]];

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
    [[164.5, 167.5], [8.49, 9.29], [1.05, 1.95]],
    [[164.5, 167.5], [3.41, 4.21], [1.05, 1.95]],
    [[164.5, 167.5], [-1.67, -0.87], [1.05, 1.95]],
    [[164.5, 167.5], [-6.75, -5.95], [1.05, 1.95]]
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
    ["L0", 8.89, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 1.55], [48.4, 1.55]]],
    ["P0", 6.35, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 1.55], [48.4, 1.55]]],
    ["L1", 3.81, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 1.55], [48.4, 1.55]]],
    ["P1", 1.27, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 1.55], [48.4, 1.55]]],
    ["L2", -1.27, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 1.55], [48.4, 1.55]]],
    ["P2", -3.81, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 1.55], [48.4, 1.55]]],
    ["L3", -6.35, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 1.55], [48.4, 1.55]]],
    ["P3", -8.89, 0.8, [[8.5, 6.65], [13.05, 6.65], [17.05, 1.55], [48.4, 1.55]]]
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
        [[56.0, -20.0, 3.6], [56.0, -20.0, 6.6], 2.8],
        [[56.0, -20.0, 2.0], [56.0, -20.0, 6.0], 2.0],
        [[56.0, -20.0, 0.8], [56.0, -20.0, 2.0], 4.0]
    ],
    [
        [[56.0, 20.0, 3.6], [56.0, 20.0, 6.6], 2.8],
        [[56.0, 20.0, 2.0], [56.0, 20.0, 6.0], 2.0],
        [[56.0, 20.0, 0.8], [56.0, 20.0, 2.0], 4.0]
    ],
    [
        [[106.0, -20.0, 3.6], [106.0, -20.0, 6.6], 2.8],
        [[106.0, -20.0, 2.0], [106.0, -20.0, 6.0], 2.0],
        [[106.0, -20.0, 0.8], [106.0, -20.0, 2.0], 4.0]
    ],
    [
        [[106.0, 20.0, 3.6], [106.0, 20.0, 6.6], 2.8],
        [[106.0, 20.0, 2.0], [106.0, 20.0, 6.0], 2.0],
        [[106.0, 20.0, 0.8], [106.0, 20.0, 2.0], 4.0]
    ],
    [
        [[156.0, -20.0, 3.6], [156.0, -20.0, 6.6], 2.8],
        [[156.0, -20.0, 2.0], [156.0, -20.0, 6.0], 2.0],
        [[156.0, -20.0, 0.8], [156.0, -20.0, 2.0], 4.0]
    ],
    [
        [[156.0, 20.0, 3.6], [156.0, 20.0, 6.6], 2.8],
        [[156.0, 20.0, 2.0], [156.0, 20.0, 6.0], 2.0],
        [[156.0, 20.0, 0.8], [156.0, 20.0, 2.0], 4.0]
    ]
];

// The 6 fasteners of LED board B, each [insert rod, screw shaft rod, screw head rod].
FASTENERS_BOARD_B = [
    [
        [[176.0, -20.0, 3.6], [176.0, -20.0, 6.6], 2.8],
        [[176.0, -20.0, 2.0], [176.0, -20.0, 6.0], 2.0],
        [[176.0, -20.0, 0.8], [176.0, -20.0, 2.0], 4.0]
    ],
    [
        [[176.0, 20.0, 3.6], [176.0, 20.0, 6.6], 2.8],
        [[176.0, 20.0, 2.0], [176.0, 20.0, 6.0], 2.0],
        [[176.0, 20.0, 0.8], [176.0, 20.0, 2.0], 4.0]
    ],
    [
        [[226.0, -20.0, 3.6], [226.0, -20.0, 6.6], 2.8],
        [[226.0, -20.0, 2.0], [226.0, -20.0, 6.0], 2.0],
        [[226.0, -20.0, 0.8], [226.0, -20.0, 2.0], 4.0]
    ],
    [
        [[226.0, 20.0, 3.6], [226.0, 20.0, 6.6], 2.8],
        [[226.0, 20.0, 2.0], [226.0, 20.0, 6.0], 2.0],
        [[226.0, 20.0, 0.8], [226.0, 20.0, 2.0], 4.0]
    ],
    [
        [[276.0, -20.0, 3.6], [276.0, -20.0, 6.6], 2.8],
        [[276.0, -20.0, 2.0], [276.0, -20.0, 6.0], 2.0],
        [[276.0, -20.0, 0.8], [276.0, -20.0, 2.0], 4.0]
    ],
    [
        [[276.0, 20.0, 3.6], [276.0, 20.0, 6.6], 2.8],
        [[276.0, 20.0, 2.0], [276.0, 20.0, 6.0], 2.0],
        [[276.0, 20.0, 0.8], [276.0, 20.0, 2.0], 4.0]
    ]
];

// The 4 fasteners of the driver board, each [insert rod, screw shaft rod, screw head rod].
FASTENERS_DRIVER = [
    [
        [[8.45, 27.7, 8.6], [11.45, 27.7, 8.6], 2.9],
        [[6.85, 27.7, 8.6], [10.85, 27.7, 8.6], 2.0],
        [[5.25, 27.7, 8.6], [6.85, 27.7, 8.6], 4.0]
    ],
    [
        [[8.45, -27.7, 8.6], [11.45, -27.7, 8.6], 2.9],
        [[6.85, -27.7, 8.6], [10.85, -27.7, 8.6], 2.0],
        [[5.25, -27.7, 8.6], [6.85, -27.7, 8.6], 4.0]
    ],
    [
        [[8.45, 27.7, 41.6], [11.45, 27.7, 41.6], 2.9],
        [[6.85, 27.7, 41.6], [10.85, 27.7, 41.6], 2.0],
        [[5.25, 27.7, 41.6], [6.85, 27.7, 41.6], 4.0]
    ],
    [
        [[8.45, -27.7, 41.6], [11.45, -27.7, 41.6], 2.9],
        [[6.85, -27.7, 41.6], [10.85, -27.7, 41.6], 2.0],
        [[5.25, -27.7, 41.6], [6.85, -27.7, 41.6], 4.0]
    ]
];

// Controller tray: the block at the back end, before the compartment is cut.
CONTROLLER_BACK_BLOCK_BOX = [[0.3, 11.55], [-30.235, 30.235], [5.6, 56.0]];

// Controller tray: what the back end is clipped to for the back piece.
CONTROLLER_BACK_CLIP_BOX = [[-4.7, 11.55], [-38.635, 38.635], [-5.0, 61.0]];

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

// Controller tray: outline (X, Z) of the cutter of the compartment, under its flat ceiling.
CONTROLLER_COMPARTMENT_CUTTER_PROFILE = [[0.29, 5.59], [9.95, 5.59], [9.95, 53.0], [0.29, 53.0]];

// Controller tray: the lugs of the controller board, each [box, outline (X, Z) of the 45 degree face on top, Y span].
CONTROLLER_LUGS = [
    [
        [[8.45, 9.95], [24.5, 31.7], [0.0, 11.8]],
        [[8.45, 11.8], [9.95, 11.8], [9.95, 13.3]],
        [24.5, 31.7]
    ],
    [
        [[8.45, 9.95], [-31.7, -24.5], [0.0, 11.8]],
        [[8.45, 11.8], [9.95, 11.8], [9.95, 13.3]],
        [-31.7, -24.5]
    ],
    [
        [[8.45, 9.95], [24.5, 31.7], [38.4, 44.8]],
        [[8.45, 44.8], [9.95, 44.8], [9.95, 46.3]],
        [24.5, 31.7]
    ],
    [
        [[8.45, 9.95], [-31.7, -24.5], [38.4, 44.8]],
        [[8.45, 44.8], [9.95, 44.8], [9.95, 46.3]],
        [-31.7, -24.5]
    ]
];

// Controller tray: Y span of its one connector notch (-Y side).
CONTROLLER_NOTCH_Y_SPAN = [-33.645, -31.69];

// Controller tray: outline (X, Z) of the cutter of that notch, its sloped bottom continued past the back end.
CONTROLLER_NOTCH_CUTTER_PROFILE = [[0.29, 12.94], [7.15, 19.8], [7.15, 36.4], [0.29, 36.4]];

// Controller tray: outline (X, Z) of the deck of the back piece, before its holes.
CONTROLLER_DECK_PROFILE = [[11.55, 53.0], [36.917962326, 53.0], [36.917962326, 53.8], [34.717962326, 56.0], [11.55, 56.0]];

// Controller tray: Y span of the deck.
CONTROLLER_DECK_Y_SPAN = [-33.635, 33.635];

// Controller tray: the button hole through the deck, as vertical rods.
CONTROLLER_DECK_HOLES = [[[17.35, -19.0, 53.0], [17.35, -19.0, 56.0], 7.2]];

// Controller tray: the seat and lead hole of the light sensor with the 45 degree cone between them, as [rings, levels] of a loft.
CONTROLLER_SENSOR_HOLE = [
    [
        [
            [19.35, -8.0],
            [19.332889723, -7.738947616],
            [19.281851653, -7.48236191],
            [19.197759065, -7.234633135],
            [19.082050808, -7.0],
            [18.936706681, -6.782477142],
            [18.764213562, -6.585786438],
            [18.567522858, -6.413293319],
            [18.35, -6.267949192],
            [18.115366865, -6.152240935],
            [17.86763809, -6.068148347],
            [17.611052384, -6.017110277],
            [17.35, -6.0],
            [17.088947616, -6.017110277],
            [16.83236191, -6.068148347],
            [16.584633135, -6.152240935],
            [16.35, -6.267949192],
            [16.132477142, -6.413293319],
            [15.935786438, -6.585786438],
            [15.763293319, -6.782477142],
            [15.617949192, -7.0],
            [15.502240935, -7.234633135],
            [15.418148347, -7.48236191],
            [15.367110277, -7.738947616],
            [15.35, -8.0],
            [15.367110277, -8.261052384],
            [15.418148347, -8.51763809],
            [15.502240935, -8.765366865],
            [15.617949192, -9.0],
            [15.763293319, -9.217522858],
            [15.935786438, -9.414213562],
            [16.132477142, -9.586706681],
            [16.35, -9.732050808],
            [16.584633135, -9.847759065],
            [16.83236191, -9.931851653],
            [17.088947616, -9.982889723],
            [17.35, -10.0],
            [17.611052384, -9.982889723],
            [17.86763809, -9.931851653],
            [18.115366865, -9.847759065],
            [18.35, -9.732050808],
            [18.567522858, -9.586706681],
            [18.764213562, -9.414213562],
            [18.936706681, -9.217522858],
            [19.082050808, -9.0],
            [19.197759065, -8.765366865],
            [19.281851653, -8.51763809],
            [19.332889723, -8.261052384]
        ],
        [
            [19.35, -8.0],
            [19.332889723, -7.738947616],
            [19.281851653, -7.48236191],
            [19.197759065, -7.234633135],
            [19.082050808, -7.0],
            [18.936706681, -6.782477142],
            [18.764213562, -6.585786438],
            [18.567522858, -6.413293319],
            [18.35, -6.267949192],
            [18.115366865, -6.152240935],
            [17.86763809, -6.068148347],
            [17.611052384, -6.017110277],
            [17.35, -6.0],
            [17.088947616, -6.017110277],
            [16.83236191, -6.068148347],
            [16.584633135, -6.152240935],
            [16.35, -6.267949192],
            [16.132477142, -6.413293319],
            [15.935786438, -6.585786438],
            [15.763293319, -6.782477142],
            [15.617949192, -7.0],
            [15.502240935, -7.234633135],
            [15.418148347, -7.48236191],
            [15.367110277, -7.738947616],
            [15.35, -8.0],
            [15.367110277, -8.261052384],
            [15.418148347, -8.51763809],
            [15.502240935, -8.765366865],
            [15.617949192, -9.0],
            [15.763293319, -9.217522858],
            [15.935786438, -9.414213562],
            [16.132477142, -9.586706681],
            [16.35, -9.732050808],
            [16.584633135, -9.847759065],
            [16.83236191, -9.931851653],
            [17.088947616, -9.982889723],
            [17.35, -10.0],
            [17.611052384, -9.982889723],
            [17.86763809, -9.931851653],
            [18.115366865, -9.847759065],
            [18.35, -9.732050808],
            [18.567522858, -9.586706681],
            [18.764213562, -9.414213562],
            [18.936706681, -9.217522858],
            [19.082050808, -9.0],
            [19.197759065, -8.765366865],
            [19.281851653, -8.51763809],
            [19.332889723, -8.261052384]
        ],
        [
            [20.05, -8.0],
            [20.026901126, -7.647579281],
            [19.957999731, -7.301188578],
            [19.844474738, -6.966754733],
            [19.68826859, -6.65],
            [19.492054019, -6.356344142],
            [19.259188309, -6.090811691],
            [18.993655858, -5.857945981],
            [18.7, -5.66173141],
            [18.383245267, -5.505525262],
            [18.048811422, -5.392000269],
            [17.702420719, -5.323098874],
            [17.35, -5.3],
            [16.997579281, -5.323098874],
            [16.651188578, -5.392000269],
            [16.316754733, -5.505525262],
            [16.0, -5.66173141],
            [15.706344142, -5.857945981],
            [15.440811691, -6.090811691],
            [15.207945981, -6.356344142],
            [15.01173141, -6.65],
            [14.855525262, -6.966754733],
            [14.742000269, -7.301188578],
            [14.673098874, -7.647579281],
            [14.65, -8.0],
            [14.673098874, -8.352420719],
            [14.742000269, -8.698811422],
            [14.855525262, -9.033245267],
            [15.01173141, -9.35],
            [15.207945981, -9.643655858],
            [15.440811691, -9.909188309],
            [15.706344142, -10.142054019],
            [16.0, -10.33826859],
            [16.316754733, -10.494474738],
            [16.651188578, -10.607999731],
            [16.997579281, -10.676901126],
            [17.35, -10.7],
            [17.702420719, -10.676901126],
            [18.048811422, -10.607999731],
            [18.383245267, -10.494474738],
            [18.7, -10.33826859],
            [18.993655858, -10.142054019],
            [19.259188309, -9.909188309],
            [19.492054019, -9.643655858],
            [19.68826859, -9.35],
            [19.844474738, -9.033245267],
            [19.957999731, -8.698811422],
            [20.026901126, -8.352420719]
        ],
        [
            [20.05, -8.0],
            [20.026901126, -7.647579281],
            [19.957999731, -7.301188578],
            [19.844474738, -6.966754733],
            [19.68826859, -6.65],
            [19.492054019, -6.356344142],
            [19.259188309, -6.090811691],
            [18.993655858, -5.857945981],
            [18.7, -5.66173141],
            [18.383245267, -5.505525262],
            [18.048811422, -5.392000269],
            [17.702420719, -5.323098874],
            [17.35, -5.3],
            [16.997579281, -5.323098874],
            [16.651188578, -5.392000269],
            [16.316754733, -5.505525262],
            [16.0, -5.66173141],
            [15.706344142, -5.857945981],
            [15.440811691, -6.090811691],
            [15.207945981, -6.356344142],
            [15.01173141, -6.65],
            [14.855525262, -6.966754733],
            [14.742000269, -7.301188578],
            [14.673098874, -7.647579281],
            [14.65, -8.0],
            [14.673098874, -8.352420719],
            [14.742000269, -8.698811422],
            [14.855525262, -9.033245267],
            [15.01173141, -9.35],
            [15.207945981, -9.643655858],
            [15.440811691, -9.909188309],
            [15.706344142, -10.142054019],
            [16.0, -10.33826859],
            [16.316754733, -10.494474738],
            [16.651188578, -10.607999731],
            [16.997579281, -10.676901126],
            [17.35, -10.7],
            [17.702420719, -10.676901126],
            [18.048811422, -10.607999731],
            [18.383245267, -10.494474738],
            [18.7, -10.33826859],
            [18.993655858, -10.142054019],
            [19.259188309, -9.909188309],
            [19.492054019, -9.643655858],
            [19.68826859, -9.35],
            [19.844474738, -9.033245267],
            [19.957999731, -8.698811422],
            [20.026901126, -8.352420719]
        ]
    ],
    [52.99, 53.3, 54.0, 56.01]
];

// Controller tray: the two round ends of the USB opening, as vertical rods; the opening is their hull.
CONTROLLER_USB_OPENING = [[[17.85, 4.35, 53.0], [17.85, 4.35, 56.0], 6.8], [[17.85, 8.65, 53.0], [17.85, 8.65, 56.0], 6.8]];

// Controller tray: the slits of the grille, each [outline (X, Z), Y span], past both faces of the deck.
CONTROLLER_GRILLE_SLITS = [
    [[[13.545, 56.01], [14.745, 56.01], [16.255, 52.99], [15.055, 52.99]], [19.59, 24.55]],
    [[[15.945, 56.01], [17.145, 56.01], [18.655, 52.99], [17.455, 52.99]], [18.93, 24.55]],
    [[[18.345, 56.01], [19.545, 56.01], [21.055, 52.99], [19.855, 52.99]], [18.93, 26.4]],
    [[[20.745, 56.01], [21.945, 56.01], [23.455, 52.99], [22.255, 52.99]], [14.4, 26.4]],
    [[[23.145, 56.01], [24.345, 56.01], [25.855, 52.99], [24.655, 52.99]], [-12.119021678, -1.05]],
    [[[23.145, 56.01], [24.345, 56.01], [25.855, 52.99], [24.655, 52.99]], [14.4, 26.4]],
    [[[25.545, 56.01], [26.745, 56.01], [28.255, 52.99], [27.055, 52.99]], [-26.4, -22.708057744]],
    [[[25.545, 56.01], [26.745, 56.01], [28.255, 52.99], [27.055, 52.99]], [-12.8, -0.8]],
    [[[25.545, 56.01], [26.745, 56.01], [28.255, 52.99], [27.055, 52.99]], [0.8, 12.8]],
    [[[25.545, 56.01], [26.745, 56.01], [28.255, 52.99], [27.055, 52.99]], [14.4, 26.4]],
    [[[27.945, 56.01], [29.145, 56.01], [30.655, 52.99], [29.455, 52.99]], [-26.4, -14.4]],
    [[[27.945, 56.01], [29.145, 56.01], [30.655, 52.99], [29.455, 52.99]], [-12.8, -0.8]],
    [[[27.945, 56.01], [29.145, 56.01], [30.655, 52.99], [29.455, 52.99]], [0.8, 12.8]],
    [[[27.945, 56.01], [29.145, 56.01], [30.655, 52.99], [29.455, 52.99]], [14.4, 26.4]],
    [[[30.345, 56.01], [31.545, 56.01], [33.055, 52.99], [31.855, 52.99]], [-26.4, -14.4]],
    [[[30.345, 56.01], [31.545, 56.01], [33.055, 52.99], [31.855, 52.99]], [-12.8, -0.8]],
    [[[30.345, 56.01], [31.545, 56.01], [33.055, 52.99], [31.855, 52.99]], [0.8, 12.8]],
    [[[30.345, 56.01], [31.545, 56.01], [33.055, 52.99], [31.855, 52.99]], [14.4, 26.4]]
];

// Controller tray: the two locating tenons, each [outline (X, Z), Y span].
CONTROLLER_TENONS = [
    [[[11.55, 30.0], [14.55, 30.0], [14.55, 37.0], [11.55, 40.0]], [28.585, 30.085]],
    [[[11.55, 30.0], [14.55, 30.0], [14.55, 37.0], [11.55, 40.0]], [-30.085, -28.585]]
];

// Controller tray: the lugs of the lower joint screws, each [outline (X, Z), Y span].
CONTROLLER_LOWER_JOINT_LUGS = [
    [[[11.55, 3.3], [18.2, 3.3], [18.2, 8.0], [11.55, 14.65]], [18.8, 25.2]],
    [[[11.55, 3.3], [18.2, 3.3], [18.2, 8.0], [11.55, 14.65]], [-25.2, -18.8]]
];

// Controller tray: the insert holes of the lower joint, as vertical rods.
CONTROLLER_LOWER_JOINT_INSERT_HOLES = [[[15.2, 22.0, 3.3], [15.2, 22.0, 6.5], 2.8], [[15.2, -22.0, 3.3], [15.2, -22.0, 6.5], 2.8]];

// Controller tray: the holes through the panel for the joint screws.
CONTROLLER_JOINT_HOLES = [[[9.95, 28.4, 50.0], [11.55, 28.4, 50.0], 2.6], [[9.95, -28.4, 50.0], [11.55, -28.4, 50.0], 2.6]];

// Controller tray: the opening above the programming header, through the slab over the compartment.
CONTROLLER_PROGRAM_OPENING_CUTTER = [[3.81, 7.35], [-10.65, -2.03], [52.99, 56.01]];

// Controller tray: the blind pocket in the panel behind the solder joints of the programming header.
CONTROLLER_PROGRAM_RELIEF_CUTTER = [[9.94, 10.95], [-10.38, -2.3], [38.6, 41.6]];

// Controller board: the body and the pins of the programming header J3.
CONTROLLER_PROGRAM_HEADER_BOXES = [
    [[4.31, 6.85], [-10.15, -2.53], [41.6, 44.14]],
    [[5.26, 5.9], [-4.12, -3.48], [44.14, 50.14]],
    [[5.26, 5.9], [-6.66, -6.02], [44.14, 50.14]],
    [[5.26, 5.9], [-9.2, -8.56], [44.14, 50.14]]
];

// The programming connector plugged onto J3, as [housing, bores for the pins] (display model).
CONTROLLER_PROGRAM_SOCKET = [
    [[4.31, 6.85], [-10.15, -2.53], [44.14, 58.14]],
    [
        [[5.26, 5.9], [-4.12, -3.48], [44.13, 50.14]],
        [[5.26, 5.9], [-6.66, -6.02], [44.13, 50.14]],
        [[5.26, 5.9], [-9.2, -8.56], [44.13, 50.14]]
    ]
];

// Controller tray: Z levels of the cut regions of its middle and front piece.
CONTROLLER_CUT_LEVELS = [-14.4, 10.0, 56.0, 56.01];

// Controller tray: plan outlines (X, Y) of the region behind that cut, one per level.
CONTROLLER_BACK_CUT_RINGS = [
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

// Controller tray: plan outlines (X, Y) of the region in front of that cut, one per level.
CONTROLLER_FRONT_CUT_RINGS = [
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

// Controller tray: box of the wire window through the compartment wall.
CONTROLLER_WIRE_WINDOW = [[9.95, 11.55], [-10.5, 10.5], [5.6, 10.0]];

// Controller tray: what the side walls and rails are clipped to for the middle and front piece.
CONTROLLER_CARD_PART_CLIP_BOX = [[11.65, 293.7], [-38.635, 38.635], [-5.0, 61.0]];

// Controller tray: outline (X, Z) of the slanted wall with its head, over the full width.
CONTROLLER_WALL_PROFILE = [
    [52.2, 2.0],
    [38.57556829, 56.0],
    [34.867962326, 56.0],
    [37.067962326, 53.8],
    [37.067962326, 52.9],
    [35.417962326, 52.9],
    [38.152870777, 49.5],
    [50.137324596, 2.0]
];

// Controller tray: Y span of the slanted wall.
CONTROLLER_WALL_Y_SPAN = [-33.635, 33.635];

// Controller tray: outline (X, Z) of the seat of the deck, cut over the whole width.
CONTROLLER_DECK_SEAT_PROFILE = [[11.55, 52.9], [37.067962326, 52.9], [37.067962326, 53.8], [34.857962326, 56.01], [11.55, 56.01]];

// Controller tray: Y span of the cutter of the deck seat.
CONTROLLER_DECK_SEAT_Y_SPAN = [-33.645, 33.645];

// Controller tray: the floor of the middle piece and the card bin.
CONTROLLER_BIN_FLOOR_BOX = [[11.65, 285.3], [-30.235, 30.235], [0.0, 2.0]];

// Controller tray: the front wall of the card bin.
CONTROLLER_FRONT_WALL_BOX = [[285.3, 288.7], [-30.235, 30.235], [0.0, 56.0]];

// Controller tray: outline (X, Z) of the battery bay.
CONTROLLER_BAY_PROFILE = [
    [27.888890041, 10.062548567],
    [28.02738542, 9.568526306],
    [28.191546123, 9.082429373],
    [28.380922197, 8.605590127],
    [28.594994575, 8.13931555],
    [28.833176501, 7.684883669],
    [29.094815134, 7.24354005],
    [29.379193341, 6.816494385],
    [29.68553166, 6.404917176],
    [30.01299044, 6.009936529],
    [30.360672139, 5.632635058],
    [30.727623786, 5.274046919],
    [31.112839591, 4.935154978],
    [31.515263705, 4.616888114],
    [31.933793112, 4.320118675],
    [32.367280651, 4.045660084],
    [32.814538163, 3.794264615],
    [33.274339747, 3.566621324],
    [33.745425118, 3.363354165],
    [34.226503064, 3.185020281],
    [34.716254983, 3.032108471],
    [35.213338501, 2.905037857],
    [35.716391145, 2.804156729],
    [36.224034083, 2.729741597],
    [36.734875901, 2.681996427],
    [37.247516417, 2.661052085],
    [37.760550519, 2.666965978],
    [38.272572017, 2.699721897],
    [38.782177495, 2.759230059],
    [39.287970159, 2.845327358],
    [39.788563668, 2.957777806],
    [40.282585929, 3.096273184],
    [40.768682862, 3.260433887],
    [41.245522108, 3.449809962],
    [41.711796685, 3.66388234],
    [42.166228566, 3.902064266],
    [42.607572185, 4.163702899],
    [43.03461785, 4.448081106],
    [43.446195059, 4.754419425],
    [43.841175706, 5.081878205],
    [44.218477178, 5.429559904],
    [44.577065316, 5.796511551],
    [44.915957257, 6.181727356],
    [45.234224121, 6.58415147],
    [45.53099356, 7.002680877],
    [45.805452151, 7.436168416],
    [46.05684762, 7.883425928],
    [46.284490912, 8.343227512],
    [46.48775807, 8.814312883],
    [46.666091954, 9.295390829],
    [46.819003764, 9.785142748],
    [46.946074379, 10.282226266],
    [47.046955506, 10.78527891],
    [47.121370638, 11.292921847],
    [47.169115808, 11.803763666],
    [47.19006015, 12.316404182],
    [47.184146257, 12.829438284],
    [47.151390338, 13.341459782],
    [47.091882176, 13.85106526],
    [47.005784877, 14.356857924],
    [46.893334429, 14.857451433],
    [42.416460835, 32.601396959],
    [42.287822058, 33.06330453],
    [42.136744214, 33.518367189],
    [41.96358896, 33.965495579],
    [41.768770807, 34.403619337],
    [41.552756123, 34.831689653],
    [41.316062018, 35.248681787],
    [41.059255104, 35.653597516],
    [40.782950142, 36.045467529],
    [40.487808567, 36.423353743],
    [40.174536909, 36.786351549],
    [39.843885097, 37.133591981],
    [36.914238641, 40.063238437],
    [28.914238641, 40.063238437],
    [25.984592185, 37.133591981],
    [25.636225695, 36.766759523],
    [25.307253493, 36.382438623],
    [24.998552216, 35.981653412],
    [24.710944485, 35.565471893],
    [24.44519671, 35.135003097],
    [24.202017051, 34.691394128],
    [23.982053526, 34.235827106],
    [23.785892291, 33.769516015],
    [23.614056071, 33.293703471],
    [23.467002771, 32.809657408],
    [23.345124256, 32.318667702],
    [23.248745305, 31.822042731],
    [23.178122746, 31.321105891],
    [23.133444773, 30.817192066],
    [23.114830443, 30.311644076],
    [23.122329359, 29.805809092],
    [23.155921538, 29.301035054],
    [23.215517464, 28.798667072],
    [23.300958327, 28.300043845],
    [23.412016447, 27.806494093]
];

// Controller tray: Y span of the cutter of the battery bay, from the skin past the +Y face.
CONTROLLER_BAY_Y_SPAN = [-33.035, 33.645];

// Controller tray: outline (X, Z) of the cradle of the pack.
CONTROLLER_CRADLE_PROFILE = [[29.391112235, 2.0], [50.137324596, 2.0], [48.926362065, 6.799611321], [29.391112235, 6.799611321]];

// Controller tray: Y span of the cradle, into both side walls.
CONTROLLER_CRADLE_Y_SPAN = [-30.245, 30.245];

// Controller tray: the channel of the retaining tongue.
CONTROLLER_TONGUE_CHANNEL = [[32.791112235, 41.991112235], [-11.0, 33.645], [-0.01, 12.46]];

// Controller tray: the room for a finger nail beside the tip of the tongue.
CONTROLLER_SCOOP_CUTTER = [[31.891112235, 42.891112235], [30.635, 33.645], [-0.01, 6.799611321]];

// Controller tray: the retaining tongue, its root reaching into the floor.
CONTROLLER_TONGUE_BOXES = [[[33.391112235, 41.391112235], [-11.01, 34.565], [0.0, 2.2]]];

// Controller tray: the lip of the tongue, [outline (Y, Z), X span].
CONTROLLER_TONGUE_LIP = [[[33.565, 2.2], [34.565, 2.2], [34.565, 6.01], [33.565, 6.01]], [33.391112235, 41.391112235]];

// Controller tray: the lead notch through the +Y side wall, [outline (X, Z), Y span].
CONTROLLER_LEAD_NOTCH = [
    [
        [26.357367408, 16.173566357],
        [24.214519342, 15.632916595],
        [23.141420828, 19.886108285],
        [24.96293137, 21.700369061]
    ],
    [30.225, 33.645]
];

// Controller tray: the air inlet slots through the +Y side wall, each [outline (X, Z), Y span].
CONTROLLER_INLET_SLOTS = [
    [[[13.6, 8.0], [15.2, 8.0], [15.2, 26.0], [14.4, 26.8], [13.6, 26.0]], [30.225, 33.645]],
    [[[16.6, 8.0], [18.2, 8.0], [18.2, 26.0], [17.4, 26.8], [16.6, 26.0]], [30.225, 33.645]],
    [[[19.6, 8.0], [21.2, 8.0], [21.2, 26.0], [20.4, 26.8], [19.6, 26.0]], [30.225, 33.645]]
];

// Controller tray: the insert bosses of the joint, each [outline (Y, Z), X span].
CONTROLLER_JOINT_BOSSES = [
    [[[30.245, 42.265], [30.245, 52.9], [25.55, 52.9], [25.55, 46.95]], [11.65, 15.65]],
    [[[-30.245, 42.265], [-30.245, 52.9], [-25.55, 52.9], [-25.55, 46.95]], [11.65, 15.65]]
];

// Controller tray: the insert holes of the joint, as rods along X from the back faces of the bosses.
CONTROLLER_JOINT_INSERT_HOLES = [[[11.65, 28.4, 50.0], [14.85, 28.4, 50.0], 2.9], [[11.65, -28.4, 50.0], [14.85, -28.4, 50.0], 2.9]];

// Controller tray: the pads under the lugs of the lower joint screws.
CONTROLLER_LOWER_JOINT_PADS = [[[11.65, 18.2], [18.8, 25.2], [0.0, 3.2]], [[11.65, 18.2], [-25.2, -18.8], [0.0, 3.2]]];

// Controller tray: the recesses for the heads of the lower joint screws, as vertical rods.
CONTROLLER_LOWER_JOINT_RECESSES = [[[15.2, 22.0, 0.0], [15.2, 22.0, 1.8], 4.4], [[15.2, -22.0, 0.0], [15.2, -22.0, 1.8], 4.4]];

// Controller tray: the holes through the pads for the lower joint screws, as vertical rods.
CONTROLLER_LOWER_JOINT_HOLES = [[[15.2, 22.0, 0.0], [15.2, 22.0, 3.2], 2.6], [[15.2, -22.0, 0.0], [15.2, -22.0, 3.2], 2.6]];

// Controller tray: the push button as [body rod, bush rod] (display model).
CONTROLLER_BUTTON = [
    [[17.35, -19.0, 33.0], [17.35, -19.0, 53.0], 10.0],
    [[17.35, -19.0, 53.0], [17.35, -19.0, 56.0], 7.2]
];

// Controller tray: the light sensor in its counterbore (display model).
CONTROLLER_SENSOR = [[17.35, -8.0, 53.8], [17.35, -8.0, 56.0], 5.0];

// Controller tray: outline (X, Z) of the battery pack (display model).
CONTROLLER_BATTERY_SECTION = [
    [28.228255119, 10.148171832],
    [28.361804234, 9.671793224],
    [28.520102055, 9.203056896],
    [28.702714698, 8.743247622],
    [28.909141635, 8.293625709],
    [29.138817063, 7.855423538],
    [29.391111459, 7.429842191],
    [29.665333301, 7.018048157],
    [29.960730966, 6.621170134],
    [30.27649479, 6.240295939],
    [30.611759285, 5.87646952],
    [30.965605516, 5.5306881],
    [31.337063614, 5.203899443],
    [31.725115439, 4.896999253],
    [32.128697367, 4.610828722],
    [32.546703208, 4.346172224],
    [32.977987237, 4.103755164],
    [33.421367336, 3.884241991],
    [33.875628229, 3.688234374],
    [34.33952482, 3.516269556],
    [34.8117856, 3.368818883],
    [35.291116134, 3.246286505],
    [35.776202612, 3.149008275],
    [36.265715445, 3.077250826],
    [36.758312913, 3.03121084],
    [37.252644839, 3.011014511],
    [37.747356295, 3.016717193],
    [38.241091311, 3.048303258],
    [38.732496593, 3.105686129],
    [39.220225233, 3.188708524],
    [39.702940403, 3.297142884],
    [40.179319012, 3.430691999],
    [40.64805534, 3.58898982],
    [41.107864613, 3.771602463],
    [41.557486526, 3.9780294],
    [41.995688697, 4.207704828],
    [42.421270044, 4.459999224],
    [42.833064078, 4.734221066],
    [43.229942101, 5.029618731],
    [43.610816296, 5.345382555],
    [43.974642715, 5.68064705],
    [44.320424135, 6.034493281],
    [44.647212792, 6.405951379],
    [44.954112982, 6.794003204],
    [45.240283513, 7.197585131],
    [45.504940011, 7.615590973],
    [45.747357071, 8.046875002],
    [45.966870245, 8.490255101],
    [46.162877862, 8.944515994],
    [46.334842679, 9.408412585],
    [46.482293352, 9.880673364],
    [46.604825731, 10.360003899],
    [46.702103961, 10.845090377],
    [46.773861409, 11.33460321],
    [46.819901395, 11.827200677],
    [46.840097725, 12.321532604],
    [46.834395042, 12.81624406],
    [46.802808978, 13.309979075],
    [46.745426107, 13.801384357],
    [46.662403712, 14.289112998],
    [46.553969351, 14.771828168],
    [42.077095757, 32.515773693],
    [41.943546642, 32.992152302],
    [41.785248821, 33.46088863],
    [41.602636178, 33.920697903],
    [41.396209241, 34.370319817],
    [41.166533813, 34.808521988],
    [40.914239417, 35.234103335],
    [40.640017575, 35.645897369],
    [40.34461991, 36.042775391],
    [40.028856086, 36.423649587],
    [39.693591591, 36.787476006],
    [39.33974536, 37.133257426],
    [38.968287262, 37.460046083],
    [38.580235437, 37.766946273],
    [38.17665351, 38.053116804],
    [37.758647668, 38.317773302],
    [37.327363639, 38.560190361],
    [36.88398354, 38.779703535],
    [36.429722647, 38.975711152],
    [35.965826056, 39.147675969],
    [35.493565277, 39.295126643],
    [35.014234742, 39.417659021],
    [34.529148264, 39.514937251],
    [34.039635431, 39.5866947],
    [33.547037963, 39.632734685],
    [33.052706037, 39.652931015],
    [32.557994581, 39.647228333],
    [32.064259566, 39.615642268],
    [31.572854283, 39.558259397],
    [31.085125643, 39.475237002],
    [30.602410473, 39.366802642],
    [30.126031864, 39.233253526],
    [29.657295537, 39.074955706],
    [29.197486263, 38.892343063],
    [28.74786435, 38.685916126],
    [28.309662179, 38.456240698],
    [27.884080832, 38.203946302],
    [27.472286798, 37.92972446],
    [27.075408775, 37.634326795],
    [26.69453458, 37.318562971],
    [26.330708161, 36.983298475],
    [25.984926741, 36.629452245],
    [25.658138084, 36.257994147],
    [25.351237894, 35.869942322],
    [25.065067363, 35.466360394],
    [24.800410865, 35.048354553],
    [24.557993805, 34.617070524],
    [24.338480632, 34.173690425],
    [24.142473015, 33.719429532],
    [23.970508197, 33.255532941],
    [23.823057524, 32.783272161],
    [23.700525145, 32.303941627],
    [23.603246916, 31.818855149],
    [23.531489467, 31.329342316],
    [23.485449481, 30.836744848],
    [23.465253151, 30.342412922],
    [23.470955834, 29.847701466],
    [23.502541899, 29.35396645],
    [23.559924769, 28.862561168],
    [23.642947165, 28.374832527],
    [23.751381525, 27.892117358]
];

// Controller tray: Y span of the battery pack (display model).
CONTROLLER_BATTERY_Y_SPAN = [-32.935, 33.065];

// Controller tray: outline (X, Z) of an insulating insert in an end of the pack (display model).
CONTROLLER_BATTERY_INSERT_SECTION = [
    [28.616100923, 10.246026993],
    [28.743997166, 9.789812558],
    [28.89559455, 9.340916921],
    [29.070477557, 8.900570474],
    [29.268166845, 8.469980176],
    [29.488120563, 8.050326245],
    [29.729735831, 7.642758924],
    [29.992350399, 7.248395325],
    [30.275244459, 6.868316372],
    [30.577642618, 6.503563836],
    [30.898716024, 6.155137477],
    [31.237584637, 5.823992308],
    [31.59331964, 5.511035974],
    [31.964945991, 5.217126269],
    [32.351445086, 4.943068776],
    [32.751757558, 4.68961467],
    [33.164786179, 4.457458649],
    [33.589398866, 4.247237039],
    [34.024431785, 4.05952604],
    [34.468692541, 3.894840157],
    [34.920963447, 3.753630782],
    [35.380004858, 3.636284959],
    [35.844558575, 3.543124327],
    [36.313351288, 3.47440423],
    [36.785098069, 3.430313027],
    [37.258505893, 3.410971568],
    [37.732277181, 3.416432868],
    [38.20511336, 3.446681956],
    [38.675718419, 3.501635922],
    [39.142802461, 3.581144142],
    [39.605085242, 3.684988688],
    [40.061299677, 3.812884931],
    [40.510195314, 3.964482314],
    [40.950541761, 4.139365322],
    [41.381132059, 4.33705461],
    [41.80078599, 4.557008327],
    [42.208353312, 4.798623595],
    [42.60271691, 5.061238164],
    [42.982795863, 5.344132224],
    [43.3475484, 5.646530383],
    [43.695974758, 5.967603789],
    [44.027119928, 6.306472401],
    [44.340076261, 6.662207405],
    [44.633985967, 7.033833756],
    [44.908043459, 7.420332851],
    [45.161497565, 7.820645323],
    [45.393653586, 8.233673944],
    [45.603875197, 8.658286631],
    [45.791586195, 9.09331955],
    [45.956272078, 9.537580306],
    [46.097481453, 9.989851211],
    [46.214827276, 10.448892623],
    [46.307987909, 10.91344634],
    [46.376708005, 11.382239053],
    [46.420799208, 11.853985834],
    [46.440140667, 12.327393658],
    [46.434679368, 12.801164946],
    [46.40443028, 13.274001125],
    [46.349476313, 13.744606184],
    [46.269968093, 14.211690226],
    [46.166123547, 14.673973007],
    [41.689249953, 32.417918533],
    [41.56135371, 32.874132968],
    [41.409756327, 33.323028605],
    [41.234873319, 33.763375051],
    [41.037184031, 34.193965349],
    [40.817230314, 34.61361928],
    [40.575615045, 35.021186602],
    [40.313000477, 35.415550201],
    [40.030106417, 35.795629154],
    [39.727708258, 36.16038169],
    [39.406634852, 36.508808049],
    [39.06776624, 36.839953218],
    [38.712031236, 37.152909551],
    [38.340404885, 37.446819257],
    [37.95390579, 37.72087675],
    [37.553593318, 37.974330856],
    [37.140564697, 38.206486876],
    [36.71595201, 38.416708487],
    [36.280919091, 38.604419485],
    [35.836658335, 38.769105369],
    [35.38438743, 38.910314744],
    [34.925346018, 39.027660566],
    [34.460792301, 39.120821199],
    [33.991999588, 39.189541296],
    [33.520252807, 39.233632499],
    [33.046844983, 39.252973957],
    [32.573073695, 39.247512658],
    [32.100237516, 39.21726357],
    [31.629632457, 39.162309604],
    [31.162548415, 39.082801384],
    [30.700265634, 38.978956838],
    [30.244051199, 38.851060595],
    [29.795155562, 38.699463211],
    [29.354809115, 38.524580204],
    [28.924218817, 38.326890916],
    [28.504564886, 38.106937198],
    [28.096997565, 37.86532193],
    [27.702633966, 37.602707362],
    [27.322555013, 37.319813302],
    [26.957802477, 37.017415143],
    [26.609376118, 36.696341737],
    [26.278230949, 36.357473124],
    [25.965274615, 36.00173812],
    [25.671364909, 35.63011177],
    [25.397307417, 35.243612675],
    [25.143853311, 34.843300203],
    [24.91169729, 34.430271582],
    [24.70147568, 34.005658895],
    [24.513764681, 33.570625976],
    [24.349078798, 33.12636522],
    [24.207869423, 32.674094314],
    [24.0905236, 32.215052903],
    [23.997362967, 31.750499186],
    [23.928642871, 31.281706473],
    [23.884551668, 30.809959692],
    [23.865210209, 30.336551868],
    [23.870671508, 29.86278058],
    [23.900920597, 29.389944401],
    [23.955874563, 28.919339342],
    [24.035382783, 28.4522553],
    [24.139227329, 27.989972519]
];

// Controller tray: Y spans of the hollows in the two ends of the pack (display model).
CONTROLLER_BATTERY_RECESS_SPANS = [[-32.935, -32.435], [32.565, 33.065]];

// Controller tray: the runs of the lead on the pack, each [outline (X, Z), Y span] (display model).
CONTROLLER_BATTERY_LEAD_BOXES = [
    [
        [
            [44.682489406, 22.189379166],
            [26.356775174, 17.565722831],
            [25.62286147, 20.47456636],
            [43.948575702, 25.098222695]
        ],
        [33.065, 34.565]
    ],
    [
        [
            [26.356775174, 17.565722831],
            [24.90235341, 17.198765979],
            [24.168439706, 20.107609508],
            [25.62286147, 20.47456636]
        ],
        [22.0, 34.565]
    ]
];

// Controller tray: points (X, Y, Z) of the free run of the lead (display model).
CONTROLLER_BATTERY_LEAD_PATH = [
    [24.535396558, 22.0, 18.653187743],
    [21.5, 22.0, 12.0],
    [21.5, 28.5, 12.0],
    [21.5, 28.5, 39.43],
    [19.35, 27.43, 39.43]
];

// Controller tray: size of the blocks of the free run of the lead (display model).
CONTROLLER_BATTERY_LEAD_NODE = [1.5, 3.0, 1.5];

// Controller tray: the plug of the battery lead in the PowerBoost's socket (display model).
CONTROLLER_PLUG_BOX = [[16.35, 22.35], [17.93, 25.93], [35.43, 43.43]];

// Controller tray: the bosses of the PowerBoost, up to the deck.
CONTROLLER_BOSSES = [[[11.55, 14.75], [-5.59, 0.81], [44.36, 53.0]], [[11.55, 14.75], [12.19, 18.59], [44.36, 53.0]]];

// Controller tray: the PowerBoost lugs, each [outline (Y, Z), X span].
CONTROLLER_POWERBOOST_LUGS = [
    [
        [
            [-2.7025, 13.241],
            [3.1975, 13.241],
            [3.1975, 16.841],
            [1.0475, 18.991],
            [-0.5525, 18.991],
            [-2.7025, 16.841]
        ],
        [11.55, 14.75]
    ],
    [
        [
            [10.4375, 13.241],
            [16.3375, 13.241],
            [16.3375, 16.841],
            [14.1875, 18.991],
            [12.5875, 18.991],
            [10.4375, 16.841]
        ],
        [11.55, 14.75]
    ]
];

// Controller tray: the 45 degree gussets over those lugs, each [outline (X, Z), Y span].
CONTROLLER_POWERBOOST_LUG_GUSSETS = [
    [[[11.55, 18.991], [14.75, 18.991], [11.55, 22.191]], [-0.5525, 1.0475]],
    [[[11.55, 18.991], [14.75, 18.991], [11.55, 22.191]], [12.5875, 14.1875]]
];

// Controller tray: the insert holes in the bosses and lugs of the PowerBoost, as rods along X.
CONTROLLER_BOSS_INSERT_HOLES = [
    [[11.55, -2.39, 47.56], [14.75, -2.39, 47.56], 2.9],
    [[11.55, 15.39, 47.56], [14.75, 15.39, 47.56], 2.9],
    [[11.55, 0.2475, 16.191], [14.75, 0.2475, 16.191], 2.9],
    [[11.55, 13.3875, 16.191], [14.75, 13.3875, 16.191], 2.9]
];

// PowerBoost: the inserts in its bosses and lugs, as rods along X (display model).
CONTROLLER_BOSS_INSERTS = [
    [[11.75, -2.39, 47.56], [14.75, -2.39, 47.56], 2.9],
    [[11.75, 15.39, 47.56], [14.75, 15.39, 47.56], 2.9],
    [[11.75, 0.2475, 16.191], [14.75, 0.2475, 16.191], 2.9],
    [[11.75, 13.3875, 16.191], [14.75, 13.3875, 16.191], 2.9]
];

// Controller tray: the inserts of the joint, as rods along X (display model).
CONTROLLER_JOINT_INSERTS = [[[11.65, 28.4, 50.0], [14.65, 28.4, 50.0], 2.9], [[11.65, -28.4, 50.0], [14.65, -28.4, 50.0], 2.9]];

// Controller tray: the shafts and heads of the two joint screws, as rods along X.
CONTROLLER_JOINT_SCREWS = [
    [[9.95, 28.4, 50.0], [13.95, 28.4, 50.0], 2.0],
    [[9.95, -28.4, 50.0], [13.95, -28.4, 50.0], 2.0],
    [[8.35, 28.4, 50.0], [9.95, 28.4, 50.0], 4.0],
    [[8.35, -28.4, 50.0], [9.95, -28.4, 50.0], 4.0]
];

// Controller tray: the inserts of the lower joint, as vertical rods (display model).
CONTROLLER_LOWER_JOINT_INSERTS = [[[15.2, 22.0, 3.3], [15.2, 22.0, 6.3], 2.8], [[15.2, -22.0, 3.3], [15.2, -22.0, 6.3], 2.8]];

// Controller tray: the shafts and heads of the two lower joint screws, as vertical rods.
CONTROLLER_LOWER_JOINT_SCREWS = [
    [[15.2, 22.0, 1.8], [15.2, 22.0, 5.8], 2.0],
    [[15.2, -22.0, 1.8], [15.2, -22.0, 5.8], 2.0],
    [[15.2, 22.0, 0.2], [15.2, 22.0, 1.8], 4.0],
    [[15.2, -22.0, 0.2], [15.2, -22.0, 1.8], 4.0]
];

// PowerBoost: its board (display model).
POWERBOOST_PLATE_BOX = [[14.75, 16.35], [-4.93, 17.93], [14.03, 50.1]];

// PowerBoost: the holes of its board, as rods along X.
POWERBOOST_PLATE_HOLES = [
    [[14.75, -2.39, 47.56], [16.35, -2.39, 47.56], 2.5],
    [[14.75, 15.39, 47.56], [16.35, 15.39, 47.56], 2.5],
    [[14.75, 0.2475, 16.191], [16.35, 0.2475, 16.191], 2.3],
    [[14.75, 13.3875, 16.191], [16.35, 13.3875, 16.191], 2.3]
];

// PowerBoost: its parts (display model).
POWERBOOST_COMPONENT_BOXES = [
    [[16.35, 19.35], [2.75, 10.25], [44.5, 50.1]],
    [[16.35, 22.35], [10.57, 17.93], [35.43, 43.43]],
    [[16.35, 20.85], [8.47, 13.47], [23.2, 28.2]],
    [[16.35, 19.35], [-1.93, 14.07], [20.1, 44.5]]
];

// PowerBoost: the shafts and heads of its four screws, as rods along X.
POWERBOOST_SCREW_RODS = [
    [[12.35, -2.39, 47.56], [16.35, -2.39, 47.56], 2.0],
    [[12.35, 15.39, 47.56], [16.35, 15.39, 47.56], 2.0],
    [[12.35, 0.2475, 16.191], [16.35, 0.2475, 16.191], 2.0],
    [[12.35, 13.3875, 16.191], [16.35, 13.3875, 16.191], 2.0],
    [[16.35, -2.39, 47.56], [17.95, -2.39, 47.56], 4.0],
    [[16.35, 15.39, 47.56], [17.95, 15.39, 47.56], 4.0],
    [[16.35, 0.2475, 16.191], [17.95, 0.2475, 16.191], 4.0],
    [[16.35, 13.3875, 16.191], [17.95, 13.3875, 16.191], 4.0]
];

// PowerBoost: the room for the solder joints on its back, as rods along X.
POWERBOOST_JOINT_RODS = [
    [[12.75, 3.3175, 18.901], [14.75, 3.3175, 18.901], 2.2],
    [[12.75, 5.8175, 18.901], [14.75, 5.8175, 18.901], 2.2],
    [[12.75, 7.8175, 18.901], [14.75, 7.8175, 18.901], 2.2],
    [[12.75, 10.3175, 18.901], [14.75, 10.3175, 18.901], 2.2],
    [[12.75, 5.1175, 16.191], [14.75, 5.1175, 16.191], 2.2],
    [[12.75, 8.6175, 16.191], [14.75, 8.6175, 16.191], 2.2],
    [[12.75, -3.66, 37.273], [14.75, -3.66, 37.273], 2.2],
    [[12.75, -3.66, 34.733], [14.75, -3.66, 34.733], 2.2],
    [[12.75, -3.66, 32.193], [14.75, -3.66, 32.193], 2.2],
    [[12.75, -3.66, 29.653], [14.75, -3.66, 29.653], 2.2],
    [[12.75, -3.66, 27.113], [14.75, -3.66, 27.113], 2.2],
    [[12.75, -3.66, 24.573], [14.75, -3.66, 24.573], 2.2],
    [[12.75, -3.66, 22.033], [14.75, -3.66, 22.033], 2.2],
    [[12.75, -3.66, 19.493], [14.75, -3.66, 19.493], 2.2]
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
    [[8.45, -8.88, 40.1], [10.45, -8.88, 40.1], 2.0],
    [[8.45, -6.349999, 6.65], [10.45, -6.349999, 6.65], 2.0],
    [[8.45, -6.34, 40.1], [10.45, -6.34, 40.1], 2.0],
    [[8.45, -3.809999, 6.65], [10.45, -3.809999, 6.65], 2.0],
    [[8.45, -3.8, 40.1], [10.45, -3.8, 40.1], 2.0],
    [[8.45, -1.269999, 6.65], [10.45, -1.269999, 6.65], 2.0],
    [[8.45, 1.270001, 6.65], [10.45, 1.270001, 6.65], 2.0],
    [[8.45, 3.810001, 6.65], [10.45, 3.810001, 6.65], 2.0],
    [[8.45, 6.350001, 6.65], [10.45, 6.350001, 6.65], 2.0],
    [[8.45, 8.890001, 6.65], [10.45, 8.890001, 6.65], 2.0]
];

