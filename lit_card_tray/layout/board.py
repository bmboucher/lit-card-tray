"""LED board layout in the board frame: LED sites, rails, solder pads, mounting holes and the links across the seam."""

from lit_card_tray import constants, models
from lit_card_tray.layout import floor, frames, profile

_LED_BODY_SIZE: tuple[float, float] = (constants.LED_BODY_WIDTH, constants.LED_BODY_LENGTH)
_RESISTOR_BODY_SIZE: tuple[float, float] = (constants.RESISTOR_BODY_WIDTH, constants.RESISTOR_BODY_LENGTH)


def line_net(line_index: int) -> str:
    """Net name of the board's own charlieplex line ``line_index`` (L0 to L3)."""
    return f"{constants.LINE_NET_PREFIX}{line_index}"


def own_line_of(pass_net: str) -> str:
    """Net name of the own line whose signal the pass-through net ``pass_net`` carries on (P2 carries L2)."""
    if not pass_net.startswith(constants.PASS_NET_PREFIX):
        raise ValueError(f"{pass_net} is not a pass-through net (its name must start with {constants.PASS_NET_PREFIX})")
    return f"{constants.LINE_NET_PREFIX}{pass_net.removeprefix(constants.PASS_NET_PREFIX)}"


def led_site_x(slot_index: int) -> float:
    """LED board frame x of the centre of a slot of the board (4.9 for the first)."""
    return constants.LED_BOARD_FIRST_SLOT_X + slot_index * constants.SLOT_PITCH


def led_sites() -> list[models.LedSite]:
    """The 36 LED and resistor placements of an LED board, in the board frame."""
    return [
        models.LedSite(
            slot_index=slot_index,
            led_index=led_index,
            led_center=models.BoardPoint(x=led_site_x(slot_index), y=led_y),
            resistor_center=models.BoardPoint(x=led_site_x(slot_index), y=led_y + constants.RESISTOR_OFFSET_Y),
        )
        for slot_index in range(constants.SLOTS_PER_BOARD)
        for led_index, led_y in enumerate(constants.LED_Y_POSITIONS)
    ]


def led_sites_in_row(board: models.LedBoardId) -> list[models.RowLedSite]:
    """The 36 sites of the given board with their centres mapped to the row frame."""
    return [
        models.RowLedSite(
            slot_index=site.slot_index,
            led_index=site.led_index,
            led_center=frames.board_to_row(board, site.led_center),
            resistor_center=frames.board_to_row(board, site.resistor_center),
            board=board,
            row_slot_index=frames.row_slot_index(board, site.slot_index),
        )
        for site in led_sites()
    ]


def chip_pad_centers(center: models.BoardPoint) -> tuple[models.BoardPoint, models.BoardPoint]:
    """Pad centres (toward -y, toward +y) of a 0603 part with its long axis along y, in the board frame."""
    offset = constants.CHIP_0603_PAD_CENTER_OFFSET
    return (
        models.BoardPoint(x=center.x, y=center.y - offset),
        models.BoardPoint(x=center.x, y=center.y + offset),
    )


def component_boxes(board: models.LedBoardId) -> list[models.ComponentBox]:
    """Body and pad rectangles of every LED and resistor of the board, in the row frame."""
    boxes: list[models.ComponentBox] = []
    for site in led_sites():
        for kind, center, size, height in (
            (models.ChipKind.LED, site.led_center, _LED_BODY_SIZE, constants.LED_BODY_HEIGHT),
            (models.ChipKind.RESISTOR, site.resistor_center, _RESISTOR_BODY_SIZE, constants.RESISTOR_BODY_HEIGHT),
        ):
            body = _board_rect(center, size[0], size[1])
            pads = [
                _board_rect(pad_center, constants.CHIP_0603_PAD_WIDTH, constants.CHIP_0603_PAD_LENGTH)
                for pad_center in chip_pad_centers(center)
            ]
            boxes.append(
                models.ComponentBox(
                    board=board,
                    row_slot_index=frames.row_slot_index(board, site.slot_index),
                    kind=kind,
                    body=_row_rect(board, body),
                    pads=[_row_rect(board, pad) for pad in pads],
                    height=height,
                )
            )
    return boxes


def component_wall_margin(kind: models.ChipKind) -> float:
    """Smallest plan distance from the body of an LED or a resistor (of either board) to the wall of its cavity."""
    cavities = floor.cavities()
    return min(cavities[box.row_slot_index].margin_around(box.body) for box in _boxes_of_kind(kind))


def component_ceiling_clearance(kind: models.ChipKind) -> float:
    """Smallest distance from the top of an LED or a resistor to the underside of the light tile above it."""
    return min(profile.rib_top_z() - (constants.BODY_BOTTOM_Z + box.height) for box in _boxes_of_kind(kind))


def anode_rail_x(slot_index: int) -> float:
    """Board frame x of the anode rail of a slot (toward the back edge from the slot centre)."""
    return led_site_x(slot_index) - constants.RAIL_OFFSET_X


def cathode_rail_x(slot_index: int) -> float:
    """Board frame x of the cathode rail of a slot."""
    return led_site_x(slot_index) + constants.RAIL_OFFSET_X


def led_board_cavity_region() -> models.Rect:
    """Board frame region under the LED cavities of an LED board (nothing but LEDs and resistors may be there)."""
    board = models.LedBoardId.A
    board_cavities = floor.cavities()[: constants.SLOTS_PER_BOARD]
    first = frames.row_to_board(board, models.BoardPoint(x=board_cavities[0].x_span.start, y=board_cavities[0].y_span.start))
    last = frames.row_to_board(board, models.BoardPoint(x=board_cavities[-1].x_span.end, y=board_cavities[-1].y_span.end))
    return models.Rect(
        x_span=models.Span(start=first.x, end=last.x), y_span=models.Span(start=first.y, end=last.y)
    )


def charlieplex_groups() -> list[models.CharlieplexGroup]:
    """Anode and cathode line for each slot; the 12 groups are the 12 ordered line pairs."""
    groups: list[models.CharlieplexGroup] = []
    for slot_index in range(constants.SLOTS_PER_BOARD):
        anode = slot_index // (constants.CHARLIEPLEX_LINE_COUNT - 1)
        remaining = [line for line in range(constants.CHARLIEPLEX_LINE_COUNT) if line != anode]
        cathode = remaining[slot_index % (constants.CHARLIEPLEX_LINE_COUNT - 1)]
        groups.append(
            models.CharlieplexGroup(
                slot_index=slot_index,
                anode_line=line_net(anode),
                cathode_line=line_net(cathode),
            )
        )
    return groups


def edge_pad_x_span(edge: models.PadEdge) -> models.Span:
    """Extent along x (LED board frame) of the solder pads on the given short edge (all on the back layer)."""
    if edge == models.PadEdge.BACK:
        start = constants.EDGE_PAD_PULLBACK
        return models.Span(start=start, end=start + constants.EDGE_PAD_LENGTH)
    end = constants.LED_BOARD_LENGTH - constants.EDGE_PAD_PULLBACK
    return models.Span(start=end - constants.EDGE_PAD_LENGTH, end=end)


def edge_pads() -> list[models.EdgePad]:
    """The 12 solder pads of an LED board, all on the back layer: eight at the back end, four at the front end.

    The back-end pads run from +y to -y as L0, P0, L1, P1, L2, P2, L3, P3. The front-end pad Pk lies at the y of the
    back-end pad Lk.
    """
    pads = [
        _pad(net, pad_y, models.PadEdge.BACK)
        for net, pad_y in zip(constants.BACK_END_PAD_NAMES, constants.EDGE_PAD_Y_POSITIONS, strict=True)
    ]
    for net in constants.FRONT_END_PAD_NAMES:
        pads.append(_pad(net, _back_end_pad_y(own_line_of(net)), models.PadEdge.FRONT))
    return pads


def edge_pad_row_x_span(board: models.LedBoardId, edge: models.PadEdge) -> models.Span:
    """Extent along row X of the pads of the given edge of the given board."""
    span = edge_pad_x_span(edge)
    origin = frames.led_board_origin_x(board)
    return models.Span(start=origin + span.start, end=origin + span.end)


def mount_holes() -> list[models.MountingHole]:
    """The six mounting holes of an LED board in its frame: x = 9.9, 59.9, 109.9, y = -20 and +20 from the centreline.

    They are at cell boundaries, ``LED_SCREW_CELLS`` cells from the board's first cell, inside the ribs of the tray.
    """
    return [
        models.MountingHole(
            center=models.BoardPoint(x=cell * constants.SLOT_PITCH - constants.LED_BOARD_END_INSET, y=sign * constants.LED_SCREW_Y),
            diameter=constants.MOUNT_HOLE_DIAMETER,
            front_keepout_radius=constants.LED_HOLE_FRONT_KEEPOUT_RADIUS,
            back_keepout_radius=constants.LED_HOLE_BACK_KEEPOUT_RADIUS,
        )
        for cell in constants.LED_SCREW_CELLS
        for sign in (-1.0, 1.0)
    ]


def rail_to_pad_gap() -> float:
    """Gap along x between a rail and the pads of its slot's parts (pads lie along the slot centre line)."""
    return (constants.RAIL_OFFSET_X - constants.RAIL_WIDTH / 2) - constants.CHIP_0603_PAD_WIDTH / 2


def rail_via_to_pad_gap() -> float:
    """Gap along x between a rail via and the pads of its slot's parts."""
    return (constants.RAIL_OFFSET_X - constants.VIA_DIAMETER / 2) - constants.CHIP_0603_PAD_WIDTH / 2


def seam_pad_gap() -> float:
    """Gap along X across the seam between the front-end pads of board A and the back-end pads of board B (0.8)."""
    end_of_a = edge_pad_row_x_span(models.LedBoardId.A, models.PadEdge.FRONT).end
    start_of_b = edge_pad_row_x_span(models.LedBoardId.B, models.PadEdge.BACK).start
    return start_of_b - end_of_a


def seam_link_ys() -> list[float]:
    """Row Y of the four seam links: the y of the front-end pads of board A (+8.89, +3.81, -1.27, -6.35)."""
    return [pad.y for pad in edge_pads() if pad.edge == models.PadEdge.FRONT]


def seam_links() -> list[models.Box]:
    """The four solder links across the seam, on the back faces of the boards, centred on the seam (row frame)."""
    top = constants.LED_BOARD_BOTTOM_Z - constants.PAD_MODEL_THICKNESS
    return [
        models.Box(
            x_span=models.Span(
                start=frames.seam_x() - constants.SEAM_LINK_LENGTH / 2, end=frames.seam_x() + constants.SEAM_LINK_LENGTH / 2
            ),
            y_span=models.Span(start=link_y - constants.SEAM_LINK_WIDTH / 2, end=link_y + constants.SEAM_LINK_WIDTH / 2),
            z_span=models.Span(start=top - constants.SEAM_LINK_HEIGHT, end=top),
        )
        for link_y in seam_link_ys()
    ]


###### PRIVATE ######


def _back_end_pad_y(net: str) -> float:
    return constants.EDGE_PAD_Y_POSITIONS[constants.BACK_END_PAD_NAMES.index(net)]


def _pad(net: str, pad_y: float, edge: models.PadEdge) -> models.EdgePad:
    return models.EdgePad(net=net, y=pad_y, edge=edge, side=models.BoardSide.BACK, x_span=edge_pad_x_span(edge))


def _board_rect(center: models.BoardPoint, size_x: float, size_y: float) -> models.Rect:
    return models.Rect(
        x_span=models.Span(start=center.x - size_x / 2, end=center.x + size_x / 2),
        y_span=models.Span(start=center.y - size_y / 2, end=center.y + size_y / 2),
    )


def _row_rect(board: models.LedBoardId, rect: models.Rect) -> models.Rect:
    first = frames.board_to_row(board, models.BoardPoint(x=rect.x_span.start, y=rect.y_span.start))
    second = frames.board_to_row(board, models.BoardPoint(x=rect.x_span.end, y=rect.y_span.end))
    return models.Rect(
        x_span=models.Span(start=min(first.x, second.x), end=max(first.x, second.x)),
        y_span=models.Span(start=min(first.y, second.y), end=max(first.y, second.y)),
    )


def _boxes_of_kind(kind: models.ChipKind) -> list[models.ComponentBox]:
    return [
        box for led_board in (models.LedBoardId.A, models.LedBoardId.B) for box in component_boxes(led_board) if box.kind == kind
    ]
