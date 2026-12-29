"""Design invariants of the layout; ``validate()`` raises with every problem listed here."""

import itertools

from lit_card_tray import constants, models
from lit_card_tray.layout import board, cards, check_boards, check_chain, check_controller, check_support, compartment, floor, frames, joints, profile, rim, wiring

_MIN_BACK_WALL_THICKNESS: float = 2.0
_MIN_SHEET_LEDGE: float = 0.5
_MIN_GROOVE_CLEARANCE: float = 0.2
_MIN_SHEET_IN_GROOVE_WIDTH: float = 0.1
"""Smallest room left in the width of a groove by the thickest sheet."""
_MIN_SHEET_IN_WALL: float = 1.0
"""Smallest length by which each end of a sheet reaches into its side wall groove."""
_MAX_SHEET_TIP_DROP: float = 0.1
"""Largest distance of the tip of a finished sheet below the wall tops."""
_MIN_RIB_LENGTH: float = 4.0
_MIN_PILE_LID_CLEARANCE: float = 3.0
_MIN_BACK_CARD_WALL_CLEARANCE: float = 1.0
_MAX_LEAN_ANGLE: float = 45.0
_MIN_POCKET_SLACK: float = 1.0
_MAX_POCKET_SLACK: float = 2.0
_MIN_RAIL_WIDTH: float = 1.2
_MIN_DECK_LENGTH: float = 10.0
_MIN_HOLLOW_LENGTH: float = 10.0
_MIN_ROOF_THICKNESS: float = 1.6
_MIN_COMPARTMENT_WALL: float = 1.2
_MIN_SIDE_WALL_THICKNESS: float = 1.5
_MIN_CEILING_SKIN: float = 1.2
_MIN_CUT_MARGIN: float = 1.0
_MIN_WIRE_WINDOW_MARGIN: float = 0.3
_MIN_WIRE_GAP_MARGIN: float = 0.3
_MIN_WIRE_BOX_FLOOR_CLEARANCE: float = 0.5
_MIN_WIRE_BELOW_BOARD: float = 0.0
_MIN_WIRE_PAD_OVERLAP: float = 0.5
_MIN_KEY_SHOULDER_WIDTH: float = 0.4
_MIN_KEY_DEPTH: float = 0.4
_PRINTED_PIECE_COUNT: int = 2


def all_problems() -> list[str]:
    """Every violated invariant, one message each; empty when the layout is consistent."""
    return (
        _check_slots()
        + _check_tray_ends()
        + _check_walls()
        + _check_cards()
        + _check_cuts()
        + _check_pieces()
        + _check_insert_holes()
        + _check_led_board_copper()
        + _check_charlieplex()
        + check_boards.problems()
        + check_chain.problems()
        + check_controller.problems()
        + _check_driver_wires()
    )


def validate() -> None:
    """Raise ``ValueError`` listing every violated design invariant."""
    problems = all_problems()
    if problems:
        raise ValueError("Layout invariants violated:\n" + "\n".join(problems))


###### PRIVATE ######

#### Slots and the floor zone ####


def _check_slots() -> list[str]:
    found: list[str] = []
    for board_id in (models.LedBoardId.A, models.LedBoardId.B):
        for site in board.led_sites_in_row(board_id):
            slot_x = profile.slot_center_x(site.row_slot_index)
            found += check_support.equal(f"LED of board {board_id} slot {site.slot_index} against its row slot", site.led_center.x, slot_x)
            found += check_support.equal(f"resistor of board {board_id} slot {site.slot_index} against its row slot", site.resistor_center.x, slot_x)
    found += check_support.at_least("printed wall behind slot 0 (BACK_WALL_THICKNESS)", constants.BACK_WALL_THICKNESS, _MIN_BACK_WALL_THICKNESS)
    found += check_support.at_least("edge of a sheet on the ledge (DIVIDER_LEDGE_WIDTH)", profile.sheet_on_ledge(), _MIN_SHEET_LEDGE)
    found += check_support.at_least(
        "side wall left behind a groove (DIVIDER_GROOVE_DEPTH)",
        constants.SIDE_WALL_THICKNESS - constants.DIVIDER_GROOVE_DEPTH,
        _MIN_SIDE_WALL_THICKNESS,
    )
    found += check_support.at_least(
        "clearance of a sheet end to the bottom of its grooves (DIVIDER_SHEET_WIDTH)",
        (constants.POCKET_WIDTH - constants.DIVIDER_SHEET_WIDTH) / 2 + constants.DIVIDER_GROOVE_DEPTH,
        _MIN_GROOVE_CLEARANCE,
    )
    found += _check_sheet_fit()
    for rib in floor.ribs():
        found += check_support.at_least("rib between LED cavities (LED_CAVITY_LENGTH)", rib.length, _MIN_RIB_LENGTH)
    return found


def _check_sheet_fit() -> list[str]:
    """The sheet in the width of its groove, its ends in the side walls and its tip at the wall tops. The room of a sheet
    end to the bottom of its groove is checked with the other slot dimensions."""
    thickest = constants.DIVIDER_SHEET_THICKNESS * (1 + constants.DIVIDER_SHEET_THICKNESS_TOLERANCE)
    found = check_support.at_least(
        "room of the thickest sheet in the width of its groove (DIVIDER_GROOVE_WIDTH)",
        constants.DIVIDER_GROOVE_WIDTH - thickest,
        _MIN_SHEET_IN_GROOVE_WIDTH,
    )
    found += check_support.at_least(
        "length of each sheet end inside its groove (DIVIDER_SHEET_WIDTH)",
        (constants.DIVIDER_SHEET_WIDTH - constants.POCKET_WIDTH) / 2,
        _MIN_SHEET_IN_WALL,
    )
    tip_z = profile.sheet_tip(0).z
    found += check_support.at_most("tip of a sheet below the wall tops (DIVIDER_SHEET_LENGTH)", tip_z, constants.WALL_TOP_Z)
    found += check_support.at_least(
        "height of the tip of a sheet (DIVIDER_SHEET_LENGTH)", tip_z, constants.WALL_TOP_Z - _MAX_SHEET_TIP_DROP
    )
    return found


def _check_tray_ends() -> list[str]:
    found: list[str] = []
    compartment_span = floor.board_compartment_span()
    found += check_support.at_least(
        "front rail of the tray (BOARD_COMPARTMENT_END_CLEARANCE)", constants.TRAY_END_X - compartment_span.end, _MIN_RAIL_WIDTH
    )
    found += check_support.at_least("board rail of the tray (CROSS_RAIL_WIDTH)", rim.board_rail().x_span.length, _MIN_RAIL_WIDTH)
    found += check_support.at_least(
        "length of the hollow under the back block",
        compartment.hollow_front_x() - compartment.compartment_wall_span().end,
        _MIN_HOLLOW_LENGTH,
    )
    found += check_support.at_least(
        "length of the deck on the front block (SLOTS_PER_ROW, SLOT_PITCH)", profile.front_block_deck_span().length, _MIN_DECK_LENGTH
    )
    found += check_support.at_least(
        "gap between the back block face and the compartment wall",
        profile.slot_floor_start_x(0) - compartment.compartment_wall_span().end,
        0.0,
    )
    return found


def _check_walls() -> list[str]:
    found: list[str] = []
    found += check_support.at_least(
        "thickness of the roof of the hollow (HOLLOW_ROOF_THICKNESS)", compartment.hollow_roof_thickness(), _MIN_ROOF_THICKNESS
    )
    found += check_support.at_least(
        "thickness of the compartment wall (COMPARTMENT_WALL_THICKNESS)",
        compartment.compartment_wall_span().length,
        _MIN_COMPARTMENT_WALL,
    )
    found += check_support.at_least(
        "thickness of the side walls beside the driver compartment (DRIVER_COMPARTMENT_HALF_WIDTH)",
        compartment.side_wall_thickness_at_compartment(),
        _MIN_SIDE_WALL_THICKNESS,
    )
    found += check_support.at_least(
        "plastic left above the compartment ceiling at the back end (DRIVER_CEILING_Z)",
        constants.WALL_TOP_Z - compartment.ceiling_z(constants.TRAY_START_X),
        _MIN_CEILING_SKIN,
    )
    return found


#### Cards ####


def _check_cards() -> list[str]:
    found: list[str] = []
    slack = constants.POCKET_WIDTH - constants.CARD_WIDTH
    if not _MIN_POCKET_SLACK <= slack <= _MAX_POCKET_SLACK:
        found.append(f"pocket width slack {slack} (TRAY_WIDTH, SIDE_WALL_THICKNESS) outside [{_MIN_POCKET_SLACK}, {_MAX_POCKET_SLACK}]")
    found += check_support.at_least(
        "lid clearance of a card pile", cards.stack_lid_clearance(constants.PILE_CARD_COUNT), _MIN_PILE_LID_CLEARANCE
    )
    found += check_support.at_least(
        "clearance of the back card of slot 0 to the box wall (LEAN_ANGLE)", cards.back_card_wall_clearance(), _MIN_BACK_CARD_WALL_CLEARANCE
    )
    found += check_support.at_most("lean angle (LEAN_ANGLE)", constants.LEAN_ANGLE, _MAX_LEAN_ANGLE)
    found += check_support.at_most("lean of the flattest card", cards.flattest_lean(), _MAX_LEAN_ANGLE)
    found += check_support.at_least(
        "gap between the card seat and the wall tops (CARD_SEAT_Z)",
        constants.WALL_TOP_Z - constants.CARD_SEAT_Z - constants.CARD_THICKNESS,
        0.0,
    )
    return found


#### Cuts and pieces ####


def _check_cuts() -> list[str]:
    found: list[str] = []
    body_cut = joints.split_key_x_span()
    body_features = (
        [("LED cavity", cavity.x_span) for cavity in floor.cavities()]
        + [("insert hole", models.Span(start=hole.x_span.start - hole.radius, end=hole.x_span.start + hole.radius)) for hole in floor.led_insert_holes()]
    )
    cut_z = joints.regular_cut().z
    for station in range(constants.SLOTS_PER_ROW):
        rear, front = (profile.plane_x(station, v, cut_z) for v in (0.0, constants.DIVIDER_GROOVE_WIDTH))
        body_features.append((f"groove {station}", models.Span(start=rear, end=front)))
    for name, span in body_features:
        found += check_support.at_least(
            f"distance of the body cut (SPLIT_DIVIDER_INDEX) to a {name} at X={span.start:.1f}",
            check_support.span_gap(body_cut, span),
            _MIN_CUT_MARGIN,
        )
    return found


def _check_pieces() -> list[str]:
    found: list[str] = []
    volume = constants.PRINTER_BUILD_VOLUME
    pieces = joints.printed_pieces()
    for piece in pieces:
        for axis_name, size, limit in (
            ("length", piece.x_span.length, volume[0]),
            ("width", constants.TRAY_WIDTH, volume[1]),
            ("height", piece.print_height, volume[2]),
        ):
            found += check_support.at_most(f"{axis_name} of {piece.name} (PRINTER_BUILD_VOLUME)", size, limit)
    for piece in pieces:
        found += check_support.equal(f"print_z_offset of {piece.name}", piece.print_z_offset, constants.BOX_FLOOR_Z)
    found += check_support.equal("number of printed pieces", len(pieces), _PRINTED_PIECE_COUNT)
    members = sorted(index for piece in pieces for index in piece.slot_indices)
    if members != list(range(constants.SLOTS_PER_ROW)):
        found.append("the printed body pieces do not hold every slot exactly once")
    found += check_support.at_least(
        "shoulder beside a joint key (SIDE_WALL_THICKNESS, JOINT_KEY_TIP_WIDTH, JOINT_KEY_DEPTH)",
        joints.key_shoulder_width(),
        _MIN_KEY_SHOULDER_WIDTH,
    )
    found += check_support.at_least("depth of a joint key (JOINT_KEY_DEPTH)", constants.JOINT_KEY_DEPTH, _MIN_KEY_DEPTH)
    return found


#### Insert holes ####


def _check_insert_holes() -> list[str]:
    found: list[str] = []
    for name, diameter in (
        ("INSERT_HOLE_DIAMETER_HORIZONTAL", constants.INSERT_HOLE_DIAMETER_HORIZONTAL),
        ("INSERT_HOLE_DIAMETER_VERTICAL", constants.INSERT_HOLE_DIAMETER_VERTICAL),
    ):
        found += check_support.at_least(f"insert hole for the pilot end of the insert ({name})", diameter, constants.INSERT_PILOT_DIAMETER)
        if diameter > constants.INSERT_OUTER_DIAMETER - check_support.TOLERANCE:
            found.append(f"insert hole ({name}) is {diameter:.4f}, which is not below the {constants.INSERT_OUTER_DIAMETER} over the knurls")
    return found


#### LED board copper and charlieplexing ####


def _check_led_board_copper() -> list[str]:
    found: list[str] = []
    gaps = (
        (board.rail_to_pad_gap(), "gap between a rail and a pad"),
        (board.rail_via_to_pad_gap(), "gap between a rail via and a pad"),
        (
            constants.RESISTOR_OFFSET_Y - 2 * constants.CHIP_0603_PAD_CENTER_OFFSET - constants.CHIP_0603_PAD_LENGTH,
            "gap between an LED pad and its resistor pad (RESISTOR_OFFSET_Y)",
        ),
    )
    for gap, label in gaps:
        found += check_support.at_least(label, gap, constants.MIN_COPPER_CLEARANCE)
    found += check_support.at_least(
        "gap between LED and resistor courtyards (RESISTOR_OFFSET_Y)", constants.RESISTOR_OFFSET_Y, constants.CHIP_0603_COURTYARD_LENGTH
    )
    found += check_support.at_most("width of the LED board against the tray pocket (LED_BOARD_WIDTH)", constants.LED_BOARD_WIDTH, constants.POCKET_WIDTH)
    return found


def _check_charlieplex() -> list[str]:
    pairs = {(group.anode_line, group.cathode_line) for group in board.charlieplex_groups()}
    lines = [board.line_net(line) for line in range(constants.CHARLIEPLEX_LINE_COUNT)]
    if pairs != set(itertools.permutations(lines, 2)):
        return ["charlieplex groups are not the distinct ordered line pairs"]
    return []


#### Driver link wires ####


def _check_driver_wires() -> list[str]:
    found: list[str] = []
    window = compartment.wire_window()
    gap = rim.rail_gaps()[0]
    board_a_span = models.Span(
        start=frames.led_board_origin_x(models.LedBoardId.A),
        end=frames.led_board_origin_x(models.LedBoardId.A) + constants.LED_BOARD_LENGTH,
    )
    pad_row_ys = {pad.net: pad.y for pad in board.edge_pads() if pad.edge == models.PadEdge.BACK}
    pad_x_span = board.edge_pad_row_x_span(models.LedBoardId.A, models.PadEdge.BACK)
    for wire in wiring.driver_wires():
        radius = wire.diameter / 2
        label = f"driver link wire {wire.net}"
        whole_span = models.Span(start=wire.points[0].x, end=wire.points[-1].x)
        found += check_support.equal(f"row Y of {label} against the LED board pad of its net", wire.row_y, pad_row_ys[wire.net])
        found += check_support.at_least(
            f"margin of {label} to the wire window edge across the row (WIRE_WINDOW_HALF_WIDTH, DRIVER_WIRE_DIAMETER)",
            window.y_span.end - abs(wire.row_y) - radius,
            _MIN_WIRE_WINDOW_MARGIN,
        )
        found += check_support.at_least(
            f"margin of {label} to the bottom of the wire window (DRIVER_WIRE_DIAMETER)",
            wiring.lowest_bottom_z(wire, window.x_span) - window.z_span.start,
            _MIN_WIRE_WINDOW_MARGIN,
        )
        found += check_support.at_least(
            f"margin of {label} to the top of the wire window (WIRE_WINDOW_TOP_Z, DRIVER_WIRE_DIAMETER)",
            window.z_span.end - wiring.highest_top_z(wire, window.x_span),
            _MIN_WIRE_WINDOW_MARGIN,
        )
        found += check_support.at_least(
            f"margin of {label} to the gap sides of the board rail (WIRE_WINDOW_HALF_WIDTH)",
            gap.y_span.end - abs(wire.row_y) - radius,
            _MIN_WIRE_GAP_MARGIN,
        )
        found += _check_wire_clear_of_ungapped_solids(wire, label)
        found += check_support.at_least(
            f"margin of {label} to the body underside above the board rail gap (DRIVER_WIRE_DIAMETER)",
            gap.z_span.end - wiring.highest_top_z(wire, gap.x_span),
            _MIN_WIRE_GAP_MARGIN,
        )
        found += check_support.at_least(
            f"clearance of {label} above the box floor (DRIVER_WIRE_DIAMETER)",
            wiring.lowest_bottom_z(wire, whole_span),
            _MIN_WIRE_BOX_FLOOR_CLEARANCE,
        )
        found += check_support.at_least(
            f"distance of {label} below the pad model of LED board A (DRIVER_WIRE_DIAMETER)",
            constants.LED_BOARD_BOTTOM_Z - constants.PAD_MODEL_THICKNESS - wiring.highest_top_z(wire, _shared_span(board_a_span, whole_span)),
            _MIN_WIRE_BELOW_BOARD,
        )
        found += check_support.at_least(
            f"overlap of {label} with its LED board pad along X", wire.points[-1].x - pad_x_span.start, _MIN_WIRE_PAD_OVERLAP
        )
    return found


def _check_wire_clear_of_ungapped_solids(wire: models.DriverWire, label: str) -> list[str]:
    """In plan, the wire keeps its margin to every rail or foot block that the wire gaps do not cut, wherever their X extents overlap."""
    found: list[str] = []
    wire_x_span = models.Span(start=wire.points[0].x, end=wire.points[-1].x)
    wire_y_span = models.Span(start=wire.row_y - wire.diameter / 2, end=wire.row_y + wire.diameter / 2)
    for solid in rim.ungapped_solids():
        if solid.x_span.overlaps(wire_x_span):
            found += check_support.at_least(
                f"margin of {label} to the rail or foot block at X={solid.x_span.start:.1f}..{solid.x_span.end:.1f}, "
                f"Y={solid.y_span.start:.1f}..{solid.y_span.end:.1f} (WIRE_WINDOW_HALF_WIDTH, DRIVER_WIRE_DIAMETER)",
                check_support.span_gap(solid.y_span, wire_y_span),
                _MIN_WIRE_GAP_MARGIN,
            )
    return found


def _shared_span(first: models.Span, second: models.Span) -> models.Span:
    return models.Span(start=max(first.start, second.start), end=min(first.end, second.end))
