"""
The screw joint of the back and the middle piece of the controller tray, in the tray's row frame: two M2 screws along X
from the compartment of the controller board through the panel into heat-set inserts in two bosses on the inner faces of
the side walls of the middle piece.

The screws are reached from the back end of the tray with the controller board mounted: they lie above its top edge.
"""

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, controller_tray, floor


def screw_positions() -> list[models.CrossPoint]:
    """(Y, Z) of the axes of the two screws, +Y first."""
    return [
        models.CrossPoint(row_y=sign * constants.CONTROLLER_JOINT_SCREW_Y, row_z=constants.CONTROLLER_JOINT_SCREW_Z)
        for sign in (1.0, -1.0)
    ]


def seat_x() -> float:
    """X of the seats of the screw heads: the back face of the panel (9.95)."""
    return compartment.compartment_wall_span().start


def counterbores() -> list[models.Cylinder]:
    """The bores for the heads and the screwdriver, from the back end of the tray to the back face of the panel."""
    span = models.Span(start=constants.TRAY_START_X, end=seat_x())
    return _rods(constants.CONTROLLER_JOINT_COUNTERBORE_DIAMETER, span)


def clearance_holes() -> list[models.Cylinder]:
    """The holes through the panel for the screws."""
    return _rods(constants.MOUNT_HOLE_DIAMETER, compartment.compartment_wall_span())


def boss_x_span() -> models.Span:
    """X extent of the two insert bosses (11.65 to 15.65)."""
    start = controller_tray.card_part_start_x()
    return models.Span(start=start, end=start + constants.CONTROLLER_JOINT_BOSS_LENGTH)


def boss_inner_y() -> float:
    """Distance from the centreline of the faces of the bosses that look toward it (25.4)."""
    return constants.CONTROLLER_JOINT_SCREW_Y - constants.INSERT_HOLE_DIAMETER / 2 - constants.CONTROLLER_JOINT_BOSS_WALL


def boss_bottom_z() -> float:
    """Z of the underside of a boss at its face toward the centreline (46.8); from there it falls at 45 degrees to the
    side wall."""
    return constants.CONTROLLER_JOINT_SCREW_Z - constants.INSERT_HOLE_DIAMETER / 2 - constants.CONTROLLER_JOINT_BOSS_FLOOR


def bosses() -> list[models.CrossPrism]:
    """The two insert bosses on the side walls of the middle piece, +Y first, as (Y, Z) outlines with their 45 degree
    undersides."""
    wall = floor.inner_half_width()
    inner, bottom = boss_inner_y(), boss_bottom_z()
    outline = [
        (wall, bottom - (wall - inner)),
        (wall, controller_tray.deck_seat_z()),
        (inner, controller_tray.deck_seat_z()),
        (inner, bottom),
    ]
    return [
        models.CrossPrism(
            profile=[models.CrossPoint(row_y=sign * row_y, row_z=row_z) for row_y, row_z in outline],
            x_span=boss_x_span(),
        )
        for sign in (1.0, -1.0)
    ]


def insert_holes() -> list[models.Cylinder]:
    """The holes for the inserts, from the back faces of the bosses."""
    start = controller_tray.card_part_start_x()
    return _rods(constants.INSERT_HOLE_DIAMETER, models.Span(start=start, end=start + constants.LED_INSERT_HOLE_DEPTH))


def inserts() -> list[models.Cylinder]:
    """The two installed inserts, flush with the back faces of the bosses."""
    start = controller_tray.card_part_start_x()
    return _rods(constants.INSERT_HOLE_DIAMETER, models.Span(start=start, end=start + constants.INSERT_LENGTH))


def screw_shafts() -> list[models.Cylinder]:
    """The shafts of the two screws."""
    return _rods(constants.SCREW_DIAMETER, models.Span(start=seat_x(), end=seat_x() + constants.SCREW_LENGTH))


def screw_heads() -> list[models.Cylinder]:
    """The heads of the two screws, against the back face of the panel."""
    span = models.Span(start=seat_x() - constants.SCREW_HEAD_HEIGHT, end=seat_x())
    return _rods(constants.SCREW_HEAD_DIAMETER, span)


def insert_engagement() -> float:
    """Length of each screw that lies in its insert (2.3)."""
    tip = seat_x() + constants.SCREW_LENGTH
    insert = inserts()[0].x_span
    return min(tip, insert.end) - insert.start


def head_cover() -> float:
    """Thickness of the panel under a screw head (1.6)."""
    return controller_tray.panel_x() - seat_x()


###### PRIVATE ######


def _rods(diameter: float, x_span: models.Span) -> list[models.Cylinder]:
    return [floor.row_cylinder(diameter, x_span, position.row_y, position.row_z) for position in screw_positions()]
