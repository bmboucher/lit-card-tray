"""The M2 screws and heat-set inserts that hold the three kinds of board: 12 for the LED boards, 4 for the driver board."""

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, controller_joint, floor, frames, powerboost


def led_board_fasteners() -> list[models.Fastener]:
    """The 12 vertical fasteners of the LED boards, board A first, in the order of ``floor.led_insert_holes``.

    The insert is pressed into its hole from below, flush with the body underside. The screw comes from below, its head
    against the underside of the board, and passes through the board into the insert.
    """
    return [
        _led_fastener(board, hole)
        for board in (models.LedBoardId.A, models.LedBoardId.B)
        for hole in floor.led_insert_holes_of(board)
    ]


def driver_board_fasteners() -> list[models.Fastener]:
    """The four horizontal fasteners of the driver board, in the order of the driver board's mounting holes.

    The insert is pressed into the lug from the back (-X), flush with the lug face. The screw comes from the back, its head
    against the component face of the board, and passes through the board into the insert.
    """
    component_x = frames.driver_face_x(models.BoardSide.FRONT)
    back_x = frames.driver_face_x(models.BoardSide.BACK)
    result: list[models.Fastener] = []
    for hole in compartment.driver_screw_holes():
        row_y = hole.y_span.start
        row_z = hole.z_span.start
        result.append(
            models.Fastener(
                purpose=models.FastenerPurpose.DRIVER_BOARD,
                board=None,
                hole=hole,
                insert=floor.row_cylinder(
                    hole.diameter,
                    models.Span(start=back_x, end=back_x + constants.INSERT_LENGTH),
                    row_y,
                    row_z,
                ),
                shaft=floor.row_cylinder(
                    constants.SCREW_DIAMETER,
                    models.Span(start=component_x, end=component_x + constants.SCREW_LENGTH),
                    row_y,
                    row_z,
                ),
                head=floor.row_cylinder(
                    constants.SCREW_HEAD_DIAMETER,
                    models.Span(start=component_x - constants.SCREW_HEAD_HEIGHT, end=component_x),
                    row_y,
                    row_z,
                ),
            )
        )
    return result


def fasteners() -> list[models.Fastener]:
    """All 16 fasteners: the LED board screws, then the driver board screws."""
    return [*led_board_fasteners(), *driver_board_fasteners()]


def powerboost_fasteners() -> list[models.Fastener]:
    """The four fasteners of the PowerBoost in the controller tray: inserts in its bosses and lugs, screws from the front,
    the upper two first."""
    return [
        models.Fastener(purpose=models.FastenerPurpose.POWERBOOST, board=None, hole=hole, insert=insert, shaft=shaft, head=head)
        for hole, insert, shaft, head in zip(
            powerboost.insert_holes(), powerboost.inserts(), powerboost.screw_shafts(), powerboost.screw_heads(), strict=True
        )
    ]


def controller_joint_fasteners() -> list[models.Fastener]:
    """The four fasteners that join the back and the middle piece of the controller tray: the upper two along X, then the
    two from below, +Y first in each pair."""
    holes = [*controller_joint.insert_holes(), *controller_joint.lower_insert_holes()]
    inserts = [*controller_joint.inserts(), *controller_joint.lower_inserts()]
    shafts = [*controller_joint.screw_shafts(), *controller_joint.lower_screw_shafts()]
    heads = [*controller_joint.screw_heads(), *controller_joint.lower_screw_heads()]
    return [
        models.Fastener(purpose=models.FastenerPurpose.CONTROLLER_JOINT, board=None, hole=hole, insert=insert, shaft=shaft, head=head)
        for hole, insert, shaft, head in zip(holes, inserts, shafts, heads, strict=True)
    ]


###### PRIVATE ######


def _led_fastener(board: models.LedBoardId, hole: models.Cylinder) -> models.Fastener:
    position_x = hole.x_span.start
    position_y = hole.y_span.start
    underside = constants.BODY_BOTTOM_Z
    board_bottom = constants.LED_BOARD_BOTTOM_Z
    return models.Fastener(
        purpose=models.FastenerPurpose.LED_BOARD,
        board=board,
        hole=hole,
        insert=floor.vertical_cylinder(
            hole.diameter,
            position_x,
            position_y,
            models.Span(start=underside, end=underside + constants.INSERT_LENGTH),
        ),
        shaft=floor.vertical_cylinder(
            constants.SCREW_DIAMETER,
            position_x,
            position_y,
            models.Span(start=board_bottom, end=board_bottom + constants.SCREW_LENGTH),
        ),
        head=floor.vertical_cylinder(
            constants.SCREW_HEAD_DIAMETER,
            position_x,
            position_y,
            models.Span(start=board_bottom - constants.LED_SCREW_HEAD_MEASURED_HEIGHT, end=board_bottom),
        ),
    )
