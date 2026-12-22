"""The driver board: its mounting holes, the J4 link pads and the two chain connectors, in its own frame and in the row frame."""

from lit_card_tray import constants, models
from lit_card_tray.layout import floor, frames


def mount_holes() -> list[models.MountingHole]:
    """The four mounting holes in the driver board frame, bottom pair first (3.5, 3.5), (58.9, 3.5), (3.5, 36.5), (58.9, 36.5)."""
    back_radius = constants.MOUNT_HOLE_DIAMETER / 2 + constants.DRIVER_HOLE_BACK_WALL_CLEARANCE
    return [
        models.MountingHole(
            center=models.BoardPoint(x=hole_x, y=hole_y),
            diameter=constants.MOUNT_HOLE_DIAMETER,
            front_keepout_radius=constants.DRIVER_HOLE_FRONT_KEEPOUT_RADIUS,
            back_keepout_radius=back_radius,
        )
        for hole_y in (constants.DRIVER_HOLE_INSET, constants.DRIVER_BOARD_HEIGHT - constants.DRIVER_HOLE_INSET)
        for hole_x in (constants.DRIVER_HOLE_INSET, constants.DRIVER_BOARD_WIDTH - constants.DRIVER_HOLE_INSET)
    ]


def mount_hole_row_positions() -> list[models.CrossPoint]:
    """The row-frame Y and Z of the four mounting holes (+-27.7 and 9.6 or 42.6), in the order of ``mount_holes``."""
    return [frames.driver_board_to_row(hole.center) for hole in mount_holes()]


def link_pad_z_span() -> models.Span:
    """Row-frame Z extent of the J4 pads: ``DRIVER_LINK_PAD_DIAMETER`` high, centred ``DRIVER_LINK_HOLE_HEIGHT`` above the board's bottom edge."""
    center = constants.DRIVER_BOARD_BOTTOM_Z + constants.DRIVER_LINK_HOLE_HEIGHT
    half = constants.DRIVER_LINK_PAD_DIAMETER / 2
    return models.Span(start=center - half, end=center + half)


def link_pads() -> list[models.DriverLinkPad]:
    """The eight J4 plated holes of the driver board, in increasing board x: L0, P0, L1, P1, L2, P2, L3, P3.

    Each pad is at the row Y of the back-end pad of the same name on LED board A.
    """
    pads: list[models.DriverLinkPad] = []
    for net, row_y in zip(constants.BACK_END_PAD_NAMES, constants.EDGE_PAD_Y_POSITIONS, strict=True):
        board_point = frames.row_to_driver_board(models.CrossPoint(row_y=row_y, row_z=link_pad_z_span().start))
        pads.append(
            models.DriverLinkPad(net=net, board_x=board_point.x, row_y=row_y, row_z_span=link_pad_z_span())
        )
    return pads


def chain_pins(kind: models.ChainConnectorKind) -> list[models.ChainPin]:
    """The six holes of a chain connector, pin 1 (the top pin) first, in the driver board frame and in the row frame.

    All holes of one connector are in one column of the board (``CHAIN_SOCKET_ROW_X`` or ``CHAIN_HEADER_ROW_X``) and
    ``CHAIN_PIN_PITCH`` apart, centred on ``CHAIN_CENTER_Y``.
    """
    column_x = constants.CHAIN_SOCKET_ROW_X if kind == models.ChainConnectorKind.SOCKET else constants.CHAIN_HEADER_ROW_X
    top_y = constants.CHAIN_CENTER_Y + (constants.CHAIN_PIN_COUNT - 1) / 2 * constants.CHAIN_PIN_PITCH
    pins: list[models.ChainPin] = []
    for index, net in enumerate(constants.CHAIN_PIN_NETS):
        center = models.BoardPoint(x=column_x, y=top_y - index * constants.CHAIN_PIN_PITCH)
        position = frames.driver_board_to_row(center)
        pins.append(
            models.ChainPin(
                kind=kind, number=index + 1, net=net, center=center, row_y=position.row_y, row_z=position.row_z
            )
        )
    return pins


def chain_body(kind: models.ChainConnectorKind) -> models.Box:
    """The body of a chain connector as a block in the row frame (it stands on the component face, toward -X)."""
    column_x = _chain_body_board_x(kind)
    first = frames.driver_board_to_row(models.BoardPoint(x=column_x.start, y=constants.CHAIN_CENTER_Y))
    last = frames.driver_board_to_row(models.BoardPoint(x=column_x.end, y=constants.CHAIN_CENTER_Y))
    component_x = frames.driver_face_x(models.BoardSide.FRONT)
    half_length = constants.CHAIN_PIN_COUNT * constants.CHAIN_PIN_PITCH / 2
    center_z = first.row_z
    return models.Box(
        x_span=models.Span(start=component_x - constants.CHAIN_BODY_HEIGHT, end=component_x),
        y_span=models.Span(start=min(first.row_y, last.row_y), end=max(first.row_y, last.row_y)),
        z_span=models.Span(start=center_z - half_length, end=center_z + half_length),
    )


def chain_header_pins() -> list[models.Box]:
    """The six pins of the pin header beyond its body, pin 1 first, as square blocks in the row frame."""
    body = chain_body(models.ChainConnectorKind.HEADER)
    axis_x = frames.driver_face_x(models.BoardSide.FRONT) - constants.CHAIN_PIN_AXIS_HEIGHT
    half_width = constants.CHAIN_HEADER_PIN_WIDTH / 2
    return [
        models.Box(
            x_span=models.Span(start=axis_x - half_width, end=axis_x + half_width),
            y_span=models.Span(start=body.y_span.start - constants.CHAIN_HEADER_PIN_LENGTH, end=body.y_span.start),
            z_span=models.Span(start=pin.row_z - half_width, end=pin.row_z + half_width),
        )
        for pin in chain_pins(models.ChainConnectorKind.HEADER)
    ]


def chain_joints(kind: models.ChainConnectorKind) -> list[models.Cylinder]:
    """The room for the six solder joints of a chain connector behind the board: cylinders along X from the back face."""
    back_x = frames.driver_face_x(models.BoardSide.BACK)
    x_span = models.Span(start=back_x, end=back_x + constants.CHAIN_JOINT_LENGTH)
    return [
        floor.row_cylinder(2 * constants.CHAIN_JOINT_RADIUS, x_span, pin.row_y, pin.row_z) for pin in chain_pins(kind)
    ]


def chain_mating_face_y(kind: models.ChainConnectorKind) -> float:
    """Row-frame Y of the face where a chain connector mates: the entry face of the socket, the body face of the header."""
    body = chain_body(kind)
    return body.y_span.end if kind == models.ChainConnectorKind.SOCKET else body.y_span.start


def chain_face_recess(kind: models.ChainConnectorKind) -> float:
    """How far the mating face of a chain connector is inside the side face of the tray (negative when it stands out of it,
    as the entry face of the socket does)."""
    return floor.half_width() - abs(chain_mating_face_y(kind))


def chain_socket_protrusion() -> float:
    """How far the entry face of the socket stands out of the side face of the tray."""
    return -chain_face_recess(models.ChainConnectorKind.SOCKET)


def chain_pin_protrusion() -> float:
    """How far the pins of the pin header reach beyond the side face of the tray."""
    pins = chain_header_pins()
    return max(abs(pin.y_span.start) for pin in pins) - floor.half_width()


def chain_face_gap(tray_gap: float) -> float:
    """Distance between the body face of the pin header of one row and the entry face of the socket of the next row, for
    trays ``tray_gap`` apart (the rows are ``TRAY_WIDTH + tray_gap`` apart)."""
    pitch = constants.TRAY_WIDTH + tray_gap
    header_face = chain_mating_face_y(models.ChainConnectorKind.HEADER)
    socket_face = chain_mating_face_y(models.ChainConnectorKind.SOCKET)
    return header_face - (socket_face - pitch)


def chain_engagement(tray_gap: float) -> float:
    """Length of pin inside the socket for trays ``tray_gap`` apart."""
    return constants.CHAIN_HEADER_PIN_LENGTH - chain_face_gap(tray_gap)


def chain_header_body_support() -> float:
    """How much of the depth of the pin header body lies on the board (the rest hangs over the edge)."""
    return constants.DRIVER_BOARD_WIDTH - _chain_body_board_x(models.ChainConnectorKind.HEADER).start


###### PRIVATE ######


def _chain_body_board_x(kind: models.ChainConnectorKind) -> models.Span:
    """Driver board x extent of the body of a chain connector."""
    if kind == models.ChainConnectorKind.SOCKET:
        end = constants.CHAIN_SOCKET_ROW_X - constants.CHAIN_SOCKET_BODY_OFFSET
        return models.Span(start=end - constants.CHAIN_SOCKET_BODY_DEPTH, end=end)
    start = constants.CHAIN_HEADER_ROW_X + constants.CHAIN_HEADER_BODY_OFFSET
    return models.Span(start=start, end=start + constants.CHAIN_HEADER_BODY_DEPTH)
