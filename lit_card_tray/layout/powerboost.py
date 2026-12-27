"""
The Adafruit PowerBoost 1000C in front of the panel of the controller tray, in the tray's row frame: the board and its
parts, the two bosses with inserts that carry it, its screws, and the USB opening in the deck over it.

The board stands upright with its micro-B connector up and its components toward +X, so board x runs downward and board
y toward +Y.
"""

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, controller_tray, floor


def back_x() -> float:
    """X of the back face of the board, on the two bosses (14.75)."""
    return compartment.compartment_wall_span().end + constants.CONTROLLER_POWERBOOST_STANDOFF


def front_x() -> float:
    """X of the component face of the board (16.35)."""
    return back_x() + constants.POWERBOOST_THICKNESS


def row_y(board_y: float) -> float:
    """Row Y of a board y."""
    return constants.CONTROLLER_POWERBOOST_ROW_Y - constants.POWERBOOST_WIDTH / 2 + board_y


def row_z(board_x: float) -> float:
    """Row Z of a board x."""
    return constants.CONTROLLER_POWERBOOST_TOP_Z - board_x


def plate_box() -> models.Box:
    """The board itself, before its holes."""
    return models.Box(
        x_span=models.Span(start=back_x(), end=front_x()),
        y_span=_y_span(0.0, constants.POWERBOOST_WIDTH),
        z_span=_z_span(0.0, constants.POWERBOOST_LENGTH),
    )


def plate_holes() -> list[models.Cylinder]:
    """The two mounting holes through the board."""
    return [_screw_axis(constants.POWERBOOST_HOLE_DIAMETER, plate_box().x_span, hole) for hole in constants.POWERBOOST_HOLES]


def usb_box() -> models.Box:
    """The micro-B connector."""
    length, width, height = constants.POWERBOOST_USB_SIZE
    center = constants.POWERBOOST_USB_CENTER_Y
    return _part_box((0.0, length), (center - width / 2, center + width / 2), height)


def jst_box() -> models.Box:
    """The battery socket, cut off at the board edge toward which it opens."""
    return _centered_part(constants.POWERBOOST_JST_CENTER, constants.POWERBOOST_JST_SIZE)


def inductor_box() -> models.Box:
    """The inductor."""
    return _centered_part(constants.POWERBOOST_INDUCTOR_CENTER, constants.POWERBOOST_INDUCTOR_SIZE)


def parts_box() -> models.Box:
    """The block that stands for all other parts."""
    x_range, y_range = constants.POWERBOOST_PARTS_AREA
    return _part_box(x_range, y_range, constants.POWERBOOST_PARTS_HEIGHT)


def component_boxes() -> list[models.Box]:
    """Every part on the component face."""
    return [usb_box(), jst_box(), inductor_box(), parts_box()]


#### Mounting ####


def bosses() -> list[models.Lug]:
    """The two bosses on the compartment wall at the mounting holes, joined to the deck above, with a 45 degree underside."""
    wall = compartment.compartment_wall_span().end
    half = constants.CONTROLLER_BOSS_HALF_SIZE
    result: list[models.Lug] = []
    for board_x, board_y in constants.POWERBOOST_HOLES:
        low = row_z(board_x) - half
        block = models.Box(
            x_span=models.Span(start=wall, end=back_x()),
            y_span=models.Span(start=row_y(board_y) - half, end=row_y(board_y) + half),
            z_span=models.Span(start=low, end=controller_tray.deck_z_span().start),
        )
        gusset = [
            models.ProfilePoint(x=wall, z=low - constants.CONTROLLER_POWERBOOST_STANDOFF),
            models.ProfilePoint(x=back_x(), z=low),
            models.ProfilePoint(x=wall, z=low),
        ]
        result.append(models.Lug(block=block, gusset=gusset))
    return result


def insert_holes() -> list[models.Cylinder]:
    """The holes for the heat-set inserts in the bosses, from the boss faces to the panel."""
    span = models.Span(start=back_x() - constants.LED_INSERT_HOLE_DEPTH, end=back_x())
    return [_screw_axis(constants.INSERT_HOLE_DIAMETER, span, hole) for hole in constants.POWERBOOST_HOLES]


def inserts() -> list[models.Cylinder]:
    """The two installed heat-set inserts, flush with the boss faces."""
    span = models.Span(start=back_x() - constants.INSERT_LENGTH, end=back_x())
    return [_screw_axis(constants.INSERT_HOLE_DIAMETER, span, hole) for hole in constants.POWERBOOST_HOLES]


def insert_engagement() -> float:
    """Length of each screw that lies in its insert (2.4)."""
    return min(constants.SCREW_LENGTH - constants.POWERBOOST_THICKNESS, constants.INSERT_LENGTH)


def iron_room() -> float:
    """Room from the axes of the inserts up to the underside of the deck, for the iron that presses them (5.44)."""
    return controller_tray.deck_z_span().start - max(hole.z_span.start for hole in insert_holes())


def screw_shafts() -> list[models.Cylinder]:
    """The shafts of the two screws, which come from +X through the board into the bosses."""
    span = models.Span(start=front_x() - constants.SCREW_LENGTH, end=front_x())
    return [_screw_axis(constants.SCREW_DIAMETER, span, hole) for hole in constants.POWERBOOST_HOLES]


def screw_heads() -> list[models.Cylinder]:
    """The heads of the two screws, against the component face."""
    span = models.Span(start=front_x(), end=front_x() + constants.SCREW_HEAD_HEIGHT)
    return [_screw_axis(constants.SCREW_HEAD_DIAMETER, span, hole) for hole in constants.POWERBOOST_HOLES]


#### Deck ####


def usb_opening() -> models.Box:
    """The opening through the deck over the micro-B connector, centred on it."""
    length, width = constants.CONTROLLER_USB_OPENING_SIZE
    connector = usb_box()
    return models.Box(
        x_span=models.Span(start=connector.x_span.center - length / 2, end=connector.x_span.center + length / 2),
        y_span=models.Span(start=connector.y_span.center - width / 2, end=connector.y_span.center + width / 2),
        z_span=controller_tray.deck_z_span(),
    )


def usb_plug_box() -> models.Box:
    """The room of the plastic body of a mated micro-B plug, from the mouth of the connector up through the deck."""
    size_x, size_y = constants.CONTROLLER_USB_PLUG_SIZE
    connector = usb_box()
    return models.Box(
        x_span=models.Span(start=connector.x_span.center - size_x / 2, end=connector.x_span.center + size_x / 2),
        y_span=models.Span(start=connector.y_span.center - size_y / 2, end=connector.y_span.center + size_y / 2),
        z_span=models.Span(start=connector.z_span.end, end=constants.WALL_TOP_Z),
    )


def usb_relief() -> models.Box:
    """The room cut for the body of the USB plug: the outline of the USB opening from the top of the deck down to the
    mouth of the connector, through the deck and the inner corners of the two bosses."""
    opening = usb_opening()
    z_span = models.Span(start=usb_box().z_span.end, end=opening.z_span.end)
    return models.Box(x_span=opening.x_span, y_span=opening.y_span, z_span=z_span)


def deck_openings() -> list[models.Box]:
    """The rectangular openings through the deck: the USB opening, cut down to the connector as ``usb_relief`` (the slits
    of the grille are in ``grille``)."""
    return [usb_relief()]


###### PRIVATE ######


def _y_span(start: float, end: float) -> models.Span:
    return models.Span(start=row_y(start), end=row_y(end))


def _z_span(board_x_start: float, board_x_end: float) -> models.Span:
    return models.Span(start=row_z(board_x_end), end=row_z(board_x_start))


def _part_box(x_range: tuple[float, float], y_range: tuple[float, float], height: float) -> models.Box:
    """A part on the component face over board x ``x_range`` and board y ``y_range``."""
    return models.Box(
        x_span=models.Span(start=front_x(), end=front_x() + height),
        y_span=_y_span(*y_range),
        z_span=_z_span(*x_range),
    )


def _centered_part(center: tuple[float, float], size: tuple[float, float, float]) -> models.Box:
    length, width, height = size
    return _part_box(
        (center[0] - length / 2, center[0] + length / 2),
        (center[1] - width / 2, min(center[1] + width / 2, constants.POWERBOOST_WIDTH)),
        height,
    )


def _screw_axis(diameter: float, x_span: models.Span, board_hole: tuple[float, float]) -> models.Cylinder:
    return floor.row_cylinder(diameter, x_span, row_y(board_hole[1]), row_z(board_hole[0]))
