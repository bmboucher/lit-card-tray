"""Design checks of the boards: how they sit in the compartments, their screws, their windows and their solder pads."""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import (
    board as led_board,
    check_support,
    compartment,
    driver,
    fasteners,
    floor,
    frames,
    joints,
    profile,
    rim,
)

_MIN_BOARD_CLEARANCE: float = 0.2
_MIN_BOARD_END_CLEARANCE: float = 0.8
_MIN_DRIVER_ABOVE_RIM: float = 0.4
_MIN_BOARD_GAP: float = 0.1
_MIN_INSERT_WALL: float = 1.2
_MIN_HOLE_TOP_SKIN: float = 0.4
_MIN_SCREW_ENGAGEMENT: float = 2.0
_MIN_HOLE_TO_CUT: float = 1.2
_MIN_SCREW_HOLE_CLEARANCE: float = 0.2
_MIN_HEAD_FLOOR_CLEARANCE: float = 0.3
_MIN_RAIL_TO_CAVITY_WALL: float = 0.5
_MIN_LUG_MARGIN: float = 1.2
_MIN_DRIVER_CEILING_CLEARANCE: float = 1.0
_MIN_DRIVER_SIDE_CLEARANCE: float = 0.4
_MIN_PART_MARGIN: float = 0.5
_MIN_DRIVER_BACK_CLEARANCE: float = 1.2
_MIN_WINDOW_MARGIN: float = 0.5
_MIN_LINK_OVERLAP: float = 0.8
_Y_DECIMALS: int = 4
_BOARDS: tuple[models.LedBoardId, models.LedBoardId] = (models.LedBoardId.A, models.LedBoardId.B)


def problems() -> list[str]:
    """Every violated board invariant, one sentence each."""
    return (
        _check_led_boards_in_compartment()
        + _check_components()
        + _check_led_fasteners()
        + _check_underside()
        + _check_rails_clear_of_boards()
        + _check_driver_in_compartment()
        + _check_driver_fasteners()
        + _check_windows()
        + _check_pad_mating()
        + _check_pad_copper()
    )


###### PRIVATE ######

#### LED boards ####


def _check_led_boards_in_compartment() -> list[str]:
    found: list[str] = []
    compartment_box = rim.board_compartment_box()
    ribs = floor.ribs()
    for board in _BOARDS:
        box = frames.led_board_box(board)
        label = f"LED board {board}"
        found += check_support.at_least(
            f"{label} clearance to the rail compartment ends (BOARD_COMPARTMENT_END_CLEARANCE, LED_BOARD_END_INSET)",
            _margin(compartment_box.x_span, box.x_span),
            _MIN_BOARD_END_CLEARANCE,
        )
        found += check_support.at_least(
            f"{label} clearance to the rail compartment sides (LED_BOARD_WIDTH)",
            _margin(compartment_box.y_span, box.y_span),
            _MIN_BOARD_CLEARANCE,
        )
        for end_name, end_x in (("back", box.x_span.start), ("front", box.x_span.end)):
            if not any(rib.start <= end_x <= rib.end for rib in ribs):
                found.append(f"the {end_name} end of {label} at X={end_x:.3f} is not under a rib of the tray")
        found += _check_board_holes(board)
    gap = frames.led_board_x_span(models.LedBoardId.B).start - frames.led_board_x_span(models.LedBoardId.A).end
    found += check_support.at_least("gap between the two LED boards (LED_BOARD_END_INSET)", gap, _MIN_BOARD_GAP)
    return found


def _check_board_holes(board: models.LedBoardId) -> list[str]:
    found: list[str] = []
    half_width = constants.LED_BOARD_WIDTH / 2
    for hole in led_board.mount_holes():
        radius = hole.back_keepout_radius
        edge_distance = min(
            hole.center.x, constants.LED_BOARD_LENGTH - hole.center.x, half_width - abs(hole.center.y)
        )
        found += check_support.at_least(
            f"distance of a mounting hole of LED board {board} at x={hole.center.x:.2f} to the board edge", edge_distance, radius
        )
    found += check_support.at_least(
        "clearance of the screw in the board mounting hole (MOUNT_HOLE_DIAMETER)",
        constants.MOUNT_HOLE_DIAMETER - constants.SCREW_DIAMETER,
        _MIN_SCREW_HOLE_CLEARANCE,
    )
    return found


def _check_components() -> list[str]:
    found: list[str] = []
    cavities = floor.cavities()
    for board in _BOARDS:
        for box in led_board.component_boxes(board):
            cavity = cavities[box.row_slot_index]
            outlines = [("body", box.body)] + [("pad", pad) for pad in box.pads]
            for label, outline in outlines:
                margin = cavity.margin_around(outline)
                found += check_support.at_least(
                    f"{box.kind} {label} of board {board} slot {box.row_slot_index} distance to its cavity wall (LED_CAVITY_LENGTH)",
                    margin,
                    constants.MIN_COMPONENT_MARGIN,
                )
            clearance = profile.cavity_top_z() - (constants.BODY_BOTTOM_Z + box.height)
            found += check_support.at_least(
                f"{box.kind} top below the cavity roof of board {board} slot {box.row_slot_index} (LED_CAVITY_HEIGHT)",
                clearance,
                constants.MIN_COMPONENT_MARGIN,
            )
    rail_half = constants.RAIL_OFFSET_X + constants.RAIL_WIDTH / 2
    found += check_support.at_least(
        "distance of the rails to the cavity walls (RAIL_OFFSET_X)",
        constants.LED_CAVITY_LENGTH / 2 - rail_half,
        _MIN_RAIL_TO_CAVITY_WALL,
    )
    return found


#### Screws of the LED boards ####


def _check_led_fasteners() -> list[str]:
    found: list[str] = []
    ribs = floor.ribs()
    cut = joints.split_key_x_span()
    for fastener in fasteners.led_board_fasteners():
        board = fastener.board or models.LedBoardId.A
        hole = fastener.hole
        label = f"LED screw of board {board} at X={hole.x_span.start:.2f}, Y={hole.y_span.start:.2f}"
        found += _check_hole_under_board_hole(board, fastener, label)
        span = models.Span(start=hole.x_span.start - hole.radius, end=hole.x_span.start + hole.radius)
        holders = [rib for rib in ribs if rib.contains_span(span)]
        if not holders:
            found.append(f"the insert hole of the {label} is not inside a rib")
        else:
            wall = min(span.start - holders[0].start, holders[0].end - span.end)
            found += check_support.at_least(f"wall between the insert hole of the {label} and the cavities", wall, _MIN_INSERT_WALL)
        ramp_z = min(profile.seat_z_at(hole.x_span.start + side * hole.radius) for side in (-1.0, 0.0, 1.0))
        found += check_support.at_least(
            f"skin above the insert hole of the {label}, perpendicular to the seat ramp (LED_INSERT_HOLE_DEPTH)",
            (ramp_z - hole.z_span.end) * profile.lean_cos(),
            _MIN_HOLE_TOP_SKIN,
        )
        found += check_support.at_least(
            f"depth of the insert hole of the {label} beyond the insert (INSERT_LENGTH)",
            hole.z_span.length - fastener.insert.z_span.length,
            0.0,
        )
        found += check_support.at_least(
            f"engagement of the {label} in its insert (SCREW_LENGTH)",
            min(fastener.shaft.z_span.end, fastener.insert.z_span.end) - fastener.insert.z_span.start,
            _MIN_SCREW_ENGAGEMENT,
        )
        found += check_support.at_least(
            f"distance from the {label} hole to the body cut", check_support.span_gap(span, cut), _MIN_HOLE_TO_CUT
        )
        found += _check_board_in_one_piece(fastener, label)
    return found


def _check_hole_under_board_hole(board: models.LedBoardId, fastener: models.Fastener, label: str) -> list[str]:
    for mount in led_board.mount_holes():
        position = frames.board_to_row(board, mount.center)
        if (
            abs(position.x - fastener.hole.x_span.start) < check_support.TOLERANCE
            and abs(position.y - fastener.hole.y_span.start) < check_support.TOLERANCE
        ):
            return []
    return [f"the {label} is not under a mounting hole of its LED board"]


def _check_board_in_one_piece(fastener: models.Fastener, label: str) -> list[str]:
    hole = fastener.hole
    pieces = {
        joints.body_piece_at_underside(hole.x_span.start - hole.radius),
        joints.body_piece_at_underside(hole.x_span.start + hole.radius),
    }
    if len(pieces) > 1:
        return [f"the insert hole of the {label} is cut through by the joint of the body"]
    return []


#### Underside of the LED boards ####


def _check_underside() -> list[str]:
    found: list[str] = []
    heads = [fastener.head for fastener in fasteners.led_board_fasteners()]
    for head in heads:
        found += check_support.at_least(
            f"clearance between a screw head at X={head.x_span.start:.1f} and the box floor (LED_BOARD_BOTTOM_Z)",
            head.z_span.start,
            _MIN_HEAD_FLOOR_CLEARANCE,
        )
    found += check_support.at_least(
        "clearance between the solder joints under the LED boards and the box floor (LED_BOARD_BOTTOM_Z)",
        constants.LED_BOARD_BOTTOM_Z - constants.LED_SOLDER_JOINT_HEIGHT,
        _MIN_HEAD_FLOOR_CLEARANCE,
    )
    for link in led_board.seam_links():
        found += check_support.at_least(
            "clearance between a seam link and the box floor (SEAM_LINK_HEIGHT)", link.z_span.start, _MIN_HEAD_FLOOR_CLEARANCE
        )
    return found


def _check_rails_clear_of_boards() -> list[str]:
    """No rail of the tray lies under an LED board in plan, so a board can be put in straight from below."""
    found: list[str] = []
    for board in _BOARDS:
        outline = frames.led_board_box(board)
        for solid in rim.rim_solids():
            plan_gap = max(check_support.span_gap(solid.x_span, outline.x_span), check_support.span_gap(solid.y_span, outline.y_span))
            if plan_gap < -check_support.TOLERANCE:
                found.append(
                    f"rail at X={solid.x_span.start:.1f}..{solid.x_span.end:.1f}, Y={solid.y_span.start:.1f}..{solid.y_span.end:.1f} "
                    f"lies under LED board {board} in plan (by {-plan_gap:.3f}), so the board cannot be put in from below"
                )
    return found


#### Driver board ####


def _check_driver_in_compartment() -> list[str]:
    found: list[str] = []
    board = frames.driver_board_box()
    envelope = frames.driver_part_envelope_box()
    found += check_support.at_least(
        "gap between the tallest driver board part and the tray's back end (DRIVER_COMPONENT_MARGIN)",
        constants.DRIVER_COMPONENT_MARGIN,
        _MIN_PART_MARGIN,
    )
    found += check_support.at_most(
        "height limit of the driver board's parts against the part envelope of the layout (DRIVER_FRONT_HEIGHT_LIMIT)",
        constants.DRIVER_FRONT_HEIGHT_LIMIT,
        constants.DRIVER_COMPONENT_HEIGHT,
    )
    found += check_support.at_least(
        "space behind the driver board for the solder joints and wires (DRIVER_STANDOFF)",
        constants.DRIVER_STANDOFF,
        _MIN_DRIVER_BACK_CLEARANCE,
    )
    found += check_support.at_least(
        "gap between the driver board and the side walls (DRIVER_COMPARTMENT_HALF_WIDTH)",
        constants.DRIVER_COMPARTMENT_HALF_WIDTH - board.y_span.end,
        _MIN_DRIVER_SIDE_CLEARANCE,
    )
    found += _check_driver_above_rails(board)
    found += check_support.at_least(
        "gap between the top edge of the driver board and the compartment ceiling (DRIVER_CEILING_Z)",
        compartment.driver_board_ceiling_clearance(),
        _MIN_DRIVER_CEILING_CLEARANCE,
    )
    found += check_support.at_least(
        "gap between the tallest driver board part and the compartment ceiling",
        compartment.ceiling_z(envelope.x_span.end) - envelope.z_span.end,
        _MIN_DRIVER_CEILING_CLEARANCE,
    )
    return found


def _check_driver_above_rails(board: models.Box) -> list[str]:
    """Nothing of the rails lies in the path of the driver board as it slides in from the back end, apart from the foot blocks, which it clears."""
    found: list[str] = []
    path_x = models.Span(start=constants.TRAY_START_X, end=board.x_span.end)
    foot_blocks = rim.foot_blocks()
    for solid in rim.rim_solids():
        if solid.x_span.overlaps(path_x) and solid.y_span.overlaps(board.y_span):
            overlap_x = max(solid.x_span.start, path_x.start)
            overlap_y = max(solid.y_span.start, board.y_span.start)
            kind = "foot block (FOOT_BLOCK_BOARD_CLEARANCE)" if solid in foot_blocks else "rail"
            found += check_support.at_least(
                f"gap between the driver board bottom edge and the {kind} under its path at X={overlap_x:.1f}, Y={overlap_y:.1f}",
                board.z_span.start - solid.z_span.end,
                _MIN_DRIVER_ABOVE_RIM,
            )
    return found


def _check_driver_fasteners() -> list[str]:
    found: list[str] = []
    board = frames.driver_board_box()
    for lug, fastener in zip(compartment.lugs(), fasteners.driver_board_fasteners(), strict=True):
        hole = fastener.hole
        label = f"driver screw at Y={hole.y_span.start:.2f}, Z={hole.z_span.start:.2f}"
        round_box = check_support.cylinder_box(hole)
        for axis_name, hole_span, lug_span in (
            ("Y", round_box.y_span, lug.block.y_span),
            ("Z", round_box.z_span, lug.block.z_span),
        ):
            found += check_support.at_least(
                f"wall of the lug around the insert hole of the {label} in {axis_name} (DRIVER_LUG_HALF_SIZE)",
                min(hole_span.start - lug_span.start, lug_span.end - hole_span.end),
                _MIN_LUG_MARGIN,
            )
        if not (lug.block.y_span.overlaps(board.y_span) and lug.block.z_span.overlaps(board.z_span)):
            found.append(f"the lug of the {label} is not under the driver board")
        found += check_support.at_least(
            f"engagement of the {label} in its insert (SCREW_LENGTH)",
            min(fastener.shaft.x_span.end, fastener.insert.x_span.end) - fastener.insert.x_span.start,
            _MIN_SCREW_ENGAGEMENT,
        )
        found += check_support.at_least(
            f"gap between the head of the {label} and the compartment ceiling",
            compartment.ceiling_z(fastener.head.x_span.end) - check_support.cylinder_box(fastener.head).z_span.end,
            _MIN_DRIVER_CEILING_CLEARANCE,
        )
        found += check_support.at_least(
            f"gap between the head of the {label} and the box wall (SCREW_HEAD_HEIGHT)",
            fastener.head.x_span.start - constants.TRAY_START_X,
            _MIN_PART_MARGIN,
        )
    return found


def _check_windows() -> list[str]:
    found: list[str] = []
    window = compartment.wire_window()
    for pad in driver.link_pads():
        extent = models.Span(start=pad.row_y - constants.DRIVER_LINK_PAD_DIAMETER / 2, end=pad.row_y + constants.DRIVER_LINK_PAD_DIAMETER / 2)
        found += check_support.at_least(
            f"margin of the wire window around driver pad {pad.net} across the row (WIRE_WINDOW_HALF_WIDTH)",
            _margin(window.y_span, extent),
            _MIN_WINDOW_MARGIN,
        )
        found += check_support.at_least(
            f"margin of the wire window around driver pad {pad.net} in Z (WIRE_WINDOW_TOP_Z)",
            _margin(window.z_span, pad.row_z_span),
            0.0,
        )
    found += check_support.at_most(
        "top of the driver link pads above the bottom edge (DRIVER_LINK_KEEPOUT_HEIGHT)",
        constants.DRIVER_LINK_HOLE_HEIGHT + constants.DRIVER_LINK_PAD_DIAMETER / 2,
        constants.DRIVER_LINK_KEEPOUT_HEIGHT,
    )
    return found


#### Solder pads ####


def _check_pad_mating() -> list[str]:
    found: list[str] = []
    pads = led_board.edge_pads()
    back_nets = {round(pad.y, _Y_DECIMALS): pad.net for pad in pads if pad.edge == models.PadEdge.BACK}
    for pad in driver.link_pads():
        net_at_same_y = back_nets.get(round(pad.row_y, _Y_DECIMALS))
        if net_at_same_y != pad.net:
            found.append(f"driver pad {pad.net} at Y={pad.row_y:.2f} meets pad {net_at_same_y} of LED board A, not the same net")
    driver_nets = {round(pad.row_y, _Y_DECIMALS): pad.net for pad in driver.link_pads()}
    for pad in pads:
        if pad.edge == models.PadEdge.BACK and driver_nets.get(round(pad.y, _Y_DECIMALS)) != pad.net:
            found.append(f"back-end pad {pad.net} of LED board A at Y={pad.y:.2f} has no driver pad of that net")
    for pad in pads:
        if pad.edge != models.PadEdge.FRONT:
            continue
        mate = back_nets.get(round(pad.y, _Y_DECIMALS))
        expected = led_board.own_line_of(pad.net)
        if mate != expected:
            found.append(f"front-end pad {pad.net} of board A at Y={pad.y:.2f} faces pad {mate} of board B, not {expected}")
    found += _check_seam_links()
    return found


def _check_seam_links() -> list[str]:
    found: list[str] = []
    overlap = (constants.SEAM_LINK_LENGTH - led_board.seam_pad_gap()) / 2
    found += check_support.at_least("overlap of a seam link on each pad (SEAM_LINK_LENGTH)", overlap, _MIN_LINK_OVERLAP)
    found += check_support.at_most("overlap of a seam link beyond the length of a pad (SEAM_LINK_LENGTH)", overlap, constants.EDGE_PAD_LENGTH)
    found += check_support.at_most("width of a seam link against a pad (SEAM_LINK_WIDTH)", constants.SEAM_LINK_WIDTH, constants.EDGE_PAD_WIDTH)
    return found


def _check_pad_copper() -> list[str]:
    found: list[str] = []
    found += check_support.at_least(
        "copper gap between adjacent solder pads (EDGE_PAD_WIDTH)",
        constants.EDGE_PAD_PITCH - constants.EDGE_PAD_WIDTH,
        constants.MIN_COPPER_CLEARANCE,
    )
    found += check_support.at_least(
        "copper gap between adjacent driver link pads (DRIVER_LINK_PAD_DIAMETER)",
        constants.EDGE_PAD_PITCH - constants.DRIVER_LINK_PAD_DIAMETER,
        constants.MIN_COPPER_CLEARANCE,
    )
    half_width = constants.LED_BOARD_WIDTH / 2
    for pad in led_board.edge_pads():
        found += check_support.at_least(
            f"distance of pad {pad.net} at Y={pad.y:.2f} to the long board edge",
            half_width - abs(pad.y) - constants.EDGE_PAD_WIDTH / 2,
            constants.MIN_COPPER_TO_EDGE,
        )
        for hole in led_board.mount_holes():
            found += check_support.at_least(
                f"distance of pad {pad.net} at Y={pad.y:.2f} to a mounting hole centre (LED_HOLE_BACK_KEEPOUT_RADIUS)",
                _distance_to_pad(hole.center, pad),
                hole.keepout_radius(models.BoardSide.BACK),
            )
    return found


def _distance_to_pad(point: models.BoardPoint, pad: models.EdgePad) -> float:
    across_x = max(pad.x_span.start - point.x, 0.0, point.x - pad.x_span.end)
    across_y = max(pad.y - constants.EDGE_PAD_WIDTH / 2 - point.y, 0.0, point.y - (pad.y + constants.EDGE_PAD_WIDTH / 2))
    return math.hypot(across_x, across_y)


def _margin(outer: models.Span, inner: models.Span) -> float:
    return min(inner.start - outer.start, outer.end - inner.end)
