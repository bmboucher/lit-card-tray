"""
Lists of dimensions derived from the layout, written to ``mechanical/cad/dimensions.scad`` after the constants.

Every outline, box, rod and list of positions that the OpenSCAD sources use comes from here, so that no
dimension is typed into a ``.scad`` file. Conventions of the generated values:

* A span is ``[start, end]``; a box is three spans ``[X span, Y span, Z span]``.
* A profile is a list of ``[X, Z]`` points of an outline in the row frame (the OpenSCAD side accepts either winding).
* A rod (a cylinder along X or along Z) is ``[start point, end point, diameter]``.
* Cutter outlines reach ``CUTTER_EPSILON`` past a surface that opens into air, so that a cutter never ends in the plane
  of the surface it opens.
"""

import pathlib

from lit_card_tray import constants, models
from lit_card_tray.layout import board as board_layout
from lit_card_tray.layout import compartment, driver, fasteners, floor, frames, joints, profile, rim, wiring
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.mechanical import pcb_data, scad_controller


def derived_values(pcb_dir: pathlib.Path) -> list[mech_models.DerivedValue]:
    """Every derived list for dimensions.scad, in file order; the driver parts are read from the PCB folder ``pcb_dir``."""
    return [
        *_tray_values(),
        *_cutter_values(),
        *_driver_compartment_values(),
        *_piece_values(),
        *_rail_values(),
        *_board_values(),
        *_driver_values(pcb_dir),
        *_chain_values(),
        *_fastener_values(),
        *scad_controller.derived_values(pcb_dir),
    ]


###### PRIVATE ######

#### Helpers ####


def _derived(comment: str, name: str, value: mech_models.ScadValue) -> mech_models.DerivedValue:
    return mech_models.DerivedValue(comment=comment, name=name, value=value)


def _span(span: models.Span) -> list[float]:
    return [span.start, span.end]


def _box(box: models.Box) -> list[list[float]]:
    return [_span(box.x_span), _span(box.y_span), _span(box.z_span)]


def _points(points: list[models.ProfilePoint]) -> list[list[float]]:
    return [[point.x, point.z] for point in points]


def _rod(cylinder: models.Cylinder) -> list[mech_models.ScadValue]:
    start = [cylinder.x_span.start, cylinder.y_span.start, cylinder.z_span.start]
    end = [cylinder.x_span.end, cylinder.y_span.end, cylinder.z_span.end]
    return [start, end, cylinder.diameter]


def _plan_points(points: list[models.BoardPoint]) -> list[list[float]]:
    return [[point.x, point.y] for point in points]


#### Tray body ####


def _tray_values() -> list[mech_models.DerivedValue]:
    pipes = [profile.light_pipe_profile(slot.index) for slot in profile.slots()]
    dividers = [profile.divider_profile(index) for index in range(1, constants.SLOTS_PER_ROW)]
    return [
        _derived("Half of the outside width of the tray.", "HALF_WIDTH", floor.half_width()),
        _derived("Half of the clear width between the side walls.", "INNER_HALF_WIDTH", floor.inner_half_width()),
        _derived("Tangent of the lean angle.", "LEAN_TAN", profile.lean_tan()),
        _derived("Row-frame Z of the top of the ribs and the underside of the light tiles.", "RIB_TOP_Z", profile.rib_top_z()),
        _derived("Row-frame X of the back end of the floor of each slot (24 values).", "SLOT_FLOOR_STARTS", [slot.floor.start for slot in profile.slots()]),
        _derived("X extent of the light tile of each slot (24 spans).", "TILE_X_SPANS", [_span(slot.floor) for slot in profile.slots()]),
        _derived("X extent of the LED cavity of each slot (24 spans).", "CAVITY_X_SPANS", [_span(cavity.x_span) for cavity in floor.cavities()]),
        _derived("X extent of the floor zone of the body.", "FLOOR_ZONE_X_SPAN", _span(floor.floor_zone_span())),
        _derived("Section (X, Z) of the back block, before the hollow and the compartment are cut out of it.", "BACK_BLOCK_PROFILE", _points(profile.back_block_profile())),
        _derived("Section (X, Z) of the dividers D_1 to D_23 (23 parallelograms, from the card seat to the wall top).", "DIVIDER_PROFILES", [_points(item) for item in dividers]),
        _derived("Section (X, Z) of the solid front block above the card seat.", "FRONT_BLOCK_PROFILE", _points(profile.front_block_profile())),
        _derived("Section (X, Z) of the light pipe of each slot: tile and seat ramp (24 profiles).", "LIGHT_PIPE_PROFILES", [_points(item) for item in pipes]),
    ]


def _cutter_values() -> list[mech_models.DerivedValue]:
    below = constants.BODY_BOTTOM_Z
    hollow = [
        [point.x, point.z - constants.CUTTER_EPSILON if point.z == below else point.z]
        for point in compartment.hollow_profile()
    ]
    return [
        _derived("Outline (X, Z) of the hollow under the first divider; it reaches below the body underside, which it opens.", "HOLLOW_CUTTER_PROFILE", hollow),
        _derived("The 12 insert holes of the LED boards in the ribs, as rods; they start at the body underside.", "LED_INSERT_HOLES", [_rod(hole) for hole in floor.led_insert_holes()]),
    ]


def _driver_compartment_values() -> list[mech_models.DerivedValue]:
    return [
        _derived("Outline (X, Z) of the driver compartment; it reaches past the back face and below the underside, which it opens.", "COMPARTMENT_CUTTER_PROFILE", _compartment_cutter()),
        _derived(
            "Outline (X, Z) of a connector notch; it reaches past the back face, which it opens.",
            "CONNECTOR_NOTCH_CUTTER_PROFILE",
            _connector_notch_cutter(),
        ),
        _derived(
            "Y spans of the two connector notches, from inside the compartment to past the outer face of the side wall.",
            "CONNECTOR_NOTCH_Y_SPANS",
            _connector_notch_y_spans(),
        ),
        _derived(
            "Boxes of the two solder reliefs through the compartment wall, socket first; they reach past the wall's back face, "
            "which they open, and end exactly at its front face.",
            "SOLDER_RELIEF_CUTTERS",
            [_relief_cutter(relief) for relief in compartment.solder_reliefs()],
        ),
        _derived(
            "The four lugs that seat the driver board: [block, gusset outline (X, Z), empty for a lower lug].",
            "LUGS",
            [[_box(lug.block), _points(lug.gusset)] for lug in compartment.lugs()],
        ),
        _derived("The four insert holes of the driver board through the lugs and the compartment wall, as rods.", "DRIVER_SCREW_HOLES", [_rod(hole) for hole in compartment.driver_screw_holes()]),
        _derived("Box of the wire window through the compartment wall.", "WIRE_WINDOW", _box(compartment.wire_window())),
    ]


def _compartment_cutter() -> list[list[float]]:
    behind = constants.TRAY_START_X - constants.CUTTER_EPSILON
    below = constants.BODY_BOTTOM_Z - constants.CUTTER_EPSILON
    front = compartment.compartment_x_span().end
    return [
        [behind, below],
        [front, below],
        [front, compartment.ceiling_z(front)],
        [behind, compartment.ceiling_z(behind)],
    ]


def _connector_notch_cutter() -> list[list[float]]:
    behind = constants.TRAY_START_X - constants.CUTTER_EPSILON
    notch = compartment.connector_notch_profile()
    front = max(point.x for point in notch)
    bottom = constants.CHAIN_NOTCH_BOTTOM_Z
    return [
        [behind, bottom],
        [front, bottom],
        [front, constants.CHAIN_NOTCH_TOP_Z],
        [behind, compartment.connector_notch_roof_z(behind)],
    ]


def _connector_notch_y_spans() -> list[list[float]]:
    return [
        [notch.y_span.start - constants.CUTTER_EPSILON, notch.y_span.end + constants.CUTTER_EPSILON]
        for notch in compartment.connector_notches()
    ]


def _relief_cutter(relief: models.Box) -> list[list[float]]:
    x_span = models.Span(start=relief.x_span.start - constants.CUTTER_EPSILON, end=relief.x_span.end)
    return _box(models.Box(x_span=x_span, y_span=relief.y_span, z_span=relief.z_span))


#### Pieces ####


def _piece_values() -> list[mech_models.DerivedValue]:
    pieces = joints.printed_pieces()
    levels = _cut_levels()
    return [
        _derived("Z levels of the cut regions that define the printed pieces: below the body, card seat, wall top, just above it.", "CUT_LEVELS", levels),
        _derived(
            "Plan outlines (X, Y) of the region behind the cut, one per level of CUT_LEVELS (the back piece's cut, JOINT_GAP behind the front piece's).",
            "BACK_CUT_RINGS",
            [_back_ring(level) for level in levels],
        ),
        _derived(
            "Plan outlines (X, Y) of the region in front of the cut, one per level of CUT_LEVELS.",
            "FRONT_CUT_RINGS",
            [_front_ring(level) for level in levels],
        ),
        _derived("Slots whose light pipes belong to the back piece.", "BACK_PIECE_SLOTS", _slots(pieces, models.PieceId.BACK)),
        _derived("Slots whose light pipes belong to the front piece.", "FRONT_PIECE_SLOTS", _slots(pieces, models.PieceId.FRONT)),
    ]


def _slots(pieces: list[models.PrintedPiece], end: models.PieceId) -> list[int]:
    return next(
        piece.slot_indices for piece in pieces if piece.kind == models.PieceKind.LIGHT_PIPES and piece.piece == end
    )


def _cut_levels() -> list[float]:
    return [
        constants.BODY_BOTTOM_Z - constants.CUT_REGION_MARGIN,
        constants.CARD_SEAT_Z,
        constants.WALL_TOP_Z,
        constants.WALL_TOP_Z + constants.CUTTER_EPSILON,
    ]


def _back_ring(row_z: float) -> list[list[float]]:
    boundary = joints.split_boundary(models.PieceId.BACK, row_z)
    far_y = floor.half_width() + constants.CUT_REGION_MARGIN
    behind = constants.TRAY_START_X - constants.CUT_REGION_MARGIN
    ring = [
        models.BoardPoint(x=behind, y=-far_y),
        models.BoardPoint(x=boundary[0].x, y=-far_y),
        *boundary,
        models.BoardPoint(x=boundary[-1].x, y=far_y),
        models.BoardPoint(x=behind, y=far_y),
    ]
    return _plan_points(ring)


def _front_ring(row_z: float) -> list[list[float]]:
    boundary = joints.split_boundary(models.PieceId.FRONT, row_z)
    far_y = floor.half_width() + constants.CUT_REGION_MARGIN
    beyond = constants.TRAY_END_X + constants.CUT_REGION_MARGIN
    ring = [
        models.BoardPoint(x=boundary[0].x, y=-far_y),
        models.BoardPoint(x=beyond, y=-far_y),
        models.BoardPoint(x=beyond, y=far_y),
        models.BoardPoint(x=boundary[-1].x, y=far_y),
        *reversed(boundary),
    ]
    return _plan_points(ring)


#### Rails ####


def _rail_values() -> list[mech_models.DerivedValue]:
    return [
        _derived(
            "Boxes of the rails and the foot blocks of the tray (nine boxes) before the wire gaps are cut: two side rails, two rails beside the driver compartment, front rail, board rail, wall rail, two foot blocks.",
            "RAIL_SOLIDS",
            [_box(item) for item in rim.rim_solids()],
        ),
        _derived(
            "Boxes of the two wire gaps (the board rail and the wall rail), over the full height of the rails and past it in "
            "every direction, so that they cut the rails alone.",
            "RAIL_GAP_CUTTERS",
            [_box(_enlarged(item)) for item in rim.rail_gaps()],
        ),
    ]


def _enlarged(box: models.Box) -> models.Box:
    margin = constants.CUTTER_EPSILON
    return models.Box(
        x_span=models.Span(start=box.x_span.start - margin, end=box.x_span.end + margin),
        y_span=box.y_span,
        z_span=models.Span(start=box.z_span.start - margin, end=box.z_span.end + margin),
    )


#### LED boards ####


def _board_values() -> list[mech_models.DerivedValue]:
    return [
        _derived("Row-frame X of the origin of the LED board A frame.", "BOARD_A_ORIGIN_X", frames.led_board_origin_x(models.LedBoardId.A)),
        _derived("Row-frame X of the origin of the LED board B frame.", "BOARD_B_ORIGIN_X", frames.led_board_origin_x(models.LedBoardId.B)),
        _derived("Mounting holes of an LED board [x, y] (LED board frame).", "LED_BOARD_HOLES", [[hole.center.x, hole.center.y] for hole in board_layout.mount_holes()]),
        _derived(
            "LED sites of an LED board: [slot, LED index, LED x, LED y, resistor x, resistor y] (LED board frame).",
            "LED_SITES",
            [_led_site(site) for site in board_layout.led_sites()],
        ),
        _derived("Edge pads on the back face: [net, edge, x span, y] (LED board frame).", "EDGE_PADS", [_edge_pad(pad) for pad in board_layout.edge_pads()]),
        _derived("The four solder links across the seam, on the back faces of the boards, as boxes (row frame).", "SEAM_LINK_BOXES", [_box(link) for link in board_layout.seam_links()]),
    ]


def _led_site(site: models.LedSite) -> list[mech_models.ScadValue]:
    return [site.slot_index, site.led_index, site.led_center.x, site.led_center.y, site.resistor_center.x, site.resistor_center.y]


def _edge_pad(pad: models.EdgePad) -> list[mech_models.ScadValue]:
    return [pad.net, pad.edge.value, _span(pad.x_span), pad.y]


#### Driver board ####


def _driver_values(pcb_dir: pathlib.Path) -> list[mech_models.DerivedValue]:
    return [
        _derived("The driver board as a box (row frame).", "DRIVER_BOARD_BOX", _box(frames.driver_board_box())),
        _derived(
            "Mounting holes of the driver board [row Y, row Z]; the axes run along X.",
            "DRIVER_HOLE_POSITIONS",
            [[position.row_y, position.row_z] for position in driver.mount_hole_row_positions()],
        ),
        _derived(
            "J4 pads on the back of the driver board: [net, row Y, Z start, Z end].",
            "DRIVER_LINK_PADS",
            [[pad.net, pad.row_y, pad.row_z_span.start, pad.row_z_span.end] for pad in driver.link_pads()],
        ),
        _derived(
            "Driver link wires: [net, row Y, diameter, [[X, Z] of the four centre line points]].",
            "DRIVER_WIRES",
            [[wire.net, wire.row_y, wire.diameter, [[point.x, point.z] for point in wire.points]] for wire in wiring.driver_wires()],
        ),
        _derived(
            "Driver board components from pcb/driver_board/placement.json: [reference, centre x, centre y, size x, size y, height] (driver board frame).",
            "DRIVER_BOARD_COMPONENTS",
            [_driver_component(part) for part in pcb_data.driver_components(pcb_dir)],
        ),
    ]


def _driver_component(part: mech_models.DriverComponent) -> list[mech_models.ScadValue]:
    return [part.name, part.center_x, part.center_y, part.size_x, part.size_y, part.height]


#### Fasteners ####


def _fastener_values() -> list[mech_models.DerivedValue]:
    led_fasteners = fasteners.led_board_fasteners()
    return [
        _derived(
            f"The {len(_of_board(led_fasteners, models.LedBoardId.A))} fasteners of LED board A, each [insert rod, screw shaft rod, screw head rod].",
            "FASTENERS_BOARD_A",
            [_fastener(item) for item in _of_board(led_fasteners, models.LedBoardId.A)],
        ),
        _derived(
            f"The {len(_of_board(led_fasteners, models.LedBoardId.B))} fasteners of LED board B, each [insert rod, screw shaft rod, screw head rod].",
            "FASTENERS_BOARD_B",
            [_fastener(item) for item in _of_board(led_fasteners, models.LedBoardId.B)],
        ),
        _derived(
            "The 4 fasteners of the driver board, each [insert rod, screw shaft rod, screw head rod].",
            "FASTENERS_DRIVER",
            [_fastener(item) for item in fasteners.driver_board_fasteners()],
        ),
    ]


def _of_board(items: list[models.Fastener], board: models.LedBoardId) -> list[models.Fastener]:
    return [item for item in items if item.board == board]


def _fastener(item: models.Fastener) -> list[mech_models.ScadValue]:
    return [_rod(item.insert), _rod(item.shaft), _rod(item.head)]


#### Chain connectors ####


def _chain_values() -> list[mech_models.DerivedValue]:
    socket = models.ChainConnectorKind.SOCKET
    header = models.ChainConnectorKind.HEADER
    return [
        _derived("Body of the socket (J1) of the driver board's chain connector as a box (row frame).", "CHAIN_SOCKET_BODY_BOX", _box(driver.chain_body(socket))),
        _derived("Body of the pin header (J2) of the driver board's chain connector as a box (row frame).", "CHAIN_HEADER_BODY_BOX", _box(driver.chain_body(header))),
        _derived("The six pins of the pin header beyond its body, pin 1 first, as boxes (row frame).", "CHAIN_HEADER_PIN_BOXES", [_box(pin) for pin in driver.chain_header_pins()]),
        _derived("Room for the six solder joints of the socket behind the driver board, as rods along X.", "CHAIN_SOCKET_JOINT_RODS", [_rod(rod) for rod in driver.chain_joints(socket)]),
        _derived("Room for the six solder joints of the pin header behind the driver board, as rods along X.", "CHAIN_HEADER_JOINT_RODS", [_rod(rod) for rod in driver.chain_joints(header)]),
    ]
