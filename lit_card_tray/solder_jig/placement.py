"""
Where the boards and their chain connectors lie in the jig frame.

A board lies component side down with its back face up, so its x runs toward -x of the jig. Blocks in the jig frame use
``models.Box``, the three-span block that the layout uses for the row frame.
"""

from lit_card_tray import constants, models
from lit_card_tray.layout import controller_tray, driver, frames
from lit_card_tray.mechanical import models as mech_models


def board_origin_x(position: int) -> float:
    """Jig x of the board edge with the pin header end (board x = DRIVER_BOARD_WIDTH) of a board position."""
    return constants.SOLDER_JIG_BASE_MARGIN + position * constants.ROW_PITCH


def board_face_z() -> float:
    """Jig z of the component face of both boards: the tops of the posts."""
    return constants.SOLDER_JIG_BASE_THICKNESS + constants.SOLDER_JIG_POST_HEIGHT


def to_jig(position: int, point: models.BoardPoint) -> models.BoardPoint:
    """Convert a driver board frame point of the board in a position to the jig's plan."""
    return models.BoardPoint(
        x=board_origin_x(position) + constants.DRIVER_BOARD_WIDTH - point.x,
        y=constants.SOLDER_JIG_BASE_MARGIN + point.y,
    )


def board_rect(position: int, x_span: models.Span, y_span: models.Span) -> models.Rect:
    """A rectangle given in the driver board frame, in the jig's plan."""
    first = to_jig(position, models.BoardPoint(x=x_span.start, y=y_span.start))
    second = to_jig(position, models.BoardPoint(x=x_span.end, y=y_span.end))
    return models.Rect(
        x_span=models.Span(start=min(first.x, second.x), end=max(first.x, second.x)),
        y_span=models.Span(start=min(first.y, second.y), end=max(first.y, second.y)),
    )


def row_box(position: int, box: models.Box) -> models.Box:
    """A block of the row frame that belongs to the driver board (as the layout gives the chain connectors), in the jig
    frame. What stands on the component face points down."""
    first = frames.row_to_driver_board(models.CrossPoint(row_y=box.y_span.start, row_z=box.z_span.start))
    second = frames.row_to_driver_board(models.CrossPoint(row_y=box.y_span.end, row_z=box.z_span.end))
    plan = board_rect(
        position,
        models.Span(start=min(first.x, second.x), end=max(first.x, second.x)),
        models.Span(start=min(first.y, second.y), end=max(first.y, second.y)),
    )
    face_x = frames.driver_face_x(models.BoardSide.FRONT)
    return models.Box(
        x_span=plan.x_span,
        y_span=plan.y_span,
        z_span=models.Span(
            start=board_face_z() - (face_x - box.x_span.start), end=board_face_z() - (face_x - box.x_span.end)
        ),
    )


def chain_body_box(position: int, kind: models.ChainConnectorKind) -> models.Box:
    """The body of a chain connector of the board in a position."""
    return row_box(position, driver.chain_body(kind))


def header_pin_boxes(position: int) -> list[models.Box]:
    """The six pins of the pin header of the board in a position, beyond its body."""
    return [row_box(position, pin) for pin in driver.chain_header_pins()]


def programming_header_boxes(position: int) -> list[models.Box]:
    """The body and the pins of J3 of a controller board in a position, as the layout of the controller tray gives them."""
    header = [controller_tray.program_header_body(), *controller_tray.program_header_pins()]
    return [row_box(position, box) for box in header]


def component_box(position: int, component: mech_models.DriverComponent) -> models.Box:
    """A component of the component face of the board in a position."""
    plan = board_rect(
        position,
        models.Span(start=component.center_x - component.size_x / 2, end=component.center_x + component.size_x / 2),
        models.Span(start=component.center_y - component.size_y / 2, end=component.center_y + component.size_y / 2),
    )
    return models.Box(
        x_span=plan.x_span,
        y_span=plan.y_span,
        z_span=models.Span(start=board_face_z() - component.height, end=board_face_z()),
    )
