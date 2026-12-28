"""Floor zone of the tray body: cells, ribs, LED cavities, light tiles and the insert holes for the LED board screws."""

from lit_card_tray import constants, models
from lit_card_tray.layout import frames, profile


def half_width() -> float:
    """Half of the outside width of the tray."""
    return constants.TRAY_WIDTH / 2


def inner_half_width() -> float:
    """Half of the clear width between the side walls."""
    return constants.POCKET_WIDTH / 2


def cells() -> list[models.Span]:
    """The 24 cells, each SLOT_PITCH long along X; cell k holds the LED cavity of slot k at its centre."""
    return [
        models.Span(
            start=constants.ROW_CELLS_START_X + index * constants.SLOT_PITCH,
            end=constants.ROW_CELLS_START_X + (index + 1) * constants.SLOT_PITCH,
        )
        for index in range(constants.SLOTS_PER_ROW)
    ]


def board_compartment_span() -> models.Span:
    """X extent of the compartment between the rails that holds the LED boards (45.1 to 286.9): the cells plus the end clearance."""
    return models.Span(
        start=constants.ROW_CELLS_START_X - constants.BOARD_COMPARTMENT_END_CLEARANCE,
        end=frames.cells_end_x() + constants.BOARD_COMPARTMENT_END_CLEARANCE,
    )


def floor_zone_span() -> models.Span:
    """X extent of the floor zone of the body, from the board rail's back end to the tray's front end (43.5 to 288.7)."""
    return models.Span(start=board_compartment_span().start - constants.CROSS_RAIL_WIDTH, end=constants.TRAY_END_X)


def ribs() -> list[models.Span]:
    """The 25 ribs R_0 to R_24 between the cavities (Z from the body underside to ``rib_top_z``).

    R_k lies between cavity k-1 and cavity k. R_0 and R_24 are cut off at the ends of the floor zone, so they are shorter.
    """
    cavity_half = constants.LED_CAVITY_LENGTH / 2
    zone = floor_zone_span()
    return [
        models.Span(
            start=max(profile.slot_center_x(index) - constants.SLOT_PITCH + cavity_half, zone.start),
            end=min(profile.slot_center_x(index) - cavity_half, zone.end),
        )
        for index in range(constants.SLOTS_PER_ROW + 1)
    ]


def cavities() -> list[models.Rect]:
    """The 24 LED cavities, open toward the LED board (Z from the body underside to ``rib_top_z``)."""
    return [
        models.Rect(
            x_span=models.Span(
                start=slot.center_x - constants.LED_CAVITY_LENGTH / 2, end=slot.center_x + constants.LED_CAVITY_LENGTH / 2
            ),
            y_span=symmetric_span(constants.LED_CAVITY_WIDTH / 2),
        )
        for slot in profile.slots()
    ]


def cavity_z_span() -> models.Span:
    """Z extent of the LED cavities, from the body underside to the light tiles."""
    return models.Span(start=constants.BODY_BOTTOM_Z, end=profile.rib_top_z())


def tiles() -> list[models.Rect]:
    """The 24 translucent light tiles (Z from ``rib_top_z`` to the card seat); each is exactly its slot floor."""
    return [models.Rect(x_span=slot.floor, y_span=symmetric_span(inner_half_width())) for slot in profile.slots()]


def tile_ledge() -> float:
    """How far a light tile rests on the rib beyond each side of its cavity (1.464102)."""
    return (profile.slot_floor_length() - constants.LED_CAVITY_LENGTH) / 2


def led_screw_x_positions(board: models.LedBoardId) -> list[float]:
    """Row-frame X of the screws of an LED board: the cell boundaries ``LED_SCREW_CELLS`` cells from its first cell."""
    return [
        constants.ROW_CELLS_START_X + frames.row_slot_index(board, cell) * constants.SLOT_PITCH
        for cell in constants.LED_SCREW_CELLS
    ]


def led_insert_holes_of(board: models.LedBoardId) -> list[models.Cylinder]:
    """The six vertical insert holes of one LED board in the ribs, from the body underside up ``LED_INSERT_HOLE_DEPTH``."""
    z_span = models.Span(start=constants.BODY_BOTTOM_Z, end=constants.BODY_BOTTOM_Z + constants.LED_INSERT_HOLE_DEPTH)
    return [
        vertical_cylinder(constants.INSERT_HOLE_DIAMETER_VERTICAL, screw_x, sign * constants.LED_SCREW_Y, z_span)
        for screw_x in led_screw_x_positions(board)
        for sign in (-1.0, 1.0)
    ]


def led_insert_holes() -> list[models.Cylinder]:
    """The 12 insert holes of both LED boards, board A first."""
    return [*led_insert_holes_of(models.LedBoardId.A), *led_insert_holes_of(models.LedBoardId.B)]


def symmetric_span(half: float) -> models.Span:
    """The interval from ``-half`` to ``half``."""
    return models.Span(start=-half, end=half)


def point_span(position: float) -> models.Span:
    """A zero-length interval at ``position``, the coordinate of a cylinder axis."""
    return models.Span(start=position, end=position)


def vertical_cylinder(diameter: float, position_x: float, position_y: float, z_span: models.Span) -> models.Cylinder:
    """A cylinder with a vertical axis through (``position_x``, ``position_y``) over ``z_span``."""
    return models.Cylinder(
        axis=models.Axis.VERTICAL,
        diameter=diameter,
        x_span=point_span(position_x),
        y_span=point_span(position_y),
        z_span=z_span,
    )


def row_cylinder(diameter: float, x_span: models.Span, position_y: float, position_z: float) -> models.Cylinder:
    """A cylinder with its axis along X over ``x_span`` through (``position_y``, ``position_z``)."""
    return models.Cylinder(
        axis=models.Axis.ALONG_ROW,
        diameter=diameter,
        x_span=x_span,
        y_span=point_span(position_y),
        z_span=point_span(position_z),
    )
