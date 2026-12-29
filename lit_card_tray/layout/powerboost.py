"""
The Adafruit PowerBoost 1000C in front of the panel of the controller tray, in the tray's row frame: the board and its
parts, the two upper bosses and the two lugs below them with inserts that carry it, its screws, the room for the solder joints
on its back, and the obround USB opening in the deck over it.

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
    """The holes through the board that take screws: the two mounting holes, then the two shield leg holes."""
    x_span = plate_box().x_span
    upper = [_screw_axis(constants.POWERBOOST_HOLE_DIAMETER, x_span, hole) for hole in constants.POWERBOOST_HOLES]
    lower = [_screw_axis(constants.POWERBOOST_SHIELD_HOLE_DIAMETER, x_span, hole) for hole in constants.POWERBOOST_SHIELD_HOLES]
    return upper + lower


def screw_holes() -> list[tuple[float, float]]:
    """Board (x, y) of the four holes with screws, the upper two first."""
    return [*constants.POWERBOOST_HOLES, *constants.POWERBOOST_SHIELD_HOLES]


def back_joint_pads() -> list[tuple[float, float]]:
    """Board (x, y) of every through-hole pad near the lower screws whose solder joint may stand out of the back face."""
    return [*constants.POWERBOOST_USB_A_PIN_PADS, *constants.POWERBOOST_TERMINAL_PADS, *constants.POWERBOOST_HEADER_PADS]


def back_joints() -> list[models.Cylinder]:
    """The room for those solder joints: one rod along X behind the board for each pad."""
    span = models.Span(start=back_x() - constants.POWERBOOST_BACK_JOINT_LENGTH, end=back_x())
    return [_screw_axis(2 * constants.POWERBOOST_BACK_JOINT_RADIUS, span, pad) for pad in back_joint_pads()]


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
    """The two bosses on the compartment wall at the mounting holes, joined to the deck above. They need no gusset: the
    back piece is printed deck down."""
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
        result.append(models.Lug(block=block, gusset=[]))
    return result


def lower_lugs() -> list[models.CrossPrism]:
    """The two PowerBoost lugs on the compartment wall at the shield leg holes, as (Y, Z) outlines from the wall to the back
    face of the board, the -Y one first: 1.5 mm of wall beside and below the insert hole, and on the side toward the deck
    two 45 degree shoulders that leave room for the solder joints and meet a flat ridge."""
    half = constants.CONTROLLER_POWERBOOST_LUG_HALF_SIZE
    ridge = constants.CONTROLLER_POWERBOOST_LUG_RIDGE_HALF_WIDTH
    top = constants.CONTROLLER_POWERBOOST_LUG_TOP_HEIGHT
    shoulder = top - (half - ridge)
    outline = [(-half, -half), (half, -half), (half, shoulder), (ridge, top), (-ridge, top), (-half, shoulder)]
    x_span = models.Span(start=compartment.compartment_wall_span().end, end=back_x())
    return [
        models.CrossPrism(
            profile=[models.CrossPoint(row_y=row_y(board_y) + across, row_z=row_z(board_x) + up) for across, up in outline],
            x_span=x_span,
        )
        for board_x, board_y in constants.POWERBOOST_SHIELD_HOLES
    ]


def lower_lug_gussets() -> list[models.Prism]:
    """The 45 degree gussets over the ridges of the PowerBoost lugs, the -Y one first, so that the lugs print without support
    in the deck down print."""
    wall, face = compartment.compartment_wall_span().end, back_x()
    ridge = constants.CONTROLLER_POWERBOOST_LUG_RIDGE_HALF_WIDTH
    result: list[models.Prism] = []
    for board_x, board_y in constants.POWERBOOST_SHIELD_HOLES:
        top = row_z(board_x) + constants.CONTROLLER_POWERBOOST_LUG_TOP_HEIGHT
        profile = [
            models.ProfilePoint(x=wall, z=top),
            models.ProfilePoint(x=face, z=top),
            models.ProfilePoint(x=wall, z=top + constants.CONTROLLER_POWERBOOST_STANDOFF),
        ]
        y_span = models.Span(start=row_y(board_y) - ridge, end=row_y(board_y) + ridge)
        result.append(models.Prism(profile=profile, y_span=y_span))
    return result


def insert_holes() -> list[models.Cylinder]:
    """The holes for the heat-set inserts, from the faces of the bosses and lugs to the panel, the upper two first."""
    span = models.Span(start=back_x() - constants.LED_INSERT_HOLE_DEPTH, end=back_x())
    return [_screw_axis(constants.INSERT_HOLE_DIAMETER_HORIZONTAL, span, hole) for hole in screw_holes()]


def inserts() -> list[models.Cylinder]:
    """The four installed heat-set inserts, flush with the faces of the bosses and lugs."""
    span = models.Span(start=back_x() - constants.INSERT_LENGTH, end=back_x())
    return [_screw_axis(constants.INSERT_HOLE_DIAMETER_HORIZONTAL, span, hole) for hole in screw_holes()]


def insert_engagement() -> float:
    """Length of each screw that lies in its insert (2.4)."""
    return min(constants.SCREW_LENGTH - constants.POWERBOOST_THICKNESS, constants.INSERT_LENGTH)


def iron_room() -> float:
    """Room from the axes of the upper inserts, the nearer to the deck, up to the underside of the deck, for the iron that
    presses them (5.44)."""
    return controller_tray.deck_z_span().start - max(hole.z_span.start for hole in insert_holes())


def screw_shafts() -> list[models.Cylinder]:
    """The shafts of the four screws, which come from +X through the board into the bosses and lugs."""
    span = models.Span(start=front_x() - constants.SCREW_LENGTH, end=front_x())
    return [_screw_axis(constants.SCREW_DIAMETER, span, hole) for hole in screw_holes()]


def screw_heads() -> list[models.Cylinder]:
    """The heads of the four screws, against the component face."""
    span = models.Span(start=front_x(), end=front_x() + constants.SCREW_HEAD_HEIGHT)
    return [_screw_axis(constants.SCREW_HEAD_DIAMETER, span, hole) for hole in screw_holes()]


#### Deck ####


def usb_opening() -> models.Box:
    """The bounding block of the obround opening through the deck over the micro-B connector, centred on it: the sheath of
    the plug with ``CONTROLLER_USB_PLUG_MARGIN`` all round."""
    margin = constants.CONTROLLER_USB_PLUG_MARGIN
    size_x, size_y = constants.CONTROLLER_USB_PLUG_SHEATH_SIZE
    return _plug_block(size_x + 2 * margin, size_y + 2 * margin, controller_tray.deck_z_span())


def usb_plug_box() -> models.Box:
    """The bounding block of the sheath of a mated micro-B plug, from the mouth of the connector up through the deck."""
    size_x, size_y = constants.CONTROLLER_USB_PLUG_SHEATH_SIZE
    return _plug_block(size_x, size_y, models.Span(start=usb_box().z_span.end, end=constants.WALL_TOP_Z))


def usb_opening_caps() -> list[models.Cylinder]:
    """The two round ends of the USB opening, -Y first; the opening is their hull."""
    return _caps(usb_opening())


def usb_plug_caps() -> list[models.Cylinder]:
    """The two round ends of the sheath of the plug, -Y first; the sheath is their hull."""
    return _caps(usb_plug_box())


###### PRIVATE ######


def _plug_block(size_x: float, size_y: float, z_span: models.Span) -> models.Box:
    """A block of the given plan size on the axis of the connector."""
    connector = usb_box()
    return models.Box(
        x_span=models.Span(start=connector.x_span.center - size_x / 2, end=connector.x_span.center + size_x / 2),
        y_span=models.Span(start=connector.y_span.center - size_y / 2, end=connector.y_span.center + size_y / 2),
        z_span=z_span,
    )


def _caps(outline: models.Box) -> list[models.Cylinder]:
    """The round ends of an obround that is longer along Y and fills ``outline``."""
    diameter = outline.x_span.length
    return [
        floor.vertical_cylinder(diameter, outline.x_span.center, position_y, outline.z_span)
        for position_y in (outline.y_span.start + diameter / 2, outline.y_span.end - diameter / 2)
    ]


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
