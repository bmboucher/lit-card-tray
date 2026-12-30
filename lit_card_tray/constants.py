"""
Design constants for the lit card tray insert.

This module is the single source of truth for every dimension shared between
the printed tray, the two PCB designs and the fit-check assembly. All lengths
are millimetres, all angles degrees.

Coordinate frames used throughout the project
---------------------------------------------
Row frame (X, Y, Z)
    X runs along the card row, starting at the inside face of the box wall at
    the driver end (the "back" of the row; "front" is toward +X). Y runs across
    the row and is zero on the row centreline. Z is up, zero at the box floor.
    The tray occupies X from ROW_END_CLEARANCE to BOX_INNER_LENGTH minus
    ROW_END_CLEARANCE. It stands on the box floor on its rim, the rails under
    its side walls and across the row, which are printed as part of the tray.
    The underside of the tray's floor is at Z = BODY_BOTTOM_Z; the two LED
    boards are screwed up against it inside the rim and hang clear of the box
    floor. Cards lean toward -X.

LED board frame (x, y)
    The row carries two identical LED boards, A (at the driver end) and B (at
    the far end), placed by translation only: X = origin + x, Y = y. The
    board's back edge (x = 0) is toward the driver end. The board is viewed
    from its LED side with no mirroring.

Driver board frame (x, y)
    The driver board is screwed to lugs behind the back block with its
    component side toward the box wall (-X). Seen from the component side,
    x runs toward -Y (row Y = DRIVER_BOARD_WIDTH / 2 - x) and y runs up from
    the board's bottom edge (row Z = DRIVER_BOARD_BOTTOM_Z + y). The board's
    left edge (x = 0) is therefore on the +Y side of the row and its right
    edge on the -Y side.

Slot geometry (see ``layout`` for the derived values)
    Cards stand in leaning slots that lean LEAN_ANGLE from vertical. The slots
    are separated by clear acrylic sheets, each DIVIDER_SHEET_THICKNESS thick,
    that slide into grooves in the side walls and a slot through the floor,
    over the LEDs of one slot. The seat of a slot is a ramp perpendicular to
    the faces that starts at Z = CARD_SEAT_Z at the foot of the face behind it
    (the back block for slot 0, the sheet of the slot before for the others),
    so a stack of cards lies against that face. The slot cells, SLOT_PITCH long
    along X, start at ROW_CELLS_START_X. The controller tray has its own lean,
    card seat and underside (``CONTROLLER_*``).
"""

import math

###### BOX AND CARDS ######

BOX_INNER_LENGTH: float = 289.0
"""Interior box dimension along a card row (row frame X)."""

BOX_INNER_WIDTH: float = 473.0
"""Interior box dimension across all rows."""

BOX_INNER_HEIGHT: float = 93.6
"""Interior box height from floor to the underside of the closed lid."""

ROW_COUNT: int = 7
"""Number of card rows across the box."""

ROW_PITCH: float = BOX_INNER_WIDTH / ROW_COUNT
"""Centre-to-centre spacing of adjacent rows (about 67.57)."""

CARD_WIDTH: float = 59.0
"""Card dimension across the row."""

CARD_HEIGHT: float = 91.0
"""Card dimension along its leaning slot."""

CARD_THICKNESS: float = 0.3
"""Thickness of one unsleeved card."""

PILE_CARD_COUNT: int = 10
"""Cards in a typical card pile, used for the fit-check model."""

###### ROW AND TRAY ENVELOPE ######

ROW_END_CLEARANCE: float = 0.3
"""Gap between each end of the tray and the box wall."""

ROW_SIDE_CLEARANCE: float = 0.3
"""Total side-to-side slack allowed per row."""

TRAY_WIDTH: float = 67.27
"""Outside width of the tray (ROW_PITCH minus ROW_SIDE_CLEARANCE, rounded down)."""

TRAY_START_X: float = ROW_END_CLEARANCE
"""Row-frame X of the back end of the tray."""

TRAY_END_X: float = BOX_INNER_LENGTH - ROW_END_CLEARANCE
"""Row-frame X of the front end of the tray."""

LED_BOARD_COUNT: int = 2
"""LED boards per row (A at the driver end, B at the far end; identical, placed by translation)."""

SLOTS_PER_BOARD: int = 12
"""Card slots lit by one LED board, and LED groups on it."""

SLOTS_PER_ROW: int = SLOTS_PER_BOARD * LED_BOARD_COUNT
"""Card slots in a full row."""

###### LEVELS OF THE TRAY (ROW FRAME Z) ######

BOX_FLOOR_Z: float = 0.0
"""Row-frame Z of the box floor, on which the rails of the tray stand."""

LED_BOARD_BOTTOM_Z: float = 2.0
"""Row-frame Z of the underside of the LED boards: the clearance above the box floor for screw heads and solder.
Measured on the soldered boards on 2026-12-28: the solder joints add at most ``LED_SOLDER_JOINT_HEIGHT`` under a board
and the screw heads ``LED_SCREW_HEAD_MEASURED_HEIGHT``. The first tray had 4 here; 2 of it were given up."""

LED_SOLDER_JOINT_HEIGHT: float = 1.7
"""Largest height of a solder joint below an LED board, measured on 2026-12-28."""

LED_SCREW_HEAD_MEASURED_HEIGHT: float = 1.2
"""Height of the heads of the screws that hold the LED boards, measured on 2026-12-28."""

LED_BOARD_THICKNESS: float = 1.6
"""Finished thickness of the LED board: the standard 1.6 mm, at which the boards were ordered."""

BODY_BOTTOM_Z: float = LED_BOARD_BOTTOM_Z + LED_BOARD_THICKNESS
"""Row-frame Z of the underside of the tray's floor and of the tops of the LED boards, and of the tops of the rails of the
tray (its foot, Z 0 to BODY_BOTTOM_Z)."""

LED_BODY_HEIGHT: float = 0.6
"""LED body height above the board (KT-0603W datasheet: 0.6 with a tolerance of 0.1)."""

LED_CAVITY_HEIGHT: float = 1.4
"""Height of the cavities that hold the LEDs and resistors, from the body underside to their roof."""

WALL_TOP_Z: float = 56.0
"""Row-frame Z of the tops of the side walls and of the decks of the back and front block."""

###### LEANING SLOTS ######

LEAN_ANGLE: float = 27.0
"""Angle from vertical of the slot faces, the divider sheets and the leaning cards of the regular tray; card tops lean
toward -X."""

SLOT_PITCH: float = 10.0
"""Centre-to-centre spacing of adjacent slots along X, and the length of a cell."""

FIRST_SLOT_CENTER_X: float = 51.0
"""Row-frame X of the centre of the floor of slot 0, at the back of the row; slot k is SLOT_PITCH * k further on."""

ROW_CELLS_START_X: float = FIRST_SLOT_CENTER_X - SLOT_PITCH / 2
"""Row-frame X where the cells begin; cell k holds slot k and is SLOT_PITCH long."""

VIEW_ANGLE_FRONT: float = 30.0
"""Angle from vertical, for a viewer in front of the row, used to report how much of the front card of a stack shows."""

SIDE_WALL_THICKNESS: float = 3.4
"""Thickness of each long side wall; thick enough for the joint keys."""

POCKET_WIDTH: float = TRAY_WIDTH - 2 * SIDE_WALL_THICKNESS
"""Clear width between the side walls (60.47)."""

###### FLOOR AND LED CAVITIES ######

LED_CAVITY_LENGTH: float = 4.0
"""Length along X of the cavity under each divider sheet that holds the LEDs, resistors and rails."""

LED_CAVITY_WIDTH: float = 58.4
"""Width across the row of each LED cavity."""

HOLLOW_ROOF_THICKNESS: float = 2.0
"""Thickness of the printed bridge that roofs the hollow under the back block."""

###### RIM AND BOARD COMPARTMENT ######

BOARD_COMPARTMENT_END_CLEARANCE: float = 0.9
"""Gap between the first and last cell and the rails of the tray that close the LED board compartment."""

CROSS_RAIL_WIDTH: float = 1.6
"""Length along X of the rail at the back end of the board compartment (the board rail), which is part of the tray."""

WIRE_WINDOW_HALF_WIDTH: float = 10.5
"""Half-width across the row of the wire window in the compartment wall and of the wire gaps (full height of the rail)
in the board rail and the wall rail of the tray."""

WIRE_WINDOW_TOP_Z: float = 10.0
"""Row-frame Z of the top of the wire window in the compartment wall."""

FOOT_BLOCK_BOARD_CLEARANCE: float = 0.5
"""Gap between the top of the foot blocks (the two blocks on the box floor between the driver board and the board
rail, which give the print more contact with the bed) and the bottom edge of the driver board."""

###### HEAT-SET INSERTS AND SCREWS (M2) ######

INSERT_LENGTH: float = 3.0
"""Length of an M2 heat-set insert."""

INSERT_OUTER_DIAMETER: float = 3.0
"""Outer diameter of the M2 heat-set insert in hand, measured over the knurls."""

INSERT_PILOT_DIAMETER: float = 2.7
"""Diameter of the smooth lead-in end of the same insert, measured."""

INSERT_HOLE_DIAMETER_HORIZONTAL: float = 2.9
"""Diameter of the insert holes whose axis is horizontal when the piece is printed: the lugs of the driver board and of
the controller board, the PowerBoost bosses and PowerBoost lugs and the upper joint bosses of the controller tray. Chosen from the insert fit
coupon printed on 2026-12-28 with the inserts measured in ``INSERT_OUTER_DIAMETER`` and ``INSERT_PILOT_DIAMETER``. An
installed insert is modelled as a cylinder that fills its hole: the knurls of the real insert melt into the wall."""

INSERT_HOLE_DIAMETER_VERTICAL: float = 2.8
"""Diameter of the insert holes whose axis is vertical when the piece is printed: the LED board holes in the tray floor,
the lower joint lugs of the back piece of the controller tray and the test jig spacer. Chosen from the insert fit coupon
printed on 2026-12-28 with the inserts measured in ``INSERT_OUTER_DIAMETER`` and ``INSERT_PILOT_DIAMETER``. An installed
insert is modelled as a cylinder that fills its hole: the knurls of the real insert melt into the wall."""

LED_INSERT_HOLE_DEPTH: float = 3.2
"""Depth of the insert holes in the underside of the tray's floor: the length of the insert and 0.2 beyond it. The holes
end below the seat ramps of the slots."""

SCREW_DIAMETER: float = 2.0
"""Thread diameter of the M2 screws."""

SCREW_LENGTH: float = 4.0
"""Length of an M2 screw under the head."""

SCREW_HEAD_HEIGHT: float = 1.6
"""Largest height of the pan or button head of a screw."""

SCREW_HEAD_DIAMETER: float = 4.0
"""Largest diameter of the head of a screw."""

MOUNT_HOLE_DIAMETER: float = 2.6
"""Diameter of the unplated screw holes in both PCBs."""

LED_SCREW_CELLS: tuple[int, ...] = (1, 6, 11)
"""Index within a board of the cell boundaries (counted from the board's back edge) where its three screws are."""

LED_SCREW_Y: float = 20.0
"""Distance from the centreline of the LED board screws (there are two at each position)."""

###### INSERT FIT COUPON ######
# A small test print for choosing the insert hole diameter. Frame: x along the row of diameters, y across, z up with
# z = 0 on the print bed. Every hole is LED_INSERT_HOLE_DEPTH deep.

INSERT_COUPON_NAME: str = "insert_fit_coupon"
"""File stem of the coupon's OpenSCAD source, STL and pictures."""

INSERT_COUPON_CACHE_DIR: str = "coupon"
"""Folder under build/ that holds the coupon's export cache. Its source, STL and pictures lie in mechanical/cad,
mechanical/stl and mechanical/renders, beside those of the other printed parts."""

INSERT_COUPON_DIAMETERS: tuple[float, ...] = (2.6, 2.7, 2.8, 2.9, 3.0, 3.1)
"""Candidate hole diameters, one column each, in order along x."""

INSERT_COUPON_PITCH: float = 8.0
"""Distance along x between two columns of holes."""

INSERT_COUPON_END_MARGIN: float = 4.0
"""Distance from each end face of the coupon to the centre of the nearest column."""

INSERT_COUPON_BLOCK_WIDTH: float = 12.0
"""Extent in y of the solid block that stands on the bed."""

INSERT_COUPON_SHELF_WIDTH: float = 8.0
"""Extent in y of the raised shelf, which is printed on support like the floor of the tray."""

INSERT_COUPON_RAIL_WIDTH: float = 2.0
"""Extent in y of the rail that carries the far edge of the shelf."""

INSERT_COUPON_SKIN: float = 1.2
"""Plastic left above the blind end of the holes in the shelf; with the hole depth it gives the shelf's thickness."""

INSERT_COUPON_HORIZONTAL_Z: float = 5.0
"""Height of the axes of the horizontal holes, which open in the face y = 0."""

INSERT_COUPON_VERTICAL_Y: float = 8.0
"""y of the vertical holes of the block (one row opens upward, one downward on the bed)."""

INSERT_COUPON_SHELF_HOLE_Y: float = 16.0
"""y of the holes that open downward in the underside of the shelf."""

INSERT_COUPON_LABEL_Y: float = 3.0
"""y of the centres of the engraved diameters on the top face."""

INSERT_COUPON_TEXT_SIZE: float = 3.0
"""Letter height of the engraved diameters."""

INSERT_COUPON_TEXT_DEPTH: float = 0.4
"""Depth of the engraved diameters."""

INSERT_COUPON_TEXT_WIDTH_PER_SIZE: float = 0.8
"""Estimated width of one engraved character as a share of the text size (generous for digits and the point)."""

INSERT_COUPON_PROBE_SIZE: float = 0.2
"""Edge of the small cube with which the mesh check looks for material."""

INSERT_COUPON_MESH_TOLERANCE: float = 0.05
"""Largest accepted difference between the exported coupon's bounds and the designed size."""

INSERT_COUPON_SCAD_EPSILON: float = 0.01
"""Distance by which cuts in the coupon's OpenSCAD source run past the faces they open, so that no skin is left."""

###### SOLDER JIG ######
# A printed fixture that holds two driver boards component side down, one row pitch apart, while their chain connectors
# are soldered. Frame: x along the two boards, y across, z up with z = 0 on the print bed. Board position 0 is at low x
# and position 1 at high x. A driver board frame point (bx, by) of the board in position i lies at
# x = SOLDER_JIG_BASE_MARGIN + i * ROW_PITCH + DRIVER_BOARD_WIDTH - bx and y = SOLDER_JIG_BASE_MARGIN + by, and the
# component face of both boards is at z = SOLDER_JIG_BASE_THICKNESS + SOLDER_JIG_POST_HEIGHT.

SOLDER_JIG_NAME: str = "solder_jig"
"""File stem of the solder jig's OpenSCAD source, STL and pictures."""

SOLDER_JIG_CACHE_DIR: str = "solder_jig"
"""Folder under build/ that holds the solder jig's export cache. Its source, STL and pictures lie in mechanical/cad,
mechanical/stl and mechanical/renders, beside those of the other printed parts."""

SOLDER_JIG_BOARD_COUNT: int = 2
"""Driver boards the jig holds side by side."""

SOLDER_JIG_BASE_THICKNESS: float = 3.0
"""Thickness of the base plate."""

SOLDER_JIG_BASE_MARGIN: float = 5.0
"""Distance by which the base plate reaches beyond the outline of the two boards on every side."""

SOLDER_JIG_BASE_CORNER_RADIUS: float = 3.0
"""Radius of the corners of the base plate, seen from above."""

SOLDER_JIG_POST_HEIGHT: float = 20.0
"""Height of the posts above the base plate, which is the free height under the boards: the component face of a board
lies on the tops of its posts."""

SOLDER_JIG_POST_TOP_DIAMETER: float = 6.0
"""Diameter of a post at its top."""

SOLDER_JIG_POST_BASE_DIAMETER: float = 9.5
"""Diameter of a post where it stands on the base plate; its side is straight from there to the top."""

SOLDER_JIG_INSERT_HOLE_DEPTH: float = 8.0
"""Depth of the blind insert hole in the top of a post: room for the insert, for the plastic it displaces and for a
screw longer than ``SCREW_LENGTH``. The hole has the diameter ``INSERT_HOLE_DIAMETER_VERTICAL``."""

SOLDER_JIG_PEDESTAL_GAP: float = 0.0
"""Distance between the top of a pedestal and the body of the socket when the board lies on the posts. Zero, so that the
socket is pressed flat against the board. Raise it if a printed pedestal keeps a board off its posts; make it
negative, which makes the pedestal taller, if a printed pedestal does not reach its socket."""

SOLDER_JIG_PEDESTAL_GAP_MIN: float = -0.3
"""Lower end of the range within which ``SOLDER_JIG_PEDESTAL_GAP`` may be tuned after a test print. A lower value keeps
the board off its posts."""

SOLDER_JIG_PEDESTAL_GAP_MAX: float = 0.3
"""Upper end of that range. A larger value leaves the socket loose."""

SOLDER_JIG_PEDESTAL_CHAMFER: float = 0.5
"""Size of the 45 degree chamfer round the top of a pedestal, so that a socket that hangs loose in its holes slides onto
the pedestal. The flat top lies this far inside the outline of the socket body."""

SOLDER_JIG_HEADER_LABEL_INSET: float = 9.0
"""Distance along x from the edge of a board that carries the pin header to the centre of the label "J2"."""

SOLDER_JIG_SOCKET_LABEL_GAP: float = 2.0
"""Distance along x between the label "J1" and its pedestal, by the estimated width of the label."""

SOLDER_JIG_TEXT_SIZE: float = 4.0
"""Letter height of the engraved labels."""

SOLDER_JIG_TEXT_DEPTH: float = 0.4
"""Depth of the engraved labels."""

SOLDER_JIG_TEXT_WIDTH_PER_SIZE: float = 0.8
"""Estimated width of one engraved character as a share of the text size (generous for capitals and digits)."""

SOLDER_JIG_PROBE_SIZE: float = 0.2
"""Edge of the small cube with which the mesh check looks for material."""

SOLDER_JIG_MESH_TOLERANCE: float = 0.05
"""Largest accepted difference between the exported jig's bounds and the designed size."""

SOLDER_JIG_SCAD_EPSILON: float = 0.01
"""Distance by which solids of the jig's OpenSCAD source overlap, and cuts run past the faces they open."""

###### ACRYLIC DIVIDER SHEETS ######
# The dividers between the slots are clear acrylic sheets, laser cut. A sheet stands in a groove over the LEDs of one
# slot: its bottom edge takes the light in, and its top throws it onto the card fronts of the pile behind it.

DIVIDER_SHEET_THICKNESS: float = 3.0
"""Nominal thickness of the acrylic sheet."""

DIVIDER_SHEET_THICKNESS_TOLERANCE: float = 0.10
"""Fraction by which the thickness of cast acrylic may differ from nominal."""

DIVIDER_SHEET_WIDTH: float = 63.0
"""Size of a divider sheet across the row: the pocket width plus the two side wall grooves, less the clearance."""

DIVIDER_SHEET_LENGTH: float = 57.2
"""Finished size of a divider sheet up the lean, from its bottom edge to the tip of its bevelled top edge, which then
lies at the top of the side walls."""

DIVIDER_SANDING_ALLOWANCE: float = 1.0
"""Extra length of the laser-cut blank at the top edge, removed when the bevel is sanded."""

DIVIDER_BEVEL_ANGLE: float = 30.0
"""Angle between the bevelled top edge and the faces of the sheet. The bevel slopes down from the rear face (which looks
at the card fronts of the lit pile) to the front face (which the next pile leans on)."""

DIVIDER_MATT_BAND_HEIGHTS: tuple[float, ...] = (6.0, 10.0)
"""Engraved heights of the matt band of the trial sheets with a square top edge, one drawing each. The band starts
``DIVIDER_MATT_BAND_INSET`` below the top edge."""

DIVIDER_MATT_BAND_INSET: float = 1.0
"""Distance kept between the outline of the engraved band and the cut edges of the sheet: Ponoko advises at least 1 mm
between the elements of a drawing."""

DIVIDER_DXF_DIR: str = "dxf"
"""Folder under mechanical/ that holds the laser cutting drawings."""

DIVIDER_GROOVE_WIDTH: float = 3.5
"""Width, perpendicular to the lean, of each groove in the side walls and of the slot through the floor that holds a
divider sheet. The thickness of cast acrylic may differ from nominal by 10 percent."""

DIVIDER_GROOVE_DEPTH: float = 1.5
"""Depth of the groove into each side wall."""

DIVIDER_LEDGE_WIDTH: float = 1.4
"""Part of the groove width, measured back from the front wall of the groove, that the seat plane closes at the bottom:
the bottom edge of the sheet stands on it. The rest of the width is open down to the LED cavity."""

LED_TO_DIVIDER_GAP: float = 1.3
"""Vertical distance from the top of an LED up to the middle of the opening under its divider sheet."""

CARD_SEAT_Z: float = (
    BODY_BOTTOM_Z
    + LED_BODY_HEIGHT
    + LED_TO_DIVIDER_GAP
    + (DIVIDER_SHEET_THICKNESS - (DIVIDER_GROOVE_WIDTH - DIVIDER_LEDGE_WIDTH) / 2) * math.sin(math.radians(LEAN_ANGLE))
)
"""Row-frame Z of the back, lowest, edge of each seat (6.385281): where the front face of a sheet of nominal thickness
meets the seat plane of its groove. The seat of a slot is a ramp perpendicular to the sheets that rises from there."""

BACK_WALL_THICKNESS: float = 2.66
"""Perpendicular thickness of the printed wall between slot 0 and the hollow."""

FULL_SLOT_CARD_COUNT: int = int((SLOT_PITCH * math.cos(math.radians(LEAN_ANGLE)) - DIVIDER_SHEET_THICKNESS) / CARD_THICKNESS)
"""Unsleeved cards that fill the clear width of a slot between two divider sheets (19)."""

DIVIDER_BEVEL_BLANK_STEM: str = "divider_bevel_blank"
"""File name, without extension, of the drawing of the blank that gets the sanded bevel."""

DIVIDER_MATT_BAND_STEM: str = "divider_matt_band"
"""Start of the file names of the matt band drawings; the band height follows it."""

DIVIDER_PICTURE_NAME: str = "divider_sheets.png"
"""File name of the picture of the drawings, in the renders folder."""

DIVIDER_DXF_VERSION: str = "AC1021"
"""DXF version of the drawings (AutoCAD 2007), which Ponoko's help names as the most compatible."""

DIVIDER_DXF_UNITS: int = 4
"""Value of the DXF header variable $INSUNITS for millimetres."""

DIVIDER_DXF_MEASUREMENT: int = 1
"""Value of the DXF header variable $MEASUREMENT for metric drawings."""

DIVIDER_DXF_CUT_LAYER: str = "CUT"
"""Layer of the cutting outline."""

DIVIDER_DXF_ENGRAVE_LAYER: str = "ENGRAVE_AREA"
"""Layer of the outline of an area engraving."""

DIVIDER_DXF_CUT_COLOR: int = 5
"""AutoCAD colour index of cutting lines: blue."""

DIVIDER_DXF_ENGRAVE_COLOR: int = 8
"""AutoCAD colour index of area engraving outlines: gray."""

###### BEVEL SANDING JIG ######
# A printed jig that holds one divider sheet at a set angle to sandpaper while its top edge is bevelled. It writes its
# own OpenSCAD source; the frames are described in lit_card_tray/bevel_jig/models.py.

BEVEL_JIG_NAME: str = "bevel_jig"
"""Prefix of every file of the bevel sanding jig."""

BEVEL_JIG_CACHE_DIR: str = "bevel_jig"
"""Folder under ``build/`` for the 3MF files that OpenSCAD exports."""

BEVEL_JIG_ANGLES: tuple[float, ...] = (25.0, 30.0, 35.0, 40.0, 45.0)
"""Angle settings of the jig: the angle of the sheet against the paper."""

BEVEL_JIG_MIDDLE_ANGLE: float = 35.0
"""Setting at which the finished tip lies directly below the pivot."""

BEVEL_JIG_ANGLE_STEP: float = 5.0
"""Difference between neighbouring settings. The pivot is at the height at which the tip meets the paper exactly one
step to each side of ``BEVEL_JIG_MIDDLE_ANGLE``."""

BEVEL_JIG_PIVOT_TIP_DISTANCE: float = 8.0
"""Distance from the pivot axis to the finished tip of the sheet."""

BEVEL_JIG_CARRIER_PROFILE: tuple[tuple[float, float], ...] = (
    (-14.0, 0.0), (53.0, 0.0), (56.5, -3.5), (56.5, -8.0), (54.5, -10.0), (-14.0, -10.0))
"""Side profile of the carrier, (u, v): u along the sheet from its bottom edge toward the tip, v normal to the sheet,
0 on the reference face, positive into the sheet."""

BEVEL_JIG_CARRIER_WIDTH: float = 77.2
"""Width of the carrier across the sheet (y). It leaves the spring bar's end blocks 6.6 wide, so that 1.0 of wall
stays on each side of their counterbores."""

BEVEL_JIG_CARRIER_SIDE_GAP: float = 0.2
"""Gap between each side face of the carrier and its cheek before the screws are tightened."""

BEVEL_JIG_LEDGE_U: tuple[float, float] = (-14.0, -8.0)
"""Span in u of the ledge on the reference face behind the stop bar."""

BEVEL_JIG_LEDGE_HEIGHT: float = 5.0
"""Height of the ledge above the reference face."""

BEVEL_JIG_STOP_BAR_LENGTH: float = 60.0
"""Length in y of the stop bars and of the ledge."""

BEVEL_JIG_STOP_BAR_HEIGHT: float = 5.0
"""Height of the stop bars above the reference face."""

BEVEL_JIG_FINE_BAR_WIDTH: float = 8.0
"""Width in u of the FINE stop bar: its front face is at u = 0."""

BEVEL_JIG_COARSE_BAR_WIDTH: float = 7.7
"""Width in u of the COARSE stop bar, which holds the sheet 0.3 further back."""

BEVEL_JIG_STOP_SCREW_U: float = -4.15
"""Position in u of the two stop bar screws."""

BEVEL_JIG_STOP_SCREW_Y: float = 22.0
"""Distance of the two stop bar screws from the centre line."""

BEVEL_JIG_INDEX_INSERT: tuple[float, float] = (-5.4, -5.0)
"""(u, v) of the index insert in each side face of the carrier."""

BEVEL_JIG_SPRING_U: float = 22.0
"""Centre of the spring bar in u."""

BEVEL_JIG_SPRING_WIDTH: float = 10.0
"""Width of the spring bar in u."""

BEVEL_JIG_SPRING_SPAN: float = 64.0
"""Distance between the inner faces of the spring bar's end blocks, which keep the sheet centred."""

BEVEL_JIG_SPRING_HEIGHT: float = 6.0
"""Height of the spring bar above the reference face."""

BEVEL_JIG_SPRING_BEAM_THICKNESS: float = 2.4
"""Thickness of the spring bar's beam."""

BEVEL_JIG_SPRING_BUMP_LENGTH: float = 20.0
"""Length in y of the bump under the beam."""

BEVEL_JIG_SPRING_BUMP_HEIGHT: float = 1.2
"""Height of the bump under the beam."""

BEVEL_JIG_SPRING_BUMP_WIDTH: float = 6.0
"""Width in u of the bump's top; its flanks are at 45 degrees."""

BEVEL_JIG_SPRING_SCREW_Y: float = 35.3
"""Distance of the two spring bar screws from the centre line."""

BEVEL_JIG_SHEET_MIN_THICKNESS: float = 2.7
"""Thinnest sheet that the spring has to hold."""

BEVEL_JIG_SHEET_MAX_THICKNESS: float = 3.3
"""Thickest sheet that the spring has to pass."""

BEVEL_JIG_CHEEK_THICKNESS: float = 6.0
"""Thickness of each cheek of the base."""

BEVEL_JIG_STRIP_X: tuple[float, float] = (-95.0, 8.0)
"""Span in x of the bottom strip of a cheek (base frame: z = 0 on the paper, x forward, pivot at x = 0)."""

BEVEL_JIG_STRIP_Z: tuple[float, float] = (1.5, 12.0)
"""Span in z of the bottom strip of a cheek: from the belly to the top of the vertical front edge."""

BEVEL_JIG_TOP_CORNER_X: float = -26.0
"""x of the front end of a cheek's flat top edge. One straight edge slopes from there down to the top of the front edge."""

BEVEL_JIG_TOP_MARGIN: float = 3.2
"""Height of the flat top edge above the index recess, before rounding up to a whole print layer."""

BEVEL_JIG_FRONT_FOOT_X: tuple[float, float] = (-4.0, 8.0)
"""Span in x of the front foot under each cheek."""

BEVEL_JIG_REAR_FOOT_X: tuple[float, float] = (-95.0, -75.0)
"""Span in x of the rear foot under each cheek."""

BEVEL_JIG_CROSS_BAR_X: tuple[float, float] = (-95.0, -85.0)
"""Span in x of the cross bar that joins the cheeks."""

BEVEL_JIG_CROSS_BAR_HEIGHT: float = 8.0
"""Height of the cross bar, whose top is flush with the tops of the cheeks."""

BEVEL_JIG_CLEARANCE_HOLE_DIAMETER: float = 2.4
"""Clearance hole of every screw."""

BEVEL_JIG_COUNTERBORE_DIAMETER: float = 4.6
"""Counterbore of every screw head, and width of the arc-shaped recess of the index screws."""

BEVEL_JIG_SCREW_FLOOR: float = 1.6
"""Material under every screw head, at the bottom of its counterbore."""

BEVEL_JIG_INSERT_HOLE_DEPTH: float = LED_INSERT_HOLE_DEPTH
"""Depth of every insert hole."""

BEVEL_JIG_TEXT_DEPTH: float = 0.4
"""Depth of the engraved angles."""

BEVEL_JIG_TEXT_FONT: str = "Liberation Sans:style=Bold"
"""Font of the engraved angles and of the raised words on the stop bars: the bold style of OpenSCAD's default font."""

BEVEL_JIG_BAR_CAP_HEIGHT: float = 5.5
"""Wanted height of the capital letters on the stop bars."""

BEVEL_JIG_BAR_TEXT_SIZE: float = 5.756
"""OpenSCAD text size that gives the wanted capital height; the mesh check measures the result."""

BEVEL_JIG_BAR_TEXT_LAYERS: int = 3
"""Print layers of the raised words, which are printed in a second colour."""

BEVEL_JIG_BAR_CAP_TOLERANCE: float = 0.3
"""Largest accepted difference between the measured and the wanted capital height."""

BEVEL_JIG_BAR_TEXT_EDGE_MARGIN: float = 0.8
"""Smallest accepted distance from a word to a long edge of its bar's face."""

BEVEL_JIG_BAR_TEXT_SCREW_MARGIN: float = 1.0
"""Smallest accepted distance from a word to a screw counterbore."""

BEVEL_JIG_ANGLE_TEXT_SIZE: float = 8.6
"""OpenSCAD size of the engraved angles, in ``BEVEL_JIG_TEXT_FONT``; the mesh check measures the digits."""

BEVEL_JIG_ANGLE_NUMBERS: tuple[tuple[float, float], ...] = (
    (-71.0, 12.4), (-71.0, 29.3), (-85.2, 30.4), (-71.0, 43.8), (-85.2, 45.4),
)
"""(x, z) of the centre of each angle's number on a cheek, in the order of the angles. They stand behind the arc of index
holes, staggered so that every leader line passes between the other numbers and holes."""

BEVEL_JIG_ANGLE_LEADER_STARTS: tuple[tuple[float, float], ...] = (
    (-63.9, 14.3), (-63.9, 32.5), (-85.7, 35.6), (-63.8, 43.0), (-82.2, 50.6),
)
"""(x, z) where each number's leader line begins, beside its number. The line runs from there toward its index hole and
ends at the edge of the arc-shaped recess."""

BEVEL_JIG_LEADER_WIDTH: float = 0.8
"""Width of the engraved leader lines."""

BEVEL_JIG_DIGIT_HEIGHT: float = 7.0
"""Smallest accepted height of the engraved digits."""

BEVEL_JIG_LABEL_OUTLINE_MARGIN: float = 2.5
"""Smallest accepted distance from a number or leader to the outline of the cheek and to its belly."""

BEVEL_JIG_NUMBER_GAP: float = 1.5
"""Smallest accepted distance between two of the engraved angles."""

BEVEL_JIG_LEADER_CLEARANCE: float = 1.0
"""Smallest accepted distance from a leader to another leader and to another angle's number and hole, and from a number
to the recess."""

BEVEL_JIG_LEADER_REACH: float = 1.5
"""Largest accepted distance from a leader's start to the nearest engraved line of its number."""

BEVEL_JIG_LEADER_WIDTH_TOLERANCE: float = 0.1
"""Largest accepted difference between the measured and the wanted width of a leader."""

BEVEL_JIG_ENGRAVING_DEPTH_TOLERANCE: float = 0.05
"""Largest accepted difference between the measured and the wanted depth of the engraving."""

BEVEL_JIG_SHAPE_MISMATCH_LIMIT: float = 0.05
"""Largest accepted area in which a number or word differs from its reference, as a fraction of the reference's area."""

BEVEL_JIG_BAR_TEXT_CENTER_TOLERANCE: float = 0.5
"""Largest accepted offset of a stop bar's word from the middle between the counterbores and from the bar's centre
line."""

BEVEL_JIG_SCAD_EPSILON: float = 0.01
"""Distance by which cuts and unions in the OpenSCAD source overlap."""

BEVEL_JIG_TIP_HEIGHT_LIMIT: float = 0.15
"""Largest accepted height of the finished tip above or below the paper."""

BEVEL_JIG_LENGTH_LIMIT: float = 0.3
"""Largest accepted difference of the finished length from ``DIVIDER_SHEET_LENGTH`` with the FINE bar."""

BEVEL_JIG_FINE_CUT_RANGE: tuple[float, float] = (0.10, 0.25)
"""Accepted extra depth of cut, measured normal to the paper, of the FINE bar over the COARSE bar."""

BEVEL_JIG_PAPER_CLEARANCE: float = 1.5
"""Smallest accepted height of anything but the feet and the sheet above the paper."""

BEVEL_JIG_CROSS_BAR_CLEARANCE: float = 2.0
"""Smallest accepted gap between the carrier assembly and the cross bar."""

BEVEL_JIG_INDEX_WEB: float = 1.5
"""Smallest accepted material between neighbouring index holes."""

BEVEL_JIG_CHEEK_MARGIN: float = 2.5
"""Smallest accepted material between a hole or recess of a cheek and its outline."""

BEVEL_JIG_INDEX_POSITION_TOLERANCE: float = 0.05
"""Largest accepted offset of an index hole from the insert at its setting."""

BEVEL_JIG_MIN_THREAD: float = 2.0
"""Smallest accepted length of screw thread in an insert."""

BEVEL_JIG_INSERT_WALL: float = 1.0
"""Smallest accepted plastic around an insert hole."""

BEVEL_JIG_SPRING_MARGIN: float = 0.2
"""Smallest accepted preload gap under the bump and clearance over the beam."""

BEVEL_JIG_PETG_MODULUS_MPA: float = 2000.0
"""Approximate elastic modulus of printed PETG, for the spring estimate."""

BEVEL_JIG_SPRING_STRESS_LIMIT_MPA: float = 25.0
"""Largest accepted estimated bending stress in the spring."""

BEVEL_JIG_SHEET_PLAY_RANGE: tuple[float, float] = (0.3, 0.7)
"""Accepted play of the sheet at each side between the spring blocks."""

BEVEL_JIG_MIN_FOOT_WIDTH: float = 85.0
"""Smallest accepted width over the feet."""

BEVEL_JIG_TOP_CLEARANCE: float = 3.0
"""Smallest accepted material between the index recess and the flat top edge."""

BEVEL_JIG_PIVOT_MARGIN: float = 5.0
"""Smallest accepted material around the pivot counterbore."""

BEVEL_JIG_COUNTERBORE_WALL: float = 1.0
"""Smallest accepted wall beside a counterbore."""

BEVEL_JIG_RADIAL_PLAY: float = (BEVEL_JIG_CLEARANCE_HOLE_DIAMETER - SCREW_DIAMETER) / 2
"""Play of a screw in its clearance hole. The holes in the cheeks are this much higher than the pivot and the settings, so
that the screws rest on the bottoms of their holes, with the carrier pressed down, at the planned positions."""

BEVEL_JIG_DRIVER_LENGTH: float = 40.0
"""Length of the clear path checked outward from a screw head, for the screwdriver."""

BEVEL_JIG_CONTACT_PROBE: float = 0.05
"""How far the mesh check lowers a cheek screw's shank to show that it rests on the bottom of its hole."""

BEVEL_JIG_PROBE_TOLERANCE_MM3: float = 0.002
"""Largest accepted difference between the measured and the computed volume of a screw or insert probe."""

BEVEL_JIG_PROBE_INSET: float = 0.05
"""Distance by which a probe keeps off the faces that it must not count."""

BEVEL_JIG_OVERHANG_LIMIT: float = 45.0
"""Steepest accepted overhang of the base as it is printed, in degrees from the vertical."""

BEVEL_JIG_MESH_TOLERANCE: float = 0.05
"""Largest accepted difference between an exported mesh's bounds and the planned size."""

###### SPLIT OF THE TRAY INTO PRINTED PIECES ######

SPLIT_DIVIDER_INDEX: int = 12
"""Index of the first divider sheet of the front piece: the cut of the body runs between the groove before this
one and this one."""

JOINT_KEY_DEPTH: float = 0.6
"""How far the trapezoid key in each side wall reaches forward past the cut (flanks at 45 degrees). The key is centred
in the wall and the cut is flat on each side of it (the shoulder, ``joints.key_shoulder_width``)."""

JOINT_KEY_TIP_WIDTH: float = 1.0
"""Width across the wall of the flat tip of the key."""

JOINT_GAP: float = 0.1
"""Clearance between the two pieces: the back piece's cut is this far toward -X."""

###### LED BOARD ######

LED_BOARD_WIDTH: float = 59.5
"""LED board dimension across the row."""

LED_BOARD_END_INSET: float = 0.1
"""Gap between each end of an LED board and the end of its 12 cells."""

LED_BOARD_LENGTH: float = SLOTS_PER_BOARD * SLOT_PITCH - 2 * LED_BOARD_END_INSET
"""LED board dimension along the row (119.8)."""

LED_BOARD_CORNER_RADIUS: float = 0.5
"""Outline corner radius of the LED board."""

LEDS_PER_SLOT: int = 3
"""LEDs (each with its own series resistor) lighting one slot."""

CHARLIEPLEX_LINE_COUNT: int = 4
"""Charlieplex lines per LED board; four lines address twelve slots."""

LED_BOARD_FIRST_SLOT_X: float = SLOT_PITCH / 2 - LED_BOARD_END_INSET
"""LED board frame x of the first slot; the slots follow at SLOT_PITCH."""

LED_Y_POSITIONS: tuple[float, ...] = (-20.5, 0.0, 20.5)
"""y coordinates of the three LEDs under each slot."""

RESISTOR_OFFSET_Y: float = 3.0
"""Offset along y of each series resistor centre from its LED centre. Both lie along y
(anode toward -y, cathode toward +y), so the LED cathode pad and the resistor's near pad are neighbours."""

RAIL_OFFSET_X: float = 1.2
"""Distance along x of each slot's anode rail (toward the back edge) and cathode rail from the slot centre."""

EDGE_PAD_PITCH: float = 2.54
"""Pitch of the solder pads along both short edges of the LED board."""

LINE_NET_PREFIX: str = "L"
"""Prefix of the net names of an LED board's own charlieplex lines (L0 to L3)."""

PASS_NET_PREFIX: str = "P"
"""Prefix of the net names of the lines an LED board passes through to the next board (P0 to P3)."""

BACK_END_PAD_NAMES: tuple[str, ...] = ("L0", "P0", "L1", "P1", "L2", "P2", "L3", "P3")
"""Net on each back-end solder pad in order of decreasing y (from +Y to -Y in the row frame). L0-L3 are this board's
own charlieplex lines and P0-P3 are passed through to the front end."""

FRONT_END_PAD_NAMES: tuple[str, ...] = ("P0", "P1", "P2", "P3")
"""Net on each front-end solder pad. Pad Pk lies at the y of the back-end pad Lk, so it faces the next board's Lk."""

EDGE_PAD_Y_POSITIONS: tuple[float, ...] = tuple(
    (len(BACK_END_PAD_NAMES) - 1) / 2 * EDGE_PAD_PITCH - index * EDGE_PAD_PITCH for index in range(len(BACK_END_PAD_NAMES))
)
"""y coordinates of the back-end solder pads, in the same order as BACK_END_PAD_NAMES (8.89 down to -8.89)."""

EDGE_PAD_WIDTH: float = 1.9
"""Width along y of each edge solder pad (back copper layer only)."""

EDGE_PAD_LENGTH: float = 2.0
"""Length along x of each edge solder pad."""

EDGE_PAD_PULLBACK: float = 0.3
"""Distance from the board edge to the start of each edge solder pad."""

LED_HOLE_FRONT_KEEPOUT_RADIUS: float = 1.6
"""Radius around an LED board mounting hole centre kept free of copper on the front layer."""

LED_HOLE_BACK_KEEPOUT_RADIUS: float = 2.5
"""Radius around an LED board mounting hole centre kept free of copper on the back layer (the screw head)."""

CHIP_0603_PAD_CENTER_OFFSET: float = 0.825
"""Distance from a 0603 part centre to each pad centre (envelope of KiCad's
R_0603_1608Metric and LED_0603_1608Metric land patterns)."""

CHIP_0603_PAD_LENGTH: float = 0.875
"""Pad size along the long axis of a 0603 part (envelope of the same land patterns)."""

CHIP_0603_PAD_WIDTH: float = 0.95
"""Pad size across the long axis of a 0603 part."""

CHIP_0603_COURTYARD_LENGTH: float = 2.96
"""Courtyard length of the KiCad 0603 land patterns along the part's long axis."""

LANE_WIDTH: float = 0.5
"""Width of the traces that carry the charlieplex lines along the LED board."""

RAIL_WIDTH: float = 0.4
"""Width of the top-layer traces that join the three LEDs of a slot."""

VIA_DRILL: float = 0.3
"""Via drill diameter."""

VIA_DIAMETER: float = 0.6
"""Via pad diameter."""

###### DRIVER BOARD ######

DRIVER_BOARD_THICKNESS: float = 1.6
"""Finished thickness of the driver board."""

DRIVER_BOARD_WIDTH: float = 62.4
"""Driver board dimension across the row (Y)."""

DRIVER_BOARD_HEIGHT: float = 40.0
"""Driver board dimension up the row frame Z."""

DRIVER_BOARD_BOTTOM_Z: float = 5.1
"""Row-frame Z of the bottom (J4) edge of the driver board: FOOT_BLOCK_BOARD_CLEARANCE above the foot blocks, so that
the board slides in over them. Beside the compartment the side rails are only as thick as the compartment side walls,
so no rail lies under the board's edges."""

DRIVER_COMPONENT_MARGIN: float = 0.525
"""Gap between the tray's back end and the tallest part on the driver board's component side."""

DRIVER_COMPONENT_HEIGHT: float = 6.025
"""Height of the tallest part envelope above the component face of the driver board."""

DRIVER_STANDOFF: float = 1.5
"""How far the lugs stand proud of the compartment wall: the distance from the driver board's back face to the wall."""

DRIVER_BOARD_BACK_X: float = TRAY_START_X + DRIVER_COMPONENT_MARGIN + DRIVER_COMPONENT_HEIGHT + DRIVER_BOARD_THICKNESS
"""Row-frame X of the driver board's back (non-component) face, which rests on the lugs (8.45)."""

DRIVER_HOLE_INSET: float = 3.5
"""Distance of the driver board's mounting holes from its edges."""

DRIVER_HOLE_FRONT_KEEPOUT_RADIUS: float = 2.5
"""Radius around a driver board mounting hole centre kept free of copper on the front (component) layer (screw head)."""

DRIVER_HOLE_BACK_WALL_CLEARANCE: float = 0.5
"""Distance from the wall of a driver board mounting hole kept free of copper on the back layer."""

DRIVER_EDGE_KEEPOUT: float = 1.5
"""Component keep-out along each side edge of the driver board. The two chain connectors are the exception: their
bodies lie in these strips and reach past the edges, through the connector notches of the tray."""

DRIVER_LINK_PAD_DIAMETER: float = 1.7
"""Diameter of the round copper pad (both layers) of each LED-link plated hole (the J4 holes) on the driver board."""

DRIVER_LINK_HOLE_DRILL: float = 1.0
"""Drill diameter of each LED-link plated hole (the hand-soldered wire enters from the back face)."""

DRIVER_LINK_HOLE_HEIGHT: float = 1.55
"""Height of the centres of the LED-link holes above the driver board's bottom edge."""

DRIVER_POGO_PAD_DIAMETER: float = 2.0
"""Diameter of each round pogo-pin programming pad (J5) on the back of the driver board (the face that rests on the tray)."""

DRIVER_POGO_PAD_PITCH: float = 2.54
"""Pitch of the three pogo-pin programming pads (J5), the pitch of the UPDI header J3."""

DRIVER_TEST_PAD_DIAMETER: float = 1.5
"""Diameter of the round test pads TP1 to TP29 on the back of the driver board (bare copper with a mask opening, no paste)."""

DRIVER_TEST_PAD_MIN_PITCH: float = 2.54
"""Smallest centre distance between two test contacts (the test pads and the J5 pads) on the back of the driver board,
so that a jig with 100-mil pogo pins fits."""

DRIVER_TEST_PAD_HOLE_CLEARANCE: float = 3.5
"""Smallest distance from a test contact centre on the back of the driver board to the centre of a plated component
hole (J1, J2, J3 and J4) or a mounting hole: it leaves room in the jig plate for reliefs around the connector tails, a
fitted J3 header and the J4 wires and joints, and for alignment pins."""

DRIVER_BOARD_DRIVER_REFERENCES: tuple[str, ...] = ("U4", "U5", "U3", "U2")
"""References of the four drivers of the driver board from left to right (they drive L0 P0, L1 P1, L2 P2, L3 P3 in that order)."""

DRIVER_BOARD_DRIVER_X: tuple[float, ...] = (15.6, 26.5, 38.4, 52.4)
"""x of the centre of each driver of ``DRIVER_BOARD_DRIVER_REFERENCES``. The placement and the test points behind each driver
derive from it."""

DRIVER_LINK_KEEPOUT_HEIGHT: float = 4.5
"""Height above the bottom edge kept free of components for the LED-link solder joints."""

I2C_ADDRESS_BASE: int = 0x20
"""I2C address of a driver board with no address jumpers closed."""

###### CHAIN CONNECTORS (DRIVER BOARD TO DRIVER BOARD) ######

CHAIN_PIN_COUNT: int = 6
"""Pins of each of the two right-angle 2.54 mm connectors that join the driver boards of neighbouring rows: a socket
(J1, female) at the left edge of the board and a pin header (J2, male) at the right edge, as seen from the component
side. Both are through-hole parts that sit on the component side and are soldered by hand."""

CHAIN_PIN_PITCH: float = 2.54
"""Pin spacing of the chain connectors."""

CHAIN_PIN_NETS: tuple[str, ...] = ("GND", "VBUS", "SDA", "SCL", "VBUS", "GND")
"""Net of each pin of both chain connectors, from pin 1 (the top pin) to pin 6. Pin k of the pin header of one board
enters pin k of the socket of the next board."""

CHAIN_SUPPLY_NETS: tuple[str, ...] = ("GND", "VBUS")
"""The supply nets among CHAIN_PIN_NETS. Their pins are mirrored about the middle of the connector (GND on the outer
pins, VBUS next to them), so two boards plugged together with one of them turned over swap SDA and SCL but cannot
short the supply."""

CHAIN_CENTER_Y: float = 23.0
"""Driver board y of the middle of the pin rows of both chain connectors."""

CHAIN_HEADER_ROW_X: float = 58.75
"""Driver board x of the row of holes of the pin header (J2); its pins point toward +x, past the right edge. The row is
far enough from the edge that the front 5 V pour passes between the pads and the edge strip: a strip 1.0 mm wide
(60.9 - (58.75 + 0.85 + 0.3), the pour box ending 1.5 mm from the edge and 0.3 mm of pour clearance)."""

CHAIN_SOCKET_ROW_X: float = 6.25
"""Driver board x of the row of holes of the socket (J1); it opens toward -x, past the left edge. It lies 1.65 mm left of
its earlier position (7.9), the same shift as ``CHAIN_HEADER_ROW_X``: the socket moves with the header, so the header of
one row and the socket of the next keep the mating distance between rows. The socket face therefore stands out of the
side face of the tray."""

CHAIN_BODY_HEIGHT: float = 2.54
"""Height of the body of both chain connectors above the component face of the driver board."""

CHAIN_PAD_SIZE: float = 1.7
"""Diameter of the plated pads of the chain connectors (the pads of the stock 2.54 mm footprints)."""

CHAIN_PAD_DRILL: float = 1.0
"""Diameter of the holes of the chain connectors' pads."""

CHAIN_PIN_AXIS_HEIGHT: float = 1.27
"""Height above the component face of the axis of the header pins and of the socket contacts. They are equal, so the
connectors of two boards that lie in one plane meet."""

CHAIN_HEADER_BODY_OFFSET: float = 1.5
"""Distance from the row of holes of the pin header to the near face of its body."""

CHAIN_HEADER_BODY_DEPTH: float = 2.54
"""Size of the body of the pin header along its pins."""

CHAIN_HEADER_PIN_LENGTH: float = 6.0
"""Length of the pins of the pin header beyond the far face of its body (the mating length)."""

CHAIN_HEADER_PIN_WIDTH: float = 0.64
"""Side of the square pins of the pin header."""

CHAIN_SOCKET_BODY_OFFSET: float = 1.52
"""Distance from the row of holes of the socket to the near face of its body."""

CHAIN_SOCKET_BODY_DEPTH: float = 8.51
"""Size of the body of the socket along its contacts, from its near face to its entry face."""

CHAIN_JOINT_LENGTH: float = 2.0
"""Room kept behind the back face of the driver board at each chain connector hole for the pin tail and its solder
joint. KiCad's 3D models put the tails 1.4 mm (pin header) and 1.7 mm (socket) beyond a 1.6 mm board."""

CHAIN_JOINT_RADIUS: float = 1.0
"""Radius of that room around the axis of each hole (the pads are 1.7 in diameter)."""

CHAIN_NOTCH_END_X: float = 7.15
"""Row-frame X where the connector notch through each side wall ends. The notch is open at the tray's back end, so
the driver board slides in with its connectors soldered on."""

CHAIN_NOTCH_BOTTOM_Z: float = 19.8
"""Row-frame Z of the flat bottom of the connector notches."""

CHAIN_NOTCH_TOP_Z: float = 36.4
"""Row-frame Z of the top of the connector notches at CHAIN_NOTCH_END_X; from there the roof rises toward the back end."""

CHAIN_NOTCH_ROOF_ANGLE: float = 45.0
"""Angle from horizontal at which the roof of the connector notches rises toward the tray's back end (toward -X), so
that it prints without support."""

CHAIN_RELIEF_HALF_WIDTH: float = 1.5
"""Half-width across the row of each solder relief: the window through the compartment wall behind the row of holes
of a chain connector."""

CHAIN_RELIEF_END_MARGIN: float = 1.5
"""How far each solder relief reaches above the axis of the top hole and below the axis of the bottom hole of its row."""

###### UPDI HEADER (J3 OF BOTH BOARDS) ######

UPDI_HEADER_PIN_1: tuple[float, float] = (35.0, 35.0)
"""Board (x, y) of the hole of pin 1 (UPDI) of J3, on the driver board and on the controller board. The other holes
follow toward +x as seen from the front. The two boards share the places so that the tail relief of the test jig's spacer
under the driver board's J3 takes the tails of the controller board's header."""

UPDI_HEADER_PIN_COUNT: int = 3
"""Pins of J3: UPDI, ground and 3.3 V."""

UPDI_HEADER_PIN_PITCH: float = 2.54
"""Pin spacing of J3. The controller board's J3 is fitted: a right-angle 2.54 mm pin header of the same make as the
chain's (``CHAIN_HEADER_*``, ``CHAIN_BODY_HEIGHT``, ``CHAIN_PIN_AXIS_HEIGHT``), its pins pointing up past the board's
top edge."""

###### DRIVER COMPARTMENT ######

COMPARTMENT_WALL_THICKNESS: float = 1.6
"""Thickness along X of the wall between the driver compartment and the hollow under the back block."""

DRIVER_COMPARTMENT_HALF_WIDTH: float = 31.7
"""Half-width across the row of the driver compartment (the side walls are thinner there)."""

DRIVER_CEILING_Z: float = 44.95
"""Row-frame Z of the ceiling of the driver compartment where it meets the compartment wall (X 9.95). The ceiling rises at
DRIVER_CEILING_ANGLE from this height to Z 54.6 at the tray's back end, 1.4 below the top of the deck."""

DRIVER_CEILING_ANGLE: float = 45.0
"""Angle from horizontal at which the compartment ceiling rises toward the back (toward -X)."""

DRIVER_LUG_HALF_SIZE: float = 3.2
"""Half the size of a lug around its screw hole, in Y and Z."""

###### CONTROLLER TRAY ######
# The seventh tray. Its back end holds the controller board in a compartment like the driver compartment. It is printed
# in three pieces: the back piece (the compartment and the deck in front of the compartment wall), the middle piece (the
# slanted wall on which the cards lean, the battery bay and the start of the card bin), screwed to the back piece, and the
# front piece (the far end of the card bin), glued to the middle piece.

CONTROLLER_LEAN_ANGLE: float = 30.0
"""Lean from vertical of the cut and keys between the middle and front piece of the controller tray, the largest lean
allowed for its cards, and the lean of the reference stack of ``CONTROLLER_LID_GAP``."""

CONTROLLER_CARD_SEAT_Z: float = 10.0
"""Z at and below which the cut between the middle and front piece is vertical; the card seat of the reference stack."""

CONTROLLER_BODY_BOTTOM_Z: float = 5.6
"""Underside of the back end of the controller tray and the height of its rails (that of the first regular tray)."""

CONTROLLER_SPLIT_THICKNESS: float = 6.0
"""Width of the slot behind the cut of the card bin, which places the cut (the slot width of the first regular tray)."""

CONTROLLER_SPLIT_X: float = (
    FIRST_SLOT_CENTER_X
    + SPLIT_DIVIDER_INDEX * SLOT_PITCH
    - CONTROLLER_SPLIT_THICKNESS / math.cos(math.radians(CONTROLLER_LEAN_ANGLE)) / 2
    - (SLOT_PITCH - CONTROLLER_SPLIT_THICKNESS / math.cos(math.radians(CONTROLLER_LEAN_ANGLE)))
)
"""X of the cut between the middle and front piece of the controller tray at and below its seat (164.464102)."""

CONTROLLER_LID_GAP: float = BOX_INNER_HEIGHT - (
    CONTROLLER_CARD_SEAT_Z
    + CARD_HEIGHT * math.cos(math.radians(CONTROLLER_LEAN_ANGLE))
    + PILE_CARD_COUNT * CARD_THICKNESS * math.sin(math.radians(CONTROLLER_LEAN_ANGLE))
)
"""Gap to the lid of the card leaning in the controller tray (3.291675): that over a pile of ten in the first regular
tray."""

CONTROLLER_DECK_THICKNESS: float = 3.0
"""Thickness of the deck, which covers the chamber in front of the compartment wall."""

CONTROLLER_FLOOR_THICKNESS: float = 2.0
"""Thickness of the floor of the card bin, which lies on the box floor."""

CONTROLLER_FRONT_WALL_THICKNESS: float = 3.4
"""Thickness along X of the front wall of the card bin."""

CONTROLLER_BUTTON_ROW_Y: float = -19.0
"""Row-frame Y of the push button in the deck."""

CONTROLLER_BUTTON_HOLE_DIAMETER: float = 7.2
"""Diameter of the hole through the deck for the bush of a push button."""

CONTROLLER_BUTTON_BODY_DIAMETER: float = 10.0
"""Largest diameter of the body of a push button, under the deck."""

CONTROLLER_BUTTON_BODY_DEPTH: float = 20.0
"""Room for the body and the wires of a push button below the deck."""

CONTROLLER_SENSOR_ROW_Y: float = -8.0
"""Row-frame Y of the light sensor in the deck."""

CONTROLLER_SENSOR_SEAT_DIAMETER: float = 5.4
"""Diameter of the seat in the top of the deck that holds the 5 mm light sensor, above the cone at its bottom."""

CONTROLLER_SENSOR_SEAT_DEPTH: float = 2.2
"""Depth below the top of the deck at which the 5 mm body meets the 45 degree cone of its seat."""

CONTROLLER_SENSOR_LEAD_HOLE_DIAMETER: float = 4.0
"""Diameter of the hole for the sensor leads, from the bottom of the cone of the sensor's seat through the deck."""

CONTROLLER_PROGRAM_RELIEF_DEPTH: float = 1.0
"""Depth of the blind pocket in the compartment face of the panel behind the holes of the controller board's programming
header (J3). With the 1.5 mm between the board and the panel it gives the tails and joints CHAIN_JOINT_LENGTH of room
and 0.5 mm beyond it, and it leaves 0.6 mm of the panel."""

CONTROLLER_PROGRAM_SOCKET_SIZE: tuple[float, float, float] = (2.54, 7.62, 14.0)
"""Housing of the 3-pin female connector (2.54 mm, "dupont") that is pushed down onto J3 to reflash the controller with
the box assembled: across the row of pins (row X), along it (row Y) and its length (row Z)."""

CONTROLLER_PROGRAM_SOCKET_CLEARANCE: float = 0.5
"""Gap on every side between that housing and the opening through the top of the back piece."""

CONTROLLER_SLANT_FOOT_X: float = 52.2
"""X of the line in which the front face of the slanted wall meets the floor of the card bin."""

CONTROLLER_SLANT_WALL_THICKNESS: float = 2.0
"""Thickness of the slanted wall, perpendicular to its faces."""

CONTROLLER_DECK_HOLE_OFFSET: float = 5.8
"""Distance of the axes of the button and the sensor from the front face of the compartment wall."""

CONTROLLER_SEAM_GAP: float = 0.1
"""Modelled gap between the back and the middle piece where they butt: the compartment wall against the side walls
and floor, and the deck underside against the wall tops and the ledge."""

CONTROLLER_LAP_GAP: float = 0.15
"""Gap between the front edge of the deck and the head of the slanted wall (along X), and between each locating
tenon and its side wall."""

CONTROLLER_LAP_LAND: float = 0.8
"""Height of the vertical land at the bottom of the front edge of the deck."""

CONTROLLER_LEDGE_WIDTH: float = 1.5
"""Width along X of the ledge of the slanted wall under the front edge of the deck."""

CONTROLLER_LEDGE_GUSSET_Z: float = 49.5
"""Z at which the gusset under the ledge leaves the back face of the slanted wall."""

CONTROLLER_TENON_Z_SPAN: tuple[float, float] = (30.0, 40.0)
"""Z extent of the two locating tenons on the front face of the compartment wall."""

CONTROLLER_TENON_LENGTH: float = 3.0
"""How far a tenon stands out of the compartment wall (X); its upper end is cut back at 45 degrees over the same length."""

CONTROLLER_TENON_WIDTH: float = 1.5
"""Width along Y of a tenon."""

CONTROLLER_JOINT_SCREW_Y: float = 28.4
"""Distance from the centreline of the two screws that join the back and the middle piece."""

CONTROLLER_JOINT_SCREW_Z: float = 50.0
"""Row-frame Z of the two joint screws."""

CONTROLLER_JOINT_COUNTERBORE_DIAMETER: float = 4.4
"""Diameter of the room kept free for the head of a joint screw and the screwdriver; also the diameter of the head
recess of a lower joint screw."""

CONTROLLER_JOINT_BOSS_LENGTH: float = 4.0
"""Length along X of an insert boss of the joint."""

CONTROLLER_JOINT_BOSS_WALL: float = 1.4
"""Wall of a joint boss beside its insert hole, toward the centreline."""

CONTROLLER_JOINT_BOSS_FLOOR: float = 1.6
"""Wall of a joint boss below its insert hole."""

CONTROLLER_LOWER_JOINT_SCREW_Y: float = 22.0
"""Distance from the centreline of the two screws from below that join the back and the middle piece."""

CONTROLLER_LOWER_JOINT_SCREW_OFFSET: float = 3.65
"""How far in front of the panel the axes of the lower joint screws are."""

CONTROLLER_LOWER_JOINT_LUG_HALF_WIDTH: float = 3.2
"""Half the width along Y of a lug of the back piece that takes the insert of a lower joint screw."""

CONTROLLER_LOWER_JOINT_LUG_LENGTH: float = 6.65
"""Length along X of such a lug in front of the panel."""

CONTROLLER_LOWER_JOINT_LUG_TIP_HEIGHT: float = 4.7
"""Height of such a lug at its free end; from there its top rises at 45 degrees to the panel."""

CONTROLLER_LOWER_JOINT_PAD_TOP_Z: float = 3.2
"""Row-frame Z of the top of the pad of the middle piece under such a lug."""

CONTROLLER_LOWER_JOINT_HEAD_RECESS_DEPTH: float = 1.8
"""Depth of the recess in the underside of the middle piece for the head of a lower joint screw."""

CONTROLLER_INLET_X: tuple[float, ...] = (13.6, 16.6, 19.6)
"""X of the back edge of each air inlet slot in the +Y side wall."""

CONTROLLER_INLET_WIDTH: float = 1.6
"""Width along X of an inlet slot."""

CONTROLLER_INLET_Z_SPAN: tuple[float, float] = (8.0, 26.0)
"""Z extent of the straight part of an inlet slot; a 45 degree point of half its width closes it."""

CONTROLLER_GRILLE_SLIT_WIDTH: float = 1.2
"""Width along X of a slit of the grille at the surfaces of the deck."""

CONTROLLER_GRILLE_PITCH: float = 2.4
"""Distance along X from slit to slit."""

CONTROLLER_GRILLE_SHIFT: float = 1.5
"""How far a slit moves toward +X from the top of the deck to its underside."""

CONTROLLER_GRILLE_SEGMENT_LENGTH: float = 12.0
"""Length along Y of a slit between two cross ribs."""

CONTROLLER_GRILLE_CROSS_RIB: float = 1.6
"""Width along Y of a cross rib."""

CONTROLLER_GRILLE_EDGE_MARGIN: float = 2.0
"""Solid margin of the deck along the compartment wall and along its front edge."""

CONTROLLER_GRILLE_SIDE_LIMIT: float = 28.0
"""Largest distance of a slit from the centreline."""

CONTROLLER_GRILLE_MIN_SLIT_LENGTH: float = 3.0
"""A clipped slit shorter than this is left out."""

CONTROLLER_BUTTON_ZONE_RADIUS: float = 9.0
"""Radius of the solid zone of the deck round the axis of the button."""

CONTROLLER_SENSOR_ZONE_RADIUS: float = 5.5
"""Radius of the solid zone of the deck round the axis of the sensor."""

CONTROLLER_USB_FRAME: float = 2.0
"""Solid frame of the deck round the USB opening."""

CONTROLLER_GRILLE_PART_MARGIN: float = 1.0
"""Solid margin round the plan outline of the PowerBoost with its bosses, and of the joint bosses."""

###### CONTROLLER BATTERY BAY ######
# The battery is a pack in one obround sleeve (37.2 x 18.9 in section, 66 long) with an insulating insert in each open
# end; its two wires lie across the insert of one end. It lies crosswise (along Y), leaning at the angle of the slanted
# wall behind which it stands, in a bay through both side walls. It slides in along Y through the +Y side wall, and the
# lip of a flat tongue in the floor holds that end.

CONTROLLER_BATTERY_LENGTH: float = 66.0
"""Length of the battery pack (along Y in the tray), without its lead."""

CONTROLLER_BATTERY_LENGTH_WITH_LEAD: float = 67.5
"""Length of the battery pack with the two wires that lie across the insulating insert of one end (the +Y end): the
difference from CONTROLLER_BATTERY_LENGTH is the diameter of one wire."""

CONTROLLER_BATTERY_HEIGHT: float = 37.2
"""Long side of the obround section of the pack's sleeve: its height, along the slant in the tray."""

CONTROLLER_BATTERY_THICKNESS: float = 18.9
"""Short side of the obround section of the pack's sleeve, which is the diameter of its round edges."""

CONTROLLER_BATTERY_BOTTOM_Z: float = 3.01
"""Row-frame Z of the lowest line of the pack."""

CONTROLLER_BATTERY_END_MARGIN: float = 0.1
"""Distance of the -Y end of the battery inside the -Y face of the tray, which faces the next tray."""

CONTROLLER_BAY_CLEARANCE: float = 0.35
"""Clearance round the pack in the holes of the two side walls and at the slanted wall."""

CONTROLLER_BAY_ROOF_WIDTH: float = 8.0
"""Width along X of the flat top of the bay (a printed bridge)."""

CONTROLLER_BAY_CHANNEL_WIDTH: float = 9.2
"""Width along X of the channel in which the tongue lies, cut through the floor, the cradle and the +Y wall below the
battery bay."""

CONTROLLER_TONGUE_WIDTH: float = 8.0
"""Width along X of the retaining tongue."""

CONTROLLER_TONGUE_THICKNESS: float = 2.2
"""Thickness along Z of the retaining tongue."""

CONTROLLER_TONGUE_ROOT_Y: float = -11.0
"""Row-frame Y of the fixed end of the tongue; it reaches from there toward +Y."""

CONTROLLER_LIP_GAP: float = 0.5
"""Distance from the +Y end of the battery to the lip of the tongue."""

CONTROLLER_LIP_LENGTH: float = 1.0
"""Length along Y of the lip, which is also the depth of its flat top. Both its faces are upright: it has no lead-in, so
the tongue is held down while the pack goes in."""

CONTROLLER_LIP_TOP_Z: float = 6.01
"""Row-frame Z of the top of the lip."""

CONTROLLER_RELEASE_MARGIN: float = 0.3
"""How far below the lowest line of the pack the top of the lip is bent to free the pack."""

CONTROLLER_SCOOP_WIDTH: float = 11.0
"""Width along X of the room cut from the cradle and the +Y wall beside the tip of the tongue, for a finger nail."""

CONTROLLER_SCOOP_LENGTH: float = 3.0
"""Length along Y of that room, inward from the face."""

CONTROLLER_PLUG_SIZE: tuple[float, float, float] = (8.0, 8.0, 6.0)
"""Envelope of the battery plug mated with the PowerBoost's socket (along Y, along Z, along X)."""

CONTROLLER_BAY_SKIN_THICKNESS: float = 0.6
"""Wall left on the -Y face of the tray, which closes the battery bay there."""

CONTROLLER_CRADLE_HALF_WIDTH: float = 8.0
"""Half the width along X of the cradle behind the axis of the pack's lower round edge."""

CONTROLLER_LEAD_NOTCH_WIDTH: float = 5.7
"""Width of the lead notch in the +Y side wall, along the flat of the pack."""

CONTROLLER_LEAD_NOTCH_DEPTH: float = 2.2
"""Depth of the lead notch, perpendicular to the flat of the pack."""

CONTROLLER_BATTERY_LEAD_FREE_LENGTH: float = 100.0
"""Assumed length of the battery lead from the edge of the pack to its plug (not measured)."""

CONTROLLER_BATTERY_WIRE_PAIR_WIDTH: float = 3.0
"""Assumed width of the two wires of the lead side by side (not measured)."""

###### CONTROLLER POWERBOOST ######
# The Adafruit PowerBoost 1000C stands upright in front of the compartment wall, under the deck, its micro-B connector up and its components toward
# +X. Its frame: x along its length from the edge with the connector, y across its width. The USB-A socket is not fitted.

POWERBOOST_LENGTH: float = 36.07
"""Length of the PowerBoost board (vertical in the tray)."""

POWERBOOST_WIDTH: float = 22.86
"""Width of the PowerBoost board (along Y in the tray)."""

POWERBOOST_THICKNESS: float = 1.6
"""Thickness of the PowerBoost board."""

POWERBOOST_HOLE_DIAMETER: float = 2.5
"""Diameter of the two mounting holes of the PowerBoost."""

POWERBOOST_HOLES: tuple[tuple[float, float], ...] = ((2.54, 2.54), (2.54, 20.32))
"""Board (x, y) of the two mounting holes."""

POWERBOOST_SHIELD_HOLES: tuple[tuple[float, float], ...] = ((33.909, 5.1775), (33.909, 18.3175))
"""Board (x, y) of the two shield leg holes of the USB-A footprint, which hold the lower end of the board with screws:
plated, 2.9 mm pads, on no net. From Adafruit's Eagle board file of the PowerBoost 1000C Rev B."""

POWERBOOST_SHIELD_HOLE_DIAMETER: float = 2.3
"""Drill of the two shield leg holes, which an M2 screw passes. From Adafruit's Eagle board file of the PowerBoost 1000C
Rev B."""

POWERBOOST_USB_A_PIN_PADS: tuple[tuple[float, float], ...] = (
    (31.199, 8.2475),
    (31.199, 10.7475),
    (31.199, 12.7475),
    (31.199, 15.2475),
)
"""Board (x, y) of the four pin holes of the USB-A footprint (5V, D-, D+, GND), whose solder joints may stand out of the
back face beside the lower screws. From Adafruit's Eagle board file of the PowerBoost 1000C Rev B."""

POWERBOOST_TERMINAL_PADS: tuple[tuple[float, float], ...] = ((33.909, 10.0475), (33.909, 13.5475))
"""Board (x, y) of the two pads of the terminal block footprint (5V, GND), between the two shield leg holes. From
Adafruit's Eagle board file of the PowerBoost 1000C Rev B."""

POWERBOOST_HEADER_PADS: tuple[tuple[float, float], ...] = tuple((12.827 + 2.54 * index, 1.27) for index in range(8))
"""Board (x, y) of the eight pads of the header along the edge at y = 0 (pin 7 GND, pin 8 5V are the last two). From
Adafruit's Eagle board file of the PowerBoost 1000C Rev B."""

POWERBOOST_BACK_JOINT_RADIUS: float = 1.1
"""Room round the axis of a through-hole pad for its solder joint and wire on the back face of the PowerBoost. The pad
positions it is used with are from Adafruit's Eagle board file of the PowerBoost 1000C Rev B."""

POWERBOOST_BACK_JOINT_LENGTH: float = 2.0
"""How far such a solder joint stands out of the back face of the PowerBoost, taken as for the joints of the other
boards."""

POWERBOOST_USB_CENTER_Y: float = 11.43
"""Board y of the middle of the micro-B connector, which is flush with the edge at x = 0."""

POWERBOOST_USB_SIZE: tuple[float, float, float] = (5.6, 7.5, 3.0)
"""Micro-B shell: length along board x, width along board y, height above the board."""

POWERBOOST_JST_CENTER: tuple[float, float] = (10.67, 19.3)
"""Board (x, y) of the battery socket (JST-PH), which opens toward the edge at y = POWERBOOST_WIDTH."""

POWERBOOST_JST_SIZE: tuple[float, float, float] = (8.0, 7.6, 6.0)
"""Battery socket: size along board x and y, and height; it is cut off at the board edge."""

POWERBOOST_INDUCTOR_CENTER: tuple[float, float] = (24.4, 15.9)
"""Board (x, y) of the inductor."""

POWERBOOST_INDUCTOR_SIZE: tuple[float, float, float] = (5.0, 5.0, 4.5)
"""Inductor: size along board x and y, and height."""

POWERBOOST_PARTS_AREA: tuple[tuple[float, float], tuple[float, float]] = ((5.6, 30.0), (3.0, 19.0))
"""Board x span and y span of the block that stands for all other parts. It ends at x = 30: the USB-A socket and the
terminal block are not fitted, so nothing on the component face stands beyond x = 29.45 inside this y span, and the heads
of the two lower screws lie there."""

POWERBOOST_PARTS_HEIGHT: float = 3.0
"""Height of that block."""

CONTROLLER_POWERBOOST_ROW_Y: float = 6.5
"""Row-frame Y of the middle of the PowerBoost."""

CONTROLLER_POWERBOOST_TOP_Z: float = 50.1
"""Row-frame Z of the edge of the PowerBoost with the micro-B connector."""

CONTROLLER_POWERBOOST_STANDOFF: float = 3.2
"""Height of the two bosses and the two lugs of the PowerBoost in front of the compartment wall: room for solder tails,
and the depth of the insert holes, which therefore end at the face of the wall and leave the compartment wall whole."""

CONTROLLER_BOSS_HALF_SIZE: float = 3.2
"""Half the size in Y and Z of a boss of the PowerBoost round its hole."""

CONTROLLER_POWERBOOST_LUG_HALF_SIZE: float = 2.95
"""Half the width in Y of a PowerBoost lug, and how far it reaches below the axis of its hole: 1.5 mm of wall
beside and below the insert hole."""

CONTROLLER_POWERBOOST_LUG_TOP_HEIGHT: float = 2.8
"""Height of the flat ridge of a PowerBoost lug above the axis of its hole. Its two shoulders fall from the ridge to its sides
at 45 degrees, away from the solder joints of the pads beside it."""

CONTROLLER_POWERBOOST_LUG_RIDGE_HALF_WIDTH: float = 0.8
"""Half the width in Y of that ridge, and of the 45 degree gusset over it."""

CONTROLLER_USB_PLUG_SHEATH_SIZE: tuple[float, float] = (5.8, 10.1)
"""Size (along X, along Y) of the plastic sheath of the micro-B plug, measured on the reference cable: a rectangle with
two semicircular ends."""

CONTROLLER_USB_PLUG_MARGIN: float = 0.5
"""Room round the sheath of the USB plug on each side in the opening of the deck."""

###### 3D PRINTING ######

PRINT_LAYER_HEIGHT: float = 0.2
"""Layer height the tray dimensions are tuned for."""

PRINTER_BUILD_VOLUME: tuple[float, float, float] = (256.0, 256.0, 256.0)
"""Bambu Lab X1C build volume."""

PRINT_PART_SPACING: float = 10.0
"""Gap kept between two pieces placed side by side on the print plate."""

###### PCB DESIGN RULES (JLCPCB 2-LAYER, WITH MARGIN) ######

MIN_TRACE_WIDTH: float = 0.2
"""Narrowest trace allowed on either board."""

MIN_COPPER_CLEARANCE: float = 0.2
"""Smallest gap allowed between copper on different nets."""

MIN_COPPER_TO_EDGE: float = 0.3
"""Smallest gap between copper and the board outline."""

SIGNAL_TRACE_WIDTH: float = 0.25
"""Default trace width for logic signals on the driver board."""

POWER_TRACE_WIDTH: float = 0.4
"""Trace width of the Power net class (GND, VBUS, VM, +3V3) on the driver board."""

DRIVE_TRACE_WIDTH: float = 0.3
"""Trace width of the Drive net class (the eight LED lines L0..L3 and P0..P3) on the driver board."""

DRIVER_BOARD_CLEARANCE: float = 0.15
"""Copper clearance used on the driver board (JLCPCB's two-layer minimum is 0.127)."""

###### MECHANICAL FIT-CHECK MODEL ######

LED_BODY_LENGTH: float = 1.6
"""Placeholder LED body size along its long axis (along y on the board)."""

LED_BODY_WIDTH: float = 0.8
"""Placeholder LED body size across its long axis (along x on the board)."""

RESISTOR_BODY_LENGTH: float = 1.6
"""Placeholder resistor body size along its long axis (along y on the board)."""

RESISTOR_BODY_WIDTH: float = 0.8
"""Placeholder resistor body size across its long axis (along x on the board)."""

RESISTOR_BODY_HEIGHT: float = 0.45
"""Placeholder resistor body height above the board."""

EMPTY_ROW_SLOTS: tuple[int, ...] = (3, 4, 17)
"""Row slot numbers left without cards so the lit floor is visible in renders."""

BOX_FLOOR_THICKNESS: float = 2.0
"""Thickness of the modelled box floor, below row Z = 0."""

BOX_WALL_THICKNESS: float = 2.0
"""Thickness of the modelled box end walls, outside X = 0 and X = BOX_INNER_LENGTH."""

BOX_LID_THICKNESS: float = 2.0
"""Thickness of the modelled lid plate, starting at Z = BOX_INNER_HEIGHT."""

PCB_BODY_MATCH_MARGIN: float = 0.3
"""How far outside a part's fabrication box the exported board STL is searched for its body."""

PCB_BODY_MATCH_HEIGHT_FRACTION: float = 0.5
"""Fraction of a part's placement body height that the exported board STL must reach above the board."""

DETAILED_BOARD_COPPER_MARGIN: float = 0.2
"""Faces of an exported board STL closer than this to the board surface count as board or copper, not components."""

PETG_DENSITY_G_PER_CM3: float = 1.27
"""Density used to estimate printed part mass."""

INTERFERENCE_TOLERANCE_MM3: float = 1e-3
"""Largest overlap volume still treated as zero in fit checks."""

TOUCHING_OVERLAP_TOLERANCE_MM3: float = 0.01
"""Largest overlap volume still treated as zero between bodies that touch on sloped faces: a divider sheet on the rear
wall of its groove and on its seat, and the walls of the column under a face printed on support. The rounding of the
meshes gives up to 0.005; a real interference of 0.01 mm over the 150 mm^2 of one groove face is 1.5 mm^3."""

EXPECTATION_TOLERANCE_MM: float = 1e-3
"""Largest difference between a measured clearance and the value the design expects."""

MAX_GAP_SEARCH_LENGTH: float = 100.0
"""Search length of every minimum-gap measurement in the fit checks. A measurement that reaches it is an error: it
means the solids are farther apart than anything the design measures (the largest true value is about 20 mm)."""

MIN_COMPONENT_MARGIN: float = 0.5
"""Smallest clearance between an LED or resistor and the wall of its cavity: body or pad in the layout, body in the
as-built check of the PCB placement data and in the check on the exported tray. Also the smallest clearance between the
top of an LED or resistor and the roof of its cavity."""

SEAM_LINK_LENGTH: float = 3.0
"""Length along X of each solder link between the facing back-end and front-end pads of the two LED boards (on their back faces)."""

SEAM_LINK_WIDTH: float = 0.8
"""Width along Y of each seam solder link."""

SEAM_LINK_HEIGHT: float = 0.9
"""Height of each seam solder link below the back face of the LED boards."""

CARD_STACK_CLEARANCE: float = 0.02
"""Distance a drawn card stack is kept from the face and the seat ramp it rests on, so that the
single-precision meshes of surfaces that touch on a slope do not report rounding as interference."""

PAD_MODEL_THICKNESS: float = 0.05
"""Height of the solder pads in the fit-check model (copper plus mask opening, for display)."""

DRIVER_WIRE_DIAMETER: float = 0.8
"""Diameter of each of the eight hand-made wires between J4 on the driver board and the back-end pads of LED board A."""

DRIVER_WIRE_EXIT_LENGTH: float = 1.5
"""How far a driver link wire runs straight beyond the hollow side of the compartment wall before it slopes down."""

DRIVER_WIRE_SLOPE_LENGTH: float = 4.0
"""Length along X of the slope with which a driver link wire descends from the window height to the run height."""

DRIVER_WIRE_CUT_ALLOWANCE: float = 6.0
"""Length added to the run of a driver link wire when it is cut: the stripped ends and slack for handling. The notes
of the boards give the run (from the layout) and the length to cut (run plus this allowance)."""

CUTTER_EPSILON: float = 0.01
"""Distance a cutter in the OpenSCAD model overshoots a surface that opens into air."""

CUT_REGION_MARGIN: float = 20.0
"""How far the region behind the cut surface extends beyond the tray in the OpenSCAD model."""

ROUND_FACETS: int = 48
"""Facets used by OpenSCAD for the round insert holes and screws."""

PROFILE_CONVEXITY: int = 60
"""Convexity given to the profile extrusions in OpenSCAD. It only affects the preview (F5), not the render or the STL."""

CUT_REGION_CONVEXITY: int = 6
"""Convexity given to the extrusions of the cut region in OpenSCAD. It only affects the preview, not the render."""

OPENSCAD_ENV_VAR: str = "OPENSCAD"
"""Environment variable that overrides the location of the OpenSCAD console executable."""

OPENSCAD_DEFAULT_PATH: str = r"C:\Program Files\OpenSCAD\openscad.com"
"""Where OpenSCAD is looked for when the environment variable is not set (it is then also looked for on PATH)."""

###### PCB GENERATION ######

KICAD_INSTALL_DIR_ENV: str = "KICAD_INSTALL_DIR"
"""Environment variable that overrides the KiCad installation directory."""

KICAD_DEFAULT_INSTALL_DIR: str = r"C:\Program Files\KiCad\10.0"
"""Where KiCad 10 is looked for when the environment variable is not set."""

KICAD_TOOL_TIMEOUT_SECONDS: float = 900.0
"""Longest a single kicad-cli or worker invocation may run."""

PCB_LIBRARY_NAME: str = "lit_card_tray"
"""Nickname of the project symbol and footprint libraries shared by every board."""

PCB_PAGE_ORIGIN: tuple[float, float] = (100.0, 100.0)
"""KiCad page position of the board frame origin; a board frame point (x, y) is at page (100 + x, 100 - y)."""

PCB_COPPER_THICKNESS: float = 0.035
"""Finished copper thickness (1 oz is 0.035 mm), written into the design rules."""

PCB_MIN_DRILL: float = 0.3
"""Smallest drill JLCPCB accepts for plated holes without a surcharge."""

PCB_MIN_HOLE_SPACING: float = 0.25
"""Smallest edge-to-edge gap between two drills."""

PCB_SILK_MIN_TEXT_HEIGHT: float = 1.0
"""Smallest silkscreen character height that stays legible."""

PCB_SILK_MIN_STROKE: float = 0.15
"""Smallest silkscreen stroke width JLCPCB prints reliably."""

PCB_SILK_TEXT_HEIGHT: float = 1.2
"""Default silkscreen character height."""

PCB_SILK_STROKE: float = 0.18
"""Default silkscreen stroke width."""

PCB_OUTLINE_WIDTH: float = 0.1
"""Line width of the board outline on Edge.Cuts."""

PCB_SILK_PAD_CLEARANCE: float = 0.2
"""Smallest gap between silkscreen and any pad."""

PCB_GEOMETRY_TOLERANCE: float = 1e-3
"""Distance below which two lengths are the same in the geometry checks of the boards (positions, keep-out radii)."""

PCB_KEEPOUT_CORNER_SLACK: float = 0.05
"""How much larger than the keep-out radius the corners of the polygon of a round keep-out may reach."""

PCB_HOLE_TEXT_MARGIN: float = 0.3
"""Distance kept between the wall of a mounting hole and any silkscreen text."""

PCB_HEAD_PART_MARGIN: float = 0.5
"""Distance kept between the disc of a screw head and the body (fabrication box, courtyard, pads) of any part on the
face of the heads."""

PCB_MIN_ANNULAR_RING: float = 0.13
"""Smallest copper ring around a plated hole (JLCPCB limit 0.13 mm; the 0.3/0.6 via leaves 0.15)."""

LED_BOARD_MASK_COLOR: str = "White"
"""Solder mask colour of the LED board; the mask faces the openings under the divider sheets."""

LED_BOARD_SILK_COLOR: str = "Black"
"""Silkscreen colour of the LED board."""

LED_BOARD_LED_VALUE: str = "WHITE"
"""Value text of the LEDs."""

LED_BOARD_LED_LCSC: str = "C2290"
"""LCSC part number of the white 0603 LED: KENTO KT-0603W, JLCPCB Basic library (confirmed)."""

LED_BOARD_RESISTOR_LCSC: str = "C22775"
"""LCSC part number of the 100 ohm 1% 0603 resistor: UniRoyal 0603WAF1000T5E, JLCPCB Basic library (confirmed)."""

LED_BOARD_RESISTOR_VALUE: str = "100R"
"""Resistance printed in the LED board BOM."""

PCB_OUTPUT_ROOT: str = "pcb"
"""Directory (relative to the project root) that holds generated PCB outputs."""

DRIVER_BOARD_CORNER_RADIUS: float = 0.5
"""Corner radius of the driver board outline."""

DRIVER_BOARD_MASK_COLOR: str = "Green"
"""Solder mask colour of the driver board."""

DRIVER_BOARD_SILK_COLOR: str = "White"
"""Silkscreen colour of the driver board."""

DRIVER_POUR_CLEARANCE: float = 0.3
"""Clearance between the ground pours and other nets."""

DRIVER_POUR_MIN_WIDTH: float = 0.25
"""Narrowest copper the ground pours may leave."""

DRIVER_POUR_THERMAL_GAP: float = 0.3
"""Gap of the thermal reliefs on ground pads."""

DRIVER_POUR_SPOKE_WIDTH: float = 0.4
"""Spoke width of the thermal reliefs on ground pads."""

DRIVER_LINK_TRACK_MIN_HEIGHT: float = 1.0
"""Lowest a track may run above the bottom edge of the driver board (it is hand-soldered to the LED board there)."""

DRIVER_FRONT_HEIGHT_LIMIT: float = 6.0
"""Tallest a part on the component side of the driver board may be (the component face is at X 6.85: 6.55 from the
tray's back end and 6.85 from the box wall). It admits 5.4 mm SMD electrolytic capacitors (4x5.4, 5x5.4, 6.3x5.4) with
their tolerance."""

DRIVER_ROUTE_HASH_LENGTH: int = 16
"""Hex digits of the input hash stored with the routed copper."""


###### PCB ROUTER ######

ROUTER_GRID_PITCH: float = 0.05
"""Cell size of the router's search grid in millimetres (0.8 mm and 0.65 mm pin pitches are multiples of 0.05)."""

ROUTER_STEP_ORTHOGONAL_COST: int = 10
"""Cost of one orthogonal grid step on the front layer (integer units; one cell is 10)."""

ROUTER_STEP_DIAGONAL_COST: int = 14
"""Cost of one diagonal grid step on the front layer."""

ROUTER_BEND_COST: int = 25
"""Cost of a 45 degree change of direction."""

ROUTER_VIA_COST: int = 800
"""Cost of a layer change of a routed net (expensive: about 7.5 mm of track)."""

ROUTER_BACK_PLANE_COST: int = 10
"""Extra cost per cell of back-layer travel of a routed net inside the plane rectangle, so that the plane stays whole."""

ROUTER_HEURISTIC_PERCENT: int = 200
"""Weight of the search heuristic in percent (above 100 trades path optimality for speed)."""

ROUTER_SOFT_COST: int = 120
"""Extra cost per cell of passing through routed copper of another net when looking for the nets to rip up."""

ROUTER_FREE_VIA_COST: int = 250
"""Cost of a layer change of a net that may use the back layer freely (no back-layer penalty)."""

ROUTER_PLANE_VIA_COST: int = 240
"""Cost of a new plane-net via during fan-out (a shared existing via is free)."""

ROUTER_POUR_GOAL_MARGIN: float = 1.5
"""A track that joins an island to the pour ends at least this far inside a piece of the pour (when the piece is wide enough), so that tracks routed later along the edge of the piece do not cut the end off again."""

ROUTER_PAD_PULL_COST: int = 2
"""Cost per cell of the distance between a track end inside a pad and the pad's connection point."""

ROUTER_HUG_DISTANCE: float = 0.1
"""Width of the ring around foreign copper (beyond the clearance) in which tracks are discouraged."""

ROUTER_HUG_COST: int = 6
"""Extra cost per cell inside that ring."""

ROUTER_ESCAPE_COST: int = 30
"""Extra cost per cell inside the escape corridor of a foreign pad (used for plane-net fan-out)."""

ROUTER_ESCAPE_RADIUS: float = 1.2
"""Radius of the escape zone kept free around foreign pads by plane-net fan-out."""

ROUTER_SAFETY_MARGIN: float = 0.01
"""Extra distance added to every clearance on the grid, covering diagonal steps between cell centres."""

ROUTER_MIN_DRILL_GAP: float = 0.25
"""Smallest edge-to-edge distance between two drills."""

ROUTER_FINE_PITCH_MAX_WIDTH: float = 0.7
"""Pads narrower than this and at least ROUTER_FINE_PITCH_MIN_ASPECT times longer leave along their long axis."""

ROUTER_FINE_PITCH_MIN_ASPECT: float = 2.0
"""Minimum length-to-width ratio of a pad that tracks must leave along its long axis."""

ROUTER_LEAD_LENGTH: float = 0.35
"""Length of the straight lead beyond the end of a fine-pitch pad."""

ROUTER_WINDOW_MARGIN: float = 8.0
"""Margin around the bounding box of a connection searched first (a full-board search follows)."""

ROUTER_MAX_EXPANSIONS: int = 200000
"""Search effort limit of one connection."""

ROUTER_REPAIR_EXPANSIONS: int = 700000
"""Search effort limit of one connection while failed nets are repaired (few searches, so a deeper one is affordable)."""

ROUTER_PASSES: int = 8
"""Number of complete routing passes with a changed net order."""

ROUTER_MAX_RIPUP: int = 10
"""Largest number of nets removed to make room for one failed net."""

ROUTER_MAX_DISPLACEMENTS: int = 3
"""Largest number of times one net may be removed to make room for another during the repair."""

ROUTER_REPAIR_STEPS: int = 12
"""Largest number of displacement steps of the repair."""

ROUTER_POUR_ATTEMPTS: int = 12
"""Largest number of pour islands of a plane net the router joins to the main pour."""

ROUTER_ROUNDRECT_RATIO: float = 0.25
"""Corner radius of a rounded-rectangle pad relative to its short side (KiCad default)."""

ROUTER_ARC_SEGMENTS: int = 8
"""Segments per quarter circle when pads are turned into polygons."""

ROUTER_CHECK_TOLERANCE: float = 1.0e-6
"""Rounding allowance of the independent checker."""

###### TEST JIG ######
# The jig frame: origin at the lower-left corner of the jig PCB, x to the right, y up, z up from the top face of the jig
# PCB. The driver board under test lies back-down on the pogo pins with its front frame parallel to the jig frame.

TEST_JIG_BOARD_NAME: str = "test_jig"
"""Folder and file stem of the jig PCB under ``pcb/``."""

TEST_JIG_BOARD_WIDTH: float = 100.0
"""Extent of the jig PCB along x (JLCPCB's cheapest size class ends at 100 x 100 mm)."""

TEST_JIG_BOARD_HEIGHT: float = 100.0
"""Extent of the jig PCB along y."""

TEST_JIG_DUT_X: float = 4.0
"""Jig-frame x of the lower-left corner of the board under test. Equal to TEST_JIG_SPACER_WALL, so the spacer's left face
lies on the jig PCB's left edge."""

TEST_JIG_DUT_Y: float = 0.0
"""Jig-frame y of the lower-left corner of the board under test: its J4 edge lies on the jig PCB's bottom edge, so wires
in J4 leave the jig sideways."""

TEST_JIG_SPACER_WALL: float = 4.0
"""Distance from an edge of the board under test to the spacer's outer face on the left, right and top (the pocket
clearance included). The spacer has no wall along the J4 edge."""

TEST_JIG_FLOOR_HEIGHT: float = 6.0
"""Height of the spacer's pocket floor above the jig PCB, where the back face of the board under test rests. The pins
stand POGO_FREE_HEIGHT above the jig PCB, so a screwed-down board compresses them by the difference. The pin dimensions
come from a seller's drawing: measure a pin before printing the spacer and set this to the measured height from the
underside of the flange to the plunger tip, minus 1.0."""

TEST_JIG_POCKET_DEPTH: float = 1.0
"""Depth of the pocket that locates the board under test. Less than DRIVER_BOARD_THICKNESS, so the chain connector bodies
that overhang the board's left and right edges pass over the rim."""

TEST_JIG_POCKET_CLEARANCE: float = 0.3
"""Gap between each edge of the board under test and the pocket wall."""

TEST_JIG_GUIDE_HOLE_DIAMETER: float = 1.8
"""Diameter of the spacer holes that keep the pogo pins upright (pin barrel 1.5)."""

TEST_JIG_COUNTERBORE_DIAMETER: float = 2.4
"""Diameter of the recess in the underside of the spacer around each pin, for its flange and solder fillet."""

TEST_JIG_COUNTERBORE_DEPTH: float = 1.2
"""Depth of the flange recess from the underside of the spacer."""

TEST_JIG_TAIL_RELIEF_MARGIN: float = 1.5
"""Distance from the centre of each outer hole of J1, J2 or J3 to the edge of the relief cut under their tails."""

TEST_JIG_TAIL_RELIEF_DEPTH: float = 4.0
"""Depth below the pocket floor of the reliefs under the tails of J1, J2 and J3 (trimmed tails stand at most 2.0 out of
the back face; an untrimmed header on J3 about 3)."""

TEST_JIG_JUMPER_RELIEF_MARGIN: float = 0.0
"""Growth of the fabrication box of each back-side solder jumper (SJ1 to SJ4) to give its relief. None is needed: the
box already reaches 0.5 mm beyond the pads, and a larger relief would thin the wall beside the ADDR pins below
TEST_JIG_MIN_WALL."""

TEST_JIG_JUMPER_RELIEF_DEPTH: float = 0.8
"""Depth below the pocket floor of the reliefs under the solder jumpers (room for a solder blob)."""

TEST_JIG_LINK_RELIEF_MARGIN: float = 2.0
"""Distance from the centre of the first and the last J4 hole to the ends of the wire slot."""

TEST_JIG_LINK_RELIEF_HEIGHT: float = DRIVER_LINK_KEEPOUT_HEIGHT
"""Extent of the wire slot from the J4 edge of the board under test. The slot runs through the full height of the spacer
and out through its front face."""

TEST_JIG_EDGE_OVERRUN: float = 1.0
"""Distance by which cuts that open to the spacer's front face run past it (so that no skin is left)."""

TEST_JIG_CENTRAL_INSERTS: tuple[tuple[float, float], ...] = ((24.0, 26.0), (38.0, 26.0))
"""Front-frame positions (on the board under test) of the two extra inserts that hold the middle of the jig PCB against
the spacer; they are pressed in from the underside, in the area free of contacts and reliefs."""

TEST_JIG_CORNER_INSERTS: tuple[tuple[float, float], ...] = ((2.8, 3.5), (67.6, 3.5), (2.8, 40.5), (67.6, 40.5))
"""Jig-frame positions of the four corner inserts in the underside of the spacer, which hold it to the jig PCB. They are
separate from the holes at the mounting holes of the board under test, whose inserts are pressed in from the pocket side."""

TEST_JIG_INSERT_HOLE_DEPTH: float = INSERT_LENGTH + 0.5
"""Depth of every insert hole (all are blind): the insert length and room for the displaced plastic."""

TEST_JIG_HOLE_FRONT_KEEPOUT_RADIUS: float = 2.0
"""Copper keep-out radius around each screw hole of the jig PCB on its top face (under the spacer)."""

TEST_JIG_HOLE_BACK_KEEPOUT_RADIUS: float = SCREW_HEAD_DIAMETER / 2 + 0.5
"""Copper keep-out radius around each screw hole of the jig PCB on its underside, where the screw heads are."""

TEST_JIG_MIN_WALL: float = 0.7
"""Thinnest printed wall the spacer checks accept between two holes or a hole and a cut."""

POGO_FREE_HEIGHT: float = 7.0
"""Height of an uncompressed pogo pin from the underside of its flange (on the jig PCB) to the plunger tip. The pin is a
generic part without a maker's part number (9.0 mm overall); every POGO_ dimension is from the seller's drawing."""

POGO_EXPOSED_LENGTH: float = 2.0
"""Length of the plunger that stands out of the barrel of an uncompressed pin."""

POGO_STROKE: float = POGO_EXPOSED_LENGTH
"""Upper bound of the plunger travel. The seller states neither the stroke nor the spring force; the plunger cannot
travel farther than the length that stands out of the barrel."""

POGO_PLUNGER_DIAMETER: float = 0.9
"""Diameter of the plunger."""

POGO_BODY_DIAMETER: float = 1.5
"""Diameter of the barrel (the drawing shows no knurl)."""

POGO_FLANGE_DIAMETER: float = 2.0
"""Diameter of the flange at the foot of the barrel."""

POGO_FLANGE_THICKNESS: float = 0.7
"""Thickness of the flange. The drawing does not dimension it; this is scaled from the picture."""

POGO_TAIL_DIAMETER: float = 1.0
"""Diameter of the solder tail."""

POGO_TAIL_LENGTH: float = 2.0
"""Length of the solder tail below the flange."""

POGO_HOLE_DRILL: float = 1.2
"""Drill of the plated hole for a pin tail in the jig PCB (the 1.0 mm tail with room for the plated-hole tolerance of
+0.13 / -0.08 mm)."""

POGO_PAD_DIAMETER: float = 2.0
"""Diameter of the round pad around each pin hole, on both faces of the jig PCB. It equals the flange diameter."""

# Spacer

TEST_JIG_SPACER_NAME: str = "test_jig_spacer"
"""File stem of the printed spacer's OpenSCAD source and STL."""

TEST_JIG_OUTPUT_DIR: str = "jig"
"""Folder under mechanical/ that holds the spacer's generated files (and under build/, its export cache)."""

TEST_JIG_PCB_THICKNESS: float = 1.6
"""Thickness of the jig PCB that the spacer is screwed to (the screws pass through it)."""

TEST_JIG_POCKET_CHAMFER: float = 0.5
"""Size of the 45 degree lead-in chamfer on the top edges of the pocket."""

TEST_JIG_BOTTOM_CHAMFER: float = 0.4
"""Size of the 45 degree chamfer on the outer bottom edge of the spacer (it hides the first-layer squash)."""

TEST_JIG_ENGRAVED_TEXT: str = "TEST JIG B"
"""Text engraved on the top of the right rim."""

TEST_JIG_TEXT_SIZE: float = 1.8
"""Letter height of the engraved text."""

TEST_JIG_TEXT_DEPTH: float = 0.4
"""Depth of the engraved text."""

TEST_JIG_TEXT_MARGIN: float = 0.6
"""Smallest distance from the engraved text to either edge of the rim's flat top."""

TEST_JIG_INSERT_EDGE_MARGIN: float = 1.0
"""Smallest distance from an insert hole to an outer face of the spacer."""

TEST_JIG_COMPRESSION_MIN_FRACTION: float = 0.3
"""Smallest accepted pin compression as a fraction of POGO_STROKE."""

TEST_JIG_COMPRESSION_MAX_FRACTION: float = 0.8
"""Largest accepted pin compression as a fraction of POGO_STROKE."""

TEST_JIG_MESH_TOLERANCE: float = 0.05
"""Largest accepted difference between the exported mesh's bounds and the planned size."""

TEST_JIG_CIRCLE_SEGMENTS: int = 48
"""Number of segments of each circle in the OpenSCAD source."""

TEST_JIG_SCAD_EPSILON: float = 0.01
"""Distance by which cuts in the OpenSCAD source run past the faces they open, so that no skin is left."""

TEST_JIG_TEXT_ROTATION_DEGREES: float = 90.0
"""Rotation of the engraved text: it runs along y, so that it fits on the narrow right rim."""

###### TEST JIG PCB ######
# The jig PCB: 100 x 100 mm, two layers, all parts through hole. It carries the pogo pins, a Raspberry Pi Pico 2 W and the
# measurement and switching circuit. The frame is the jig frame above (origin at the lower-left corner, y up).

TEST_JIG_REVISION: str = "B"
"""Revision letter printed on the jig PCB and written into its title block. Revision B matches driver board revision B
(test pads TP1 and TP2 and the through-hole rows of J1 and J2 moved). A jig fits only boards of its own revision once J1 and
J2 are fitted (the reliefs for their tails moved). A bare board of the other revision seats, but its TP1 and TP2 pogo pins
miss their pads, so the tests of PF3 and PF4 fail; check the revision printed on the board before testing."""

TEST_JIG_TITLE: str = "Card tray driver board test jig"
"""Title of the jig PCB schematic."""

TEST_JIG_SILK_TEXT: str = "TEST JIG B"
"""Revision text on the front silkscreen (it carries no date)."""

TEST_JIG_CORNER_RADIUS: float = 1.0
"""Corner radius of the jig PCB outline."""

TEST_JIG_MASK_COLOR: str = "Green"
"""Solder mask colour of the jig PCB."""

TEST_JIG_SILK_COLOR: str = "White"
"""Silkscreen colour of the jig PCB."""

TEST_JIG_CLEARANCE: float = 0.2
"""Copper clearance of the jig PCB."""

TEST_JIG_POWER_TRACK_WIDTH: float = 0.5
"""Track width of the power nets of the jig PCB (+5V_IN, +5V, V_SW, DUT_VBUS, GND)."""

TEST_JIG_RAIL_3V3_TRACK_WIDTH: float = 0.4
"""Track width of the +3V3 and DUT_3V3 nets of the jig PCB."""

TEST_JIG_POUR_CLEARANCE: float = 0.3
"""Clearance between the ground pour of the jig PCB and other nets."""

TEST_JIG_POUR_MIN_WIDTH: float = 0.25
"""Narrowest copper the ground pour of the jig PCB may leave."""

TEST_JIG_POUR_THERMAL_GAP: float = 0.3
"""Gap of the thermal reliefs on ground pads of the jig PCB."""

TEST_JIG_POUR_SPOKE_WIDTH: float = 0.5
"""Spoke width of the thermal reliefs on ground pads of the jig PCB."""

TEST_JIG_BARE_BOARD_QUANTITY: int = 5
"""Number of bare boards to order (the smallest run of the board houses)."""

TEST_JIG_INSERT_COUNT: int = 10
"""Heat-set inserts of the jig: six in the underside of the spacer and four from the pocket side, each in its own blind
hole."""

TEST_JIG_SCREW_COUNT: int = 10
"""M2 x 4 screws of the jig: six hold the spacer to the board, four hold the board under test."""

TEST_JIG_SPACER_PART_MARGIN: float = 0.5
"""Distance kept between the spacer outline and every pad or courtyard that is not a pogo pin or a screw hole."""

TEST_JIG_PICO_PIN_ONE_X: float = 49.9
"""x of pin 1 of the Pico footprint (pin 20 is then at 98.16: the antenna end of the module, and its silkscreen, stay inside the right board edge; the planner's 50.37 put the silkscreen over the edge)."""

TEST_JIG_PICO_LOWER_ROW_Y: float = 77.6
"""y of the lower row of Pico pins (1 to 20). It is 2.5 mm lower than the first plan (80.1) so that 3.5 mm are left
between the upper row and the board edge: the upper pins under the antenna cannot leave their pads upward in less."""

TEST_JIG_PICO_ROW_SPACING: float = 17.78
"""Distance between the two rows of Pico pins."""

TEST_JIG_PICO_PIN_PITCH: float = 2.54
"""Pitch of the Pico pins along a row."""

TEST_JIG_PICO_ROTATION: float = 90.0
"""Rotation of the Pico footprint that puts pins 1 to 20 on the lower row with pin 1 at the left (USB end at the left)."""

TEST_JIG_ANTENNA_KEEPOUT_LENGTH: float = 9.0
"""Length from the Pico's antenna end of the copper keep-out between its two rows of pins."""

TEST_JIG_ANTENNA_KEEPOUT_PAD_MARGIN: float = 1.0
"""Distance of the long sides of the antenna keep-out from the centre lines of the two pin rows (the pad radius is 0.8)."""

TEST_JIG_USB_ZONE_MIN_X: float = 26.8
"""Left edge of the zone for the USB plug and cable (the "USB Cable" rule area of the Pico footprint, in the board frame)."""

TEST_JIG_USB_ZONE_MAX_X: float = 46.7
"""Right edge of that zone, at the USB end of the Pico."""

TEST_JIG_USB_ZONE_MIN_Y: float = 80.7
"""Lower edge of that zone."""

TEST_JIG_USB_ZONE_MAX_Y: float = 92.2
"""Upper edge of that zone."""

TEST_JIG_TALL_PART_HEIGHT: float = 8.0
"""Parts taller than this stay out of the USB plug zone (the plug underside is about 9.5 mm above the board)."""

TEST_JIG_FOOT_DIAMETER: float = 12.0
"""Diameter of the disc kept free for each adhesive rubber foot on the underside (Bumper Specialties BS02BL02X02RP is 11.18 mm)."""

TEST_JIG_FOOT_CLEARANCE: float = 0.5
"""Smallest gap between a foot and any pad, hole or screw-head disc on the underside."""

TEST_JIG_FOOT_CENTERS: tuple[tuple[float, float], ...] = (
    (6.5, 12.5),
    (93.0, 8.0),
    (40.0, 87.0),
    (93.0, 86.5),
)
"""Centres of the four rubber feet on the underside of the jig PCB."""

TEST_JIG_POGO_COURTYARD_DIAMETER: float = 2.4
"""Diameter of the courtyard circle of a pogo pin footprint (the counterbore of the spacer)."""

TEST_JIG_BACK_SILK_TEXT: str = "solder pogo pins first, with the spacer screwed on"
"""Assembly hint printed on the underside near the spacer area."""

TEST_JIG_OVERHANG_PLAN_MARGIN: float = 2.0
"""Distance round the plan of the J2 pins of the board under test, where they reach past the spacer, within which the
height of jig PCB parts is checked."""

TEST_JIG_OVERHANG_HEIGHT_CLEARANCE: float = 0.5
"""Smallest gap between the top of a jig PCB part and the underside of the J2 pins above it."""

TEST_JIG_GROUND_CORRIDORS: tuple[tuple[float, float, float, float], ...] = (
    (79.0, 42.0, 93.0, 43.8),
    (91.2, 55.2, 96.2, 56.8),
    (76.5, 62.3, 80.5, 65.0),
    (79.6, 77.6, 81.2, 95.38),
    (82.2, 45.0, 83.5, 48.9),
    (59.2, 56.0, 62.0, 62.6),
    (53.0, 47.0, 57.66, 49.4),
    (53.0, 37.2, 54.5, 47.5),
    (72.7, 61.0, 74.3, 67.5),
    (79.5, 61.0, 82.3, 67.5),
    (81.8, 38.0, 84.8, 39.0),
    (81.8, 17.6, 82.8, 39.0),
    (76.9, 17.6, 82.8, 18.7),
)
"""Rectangles (min x, min y, max x, max y) on the back layer that only the ground net may cross. The first three let the
pour pass between the signal tracks that run up and down the right side of the board, so that they cannot cut off the
ground pads in the middle. The others join a ground pad to another one, so that the pour around either pad always
reaches a second ground item: KiCad does not count thermal spokes that end in a piece of pour touching nothing else (a
starved thermal). They join U1.13 to U1.28 under the Pico, R24.2 to C4.2, R26.2 to R28.2 past the right side of the
pad R25.1, R22.2 to P31.1 (two rectangles that form an L), D2.1 to SW1 pad 2 at x 73.5 and D3.1 to SW1 pad 2 at x 80.
The last three rectangles join U4.19 to U4.10 between the two pin rows of U4."""

TEST_JIG_ROUTER_EXPANSIONS: int = 2_000_000
"""Search effort limit of one connection when routing the jig board (``constants.ROUTER_MAX_EXPANSIONS`` is 200 000): its
nets reach across the whole board, and a search towards a long track of its own net has no useful distance estimate."""

TEST_JIG_ROUTER_REPAIR_EXPANSIONS: int = 4_000_000
"""Search effort limit of one connection in the repair of failed nets of the jig board."""

###### PCB CONTROLLER BOARD ######
# The controller board has the outline, mounting holes, chain pin header (J2), mask colour and pour settings of the driver board.

CONTROLLER_BOARD_INPUT_TRACK_WIDTH: float = 1.0
"""Width of the tracks of the +5V input net, which carry the supply of every row."""

CONTROLLER_BOARD_SUPPLY_CORRIDOR: tuple[float, float, float, float] = (24.2, 2.9, 48.0, 8.9)
"""Front strip above the wire holes (min x, min y, max x, max y) that the router leaves to the 5 V pour, so that the
pour of the switched rail runs unbroken from Q1 to J2."""

CONTROLLER_BOARD_BARE_PIN_RADIUS: float = 1.2
"""Around each pogo pin of the driver board's test jig that has no pad on the controller board, the distance from the pin
centre within which the back has only the ground pour or no copper: the plunger's radius of 0.45 mm and 0.75 mm for the
position of the pin against the board."""

CONTROLLER_BOARD_INPUT_LIMIT_MILLIOHM: float = 4.5
"""Largest DC resistance of the copper of the +5V input, hole 1 of J4 to Q1, in milliohm. This limit and the two below
are each 1.25 times the largest value of their paths on the routed revision A board, rounded up to the next 0.5 milliohm,
so that a cut pour or a long detour fails."""

CONTROLLER_BOARD_RAIL_LIMITS_MILLIOHM: dict[int, float] = {2: 8.5, 5: 4.0}
"""Largest DC resistance of the copper of the switched rail, Q1 to J2, in milliohm, for each 5 V pin of J2. Pin 5 is much
nearer to Q1 than pin 2 and has its own limit."""

CONTROLLER_BOARD_GROUND_LIMIT_MILLIOHM: float = 4.5
"""Largest DC resistance of the copper of the ground return, either ground pin of J2 to hole 2 of J4, in milliohm."""

CONTROLLER_BOARD_SUPPLY_DESIGN_CURRENT: float = 1.5
"""Continuous current in ampere that the 5 V supply of the driver boards is designed for: about four times the planned
current of the driver boards."""

CONTROLLER_BOARD_SUPPLY_CURRENT: float = 1.8
"""Current in ampere that the build checks the copper drop of the supply at: 1.2 times the design current."""

CONTROLLER_BOARD_COPPER_DROP_LIMIT: float = 0.05
"""Largest voltage drop in volt (1 percent of 5 V) over the copper of the controller board at
CONTROLLER_BOARD_SUPPLY_CURRENT: the input, the switched rail and the ground return in series. The on resistance of Q1
is not part of it."""

###### PUBLICATION AND RELEASE ######

PROJECT_SLUG: str = "lit-card-tray"
"""Name of the project in file names: the release archive and its top folder."""

REPOSITORY_URL: str = "https://github.com/bmboucher/lit-card-tray"
"""Public source repository: full documentation, assembly and corresponding source."""

AUTHOR_NAME: str = "Brian Boucher"
"""Author, printed on the back of every board."""

AUTHOR_EMAIL: str = "bmboucher@gmail.com"
"""Public contact address, printed on the back of every board."""

BOARD_DATE: str = "2026-12-22"
"""Date of the board designs, printed on the back of every board."""

PCB_MARKS_LINE_PITCH: float = 1.9
"""Distance between the author lines."""

PCB_MARKS_TOLERANCE: float = 0.1
"""Largest deviation of the printed logo from its specified centre and height."""

COPYRIGHT_NOTICE: str = "(c) 2026 Brian Boucher"
"""Copyright line of the project."""

RELEASE_OUTPUT_DIR: str = "dist"
"""Folder that receives the release archive and its checksum."""
