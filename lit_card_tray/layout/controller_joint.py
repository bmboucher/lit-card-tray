"""
The screw joint of the back and the middle piece of the controller tray, in the tray's row frame: two M2 screws along X
from the compartment of the controller board through the panel into heat-set inserts in two bosses on the inner faces of
the side walls of the middle piece, and two vertical M2 screws from below through pads of the middle piece into heat-set
inserts in two lugs of the back piece in front of the panel.

The upper screws are reached from the back end of the tray with the controller board mounted: they lie above its top
edge. The lower screws are reached from below, with the tray out of the box.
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


def clearance_holes() -> list[models.Cylinder]:
    """The holes through the panel for the screws."""
    return _rods(constants.MOUNT_HOLE_DIAMETER, compartment.compartment_wall_span())


def boss_x_span() -> models.Span:
    """X extent of the two insert bosses (11.65 to 15.65)."""
    start = controller_tray.card_part_start_x()
    return models.Span(start=start, end=start + constants.CONTROLLER_JOINT_BOSS_LENGTH)


def boss_inner_y() -> float:
    """Distance from the centreline of the faces of the bosses that look toward it (25.55)."""
    return constants.CONTROLLER_JOINT_SCREW_Y - constants.INSERT_HOLE_DIAMETER_HORIZONTAL / 2 - constants.CONTROLLER_JOINT_BOSS_WALL


def boss_bottom_z() -> float:
    """Z of the underside of a boss at its face toward the centreline (46.95); from there it falls at 45 degrees to the
    side wall."""
    return constants.CONTROLLER_JOINT_SCREW_Z - constants.INSERT_HOLE_DIAMETER_HORIZONTAL / 2 - constants.CONTROLLER_JOINT_BOSS_FLOOR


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
    return _rods(constants.INSERT_HOLE_DIAMETER_HORIZONTAL, models.Span(start=start, end=start + constants.LED_INSERT_HOLE_DEPTH))


def inserts() -> list[models.Cylinder]:
    """The two installed inserts, flush with the back faces of the bosses."""
    start = controller_tray.card_part_start_x()
    return _rods(constants.INSERT_HOLE_DIAMETER_HORIZONTAL, models.Span(start=start, end=start + constants.INSERT_LENGTH))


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


#### Lower joint ####


def lower_screw_x() -> float:
    """X of the axes of the two lower screws (15.2)."""
    return controller_tray.panel_x() + constants.CONTROLLER_LOWER_JOINT_SCREW_OFFSET


def lower_lug_underside_z() -> float:
    """Z of the underside of the two lugs of the back piece (3.3)."""
    return constants.CONTROLLER_LOWER_JOINT_PAD_TOP_Z + constants.CONTROLLER_SEAM_GAP


def lower_lugs() -> list[models.Prism]:
    """The two lugs of the back piece that take the lower inserts, +Y first: in front of the panel, their tops falling at
    45 degrees from the panel to the free end."""
    panel, bottom = controller_tray.panel_x(), lower_lug_underside_z()
    end = panel + constants.CONTROLLER_LOWER_JOINT_LUG_LENGTH
    tip_top = bottom + constants.CONTROLLER_LOWER_JOINT_LUG_TIP_HEIGHT
    profile = [
        models.ProfilePoint(x=panel, z=bottom),
        models.ProfilePoint(x=end, z=bottom),
        models.ProfilePoint(x=end, z=tip_top),
        models.ProfilePoint(x=panel, z=tip_top + constants.CONTROLLER_LOWER_JOINT_LUG_LENGTH),
    ]
    return [models.Prism(profile=profile, y_span=span) for span in _lower_y_spans()]


def lower_pads() -> list[models.Box]:
    """The two pads of the middle piece under the lugs, +Y first, from the floor level of the box up."""
    end = controller_tray.panel_x() + constants.CONTROLLER_LOWER_JOINT_LUG_LENGTH
    x_span = models.Span(start=controller_tray.card_part_start_x(), end=end)
    z_span = models.Span(start=constants.BOX_FLOOR_Z, end=constants.CONTROLLER_LOWER_JOINT_PAD_TOP_Z)
    return [models.Box(x_span=x_span, y_span=span, z_span=z_span) for span in _lower_y_spans()]


def lower_insert_holes() -> list[models.Cylinder]:
    """The holes for the inserts, up into the lugs from their underside."""
    bottom = lower_lug_underside_z()
    span = models.Span(start=bottom, end=bottom + constants.LED_INSERT_HOLE_DEPTH)
    return _lower_rods(constants.INSERT_HOLE_DIAMETER_VERTICAL, span)


def lower_inserts() -> list[models.Cylinder]:
    """The two installed lower inserts, flush with the underside of the lugs."""
    bottom = lower_lug_underside_z()
    return _lower_rods(constants.INSERT_HOLE_DIAMETER_VERTICAL, models.Span(start=bottom, end=bottom + constants.INSERT_LENGTH))


def lower_head_recesses() -> list[models.Cylinder]:
    """The recesses in the underside of the middle piece for the heads of the lower screws."""
    span = models.Span(start=constants.BOX_FLOOR_Z, end=constants.CONTROLLER_LOWER_JOINT_HEAD_RECESS_DEPTH)
    return _lower_rods(constants.CONTROLLER_JOINT_COUNTERBORE_DIAMETER, span)


def lower_clearance_holes() -> list[models.Cylinder]:
    """The holes through the pads for the lower screws."""
    span = models.Span(start=constants.BOX_FLOOR_Z, end=constants.CONTROLLER_LOWER_JOINT_PAD_TOP_Z)
    return _lower_rods(constants.MOUNT_HOLE_DIAMETER, span)


def lower_screw_heads() -> list[models.Cylinder]:
    """The heads of the two lower screws, against the ceilings of their recesses."""
    top = constants.CONTROLLER_LOWER_JOINT_HEAD_RECESS_DEPTH
    return _lower_rods(constants.SCREW_HEAD_DIAMETER, models.Span(start=top - constants.SCREW_HEAD_HEIGHT, end=top))


def lower_screw_shafts() -> list[models.Cylinder]:
    """The shafts of the two lower screws."""
    seat = constants.CONTROLLER_LOWER_JOINT_HEAD_RECESS_DEPTH
    return _lower_rods(constants.SCREW_DIAMETER, models.Span(start=seat, end=seat + constants.SCREW_LENGTH))


def lower_insert_engagement() -> float:
    """Length of each lower screw that lies in its insert (2.5)."""
    tip = lower_screw_shafts()[0].z_span.end
    insert = lower_inserts()[0].z_span
    return min(tip, insert.end) - insert.start


def lower_head_cover() -> float:
    """Thickness of the pad over a lower screw head (1.4)."""
    return constants.CONTROLLER_LOWER_JOINT_PAD_TOP_Z - constants.CONTROLLER_LOWER_JOINT_HEAD_RECESS_DEPTH


def lower_head_above_floor() -> float:
    """Height of a lower screw head above the box floor (0.2)."""
    return lower_screw_heads()[0].z_span.start - constants.BOX_FLOOR_Z


###### PRIVATE ######


def _rods(diameter: float, x_span: models.Span) -> list[models.Cylinder]:
    return [floor.row_cylinder(diameter, x_span, position.row_y, position.row_z) for position in screw_positions()]


def _lower_y_spans() -> list[models.Span]:
    """Y spans of the lugs and pads of the lower joint, +Y first."""
    middle, half = constants.CONTROLLER_LOWER_JOINT_SCREW_Y, constants.CONTROLLER_LOWER_JOINT_LUG_HALF_WIDTH
    return [models.Span(start=sign * middle - half, end=sign * middle + half) for sign in (1.0, -1.0)]


def _lower_rods(diameter: float, z_span: models.Span) -> list[models.Cylinder]:
    return [
        floor.vertical_cylinder(diameter, lower_screw_x(), sign * constants.CONTROLLER_LOWER_JOINT_SCREW_Y, z_span)
        for sign in (1.0, -1.0)
    ]
