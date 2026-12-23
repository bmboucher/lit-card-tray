"""Placement of the two LED boards and of the driver board in the row frame, and the frame conversions."""

from lit_card_tray import constants, models


def row_slot_index(board: models.LedBoardId, slot_index: int) -> int:
    """Row slot number (counted from the driver end) of a slot of the given board."""
    return _board_index(board) * constants.SLOTS_PER_BOARD + slot_index


def cells_end_x() -> float:
    """Row-frame X where the last cell ends."""
    return constants.ROW_CELLS_START_X + constants.SLOTS_PER_ROW * constants.SLOT_PITCH


def seam_x() -> float:
    """Row-frame X of the seam between the two LED boards, the boundary between cells 11 and 12 (166.0)."""
    return constants.ROW_CELLS_START_X + constants.SLOTS_PER_BOARD * constants.SLOT_PITCH


def led_board_origin_x(board: models.LedBoardId) -> float:
    """Row-frame X of the back edge (board x = 0) of an LED board: the start of its 12 cells plus the end inset."""
    first_cell_x = constants.ROW_CELLS_START_X + _board_index(board) * constants.SLOTS_PER_BOARD * constants.SLOT_PITCH
    return first_cell_x + constants.LED_BOARD_END_INSET


def board_to_row(board: models.LedBoardId, point: models.BoardPoint) -> models.BoardPoint:
    """Convert an LED board frame point to the row frame (a translation: Y equals the board y)."""
    return models.BoardPoint(x=led_board_origin_x(board) + point.x, y=point.y)


def row_to_board(board: models.LedBoardId, point: models.BoardPoint) -> models.BoardPoint:
    """Convert a row-frame point to the frame of the given LED board (inverse of ``board_to_row``)."""
    return models.BoardPoint(x=point.x - led_board_origin_x(board), y=point.y)


def led_board_x_span(board: models.LedBoardId) -> models.Span:
    """X extent of an LED board in the row frame."""
    start = led_board_origin_x(board)
    return models.Span(start=start, end=start + constants.LED_BOARD_LENGTH)


def led_board_y_span() -> models.Span:
    """Y extent of an LED board in the row frame, symmetric about the centreline."""
    return models.Span(start=-constants.LED_BOARD_WIDTH / 2, end=constants.LED_BOARD_WIDTH / 2)


def led_board_z_span() -> models.Span:
    """Z extent of an LED board in the row frame (underside to top, 4.0 to 5.6)."""
    return models.Span(
        start=constants.LED_BOARD_BOTTOM_Z, end=constants.LED_BOARD_BOTTOM_Z + constants.LED_BOARD_THICKNESS
    )


def led_board_box(board: models.LedBoardId) -> models.Box:
    """The LED board as a block in the row frame."""
    return models.Box(x_span=led_board_x_span(board), y_span=led_board_y_span(), z_span=led_board_z_span())


def driver_face_x(side: models.BoardSide) -> float:
    """Row-frame X of a face of the driver board: the component face (FRONT, 6.85) or the back face on the lugs (BACK, 8.45)."""
    if side == models.BoardSide.BACK:
        return constants.DRIVER_BOARD_BACK_X
    return constants.DRIVER_BOARD_BACK_X - constants.DRIVER_BOARD_THICKNESS


def driver_board_to_row(point: models.BoardPoint) -> models.CrossPoint:
    """Convert a driver board frame point to row Y and Z: Y = width / 2 - x and Z = bottom Z + y."""
    return models.CrossPoint(
        row_y=constants.DRIVER_BOARD_WIDTH / 2 - point.x, row_z=constants.DRIVER_BOARD_BOTTOM_Z + point.y
    )


def row_to_driver_board(point: models.CrossPoint) -> models.BoardPoint:
    """Convert row Y and Z to the driver board frame (inverse of ``driver_board_to_row``)."""
    return models.BoardPoint(
        x=constants.DRIVER_BOARD_WIDTH / 2 - point.row_y, y=point.row_z - constants.DRIVER_BOARD_BOTTOM_Z
    )


def driver_board_box() -> models.Box:
    """The driver board body (without parts) as a block in the row frame."""
    return models.Box(
        x_span=models.Span(start=driver_face_x(models.BoardSide.FRONT), end=driver_face_x(models.BoardSide.BACK)),
        y_span=models.Span(start=-constants.DRIVER_BOARD_WIDTH / 2, end=constants.DRIVER_BOARD_WIDTH / 2),
        z_span=models.Span(
            start=constants.DRIVER_BOARD_BOTTOM_Z, end=constants.DRIVER_BOARD_BOTTOM_Z + constants.DRIVER_BOARD_HEIGHT
        ),
    )


def driver_part_envelope_box() -> models.Box:
    """Envelope of the tallest parts on the driver board's component side, over the whole board face."""
    board = driver_board_box()
    front = board.x_span.start
    return models.Box(
        x_span=models.Span(start=front - constants.DRIVER_COMPONENT_HEIGHT, end=front),
        y_span=board.y_span,
        z_span=board.z_span,
    )


###### PRIVATE ######


def _board_index(board: models.LedBoardId) -> int:
    return 0 if board == models.LedBoardId.A else 1
