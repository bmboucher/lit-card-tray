"""Driver compartment at the back of the tray, the hollow under the back block, and what is cut and added around them."""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import driver, floor, frames, profile


def compartment_wall_span() -> models.Span:
    """X extent of the wall between the driver compartment and the hollow (9.95 to 11.55)."""
    start = constants.DRIVER_BOARD_BACK_X + constants.DRIVER_STANDOFF
    return models.Span(start=start, end=start + constants.COMPARTMENT_WALL_THICKNESS)


def compartment_x_span() -> models.Span:
    """X extent of the driver compartment: from the tray's back end to the compartment wall (0.3 to 9.95)."""
    return models.Span(start=constants.TRAY_START_X, end=compartment_wall_span().start)


def ceiling_z(row_x: float) -> float:
    """Row-frame Z of the compartment ceiling at ``row_x``: ``DRIVER_CEILING_Z`` at the wall, rising toward the back."""
    rise = (compartment_wall_span().start - row_x) * math.tan(math.radians(constants.DRIVER_CEILING_ANGLE))
    return constants.DRIVER_CEILING_Z + rise


def driver_compartment_profile(underside_z: float | None = None) -> list[models.ProfilePoint]:
    """Section (X, Z) of the driver compartment, open at the back face and at the underside ``underside_z`` (that of the
    regular tray's body when not given).

    Points run from the underside at the back, along the underside to the wall, up the wall to the ceiling, and along the
    ceiling back to the tray's back face. The compartment is cut over |Y| <= ``DRIVER_COMPARTMENT_HALF_WIDTH``.
    """
    span = compartment_x_span()
    underside = constants.BODY_BOTTOM_Z if underside_z is None else underside_z
    return [
        models.ProfilePoint(x=span.start, z=underside),
        models.ProfilePoint(x=span.end, z=underside),
        models.ProfilePoint(x=span.end, z=ceiling_z(span.end)),
        models.ProfilePoint(x=span.start, z=ceiling_z(span.start)),
    ]


def hollow_roof_z() -> float:
    """Row-frame Z of the flat roof of the hollow (54.0)."""
    return constants.WALL_TOP_Z - constants.HOLLOW_ROOF_THICKNESS


def back_wall_rear_x(row_z: float) -> float:
    """X at height ``row_z``, at or above the card seat, of the rear face of the printed wall behind slot 0."""
    return profile.back_face_x(0, row_z) - constants.BACK_WALL_THICKNESS / profile.lean_cos()


def hollow_front_x() -> float:
    """X of the vertical front boundary of the hollow: the back end of the floor zone, or the rear face of the wall
    behind slot 0 at seat height where that lies further back (39.752)."""
    return min(floor.floor_zone_span().start, back_wall_rear_x(constants.CARD_SEAT_Z))


def hollow_knee_z() -> float:
    """Z where the vertical front boundary of the hollow meets the rear face of the wall behind slot 0."""
    offset = back_wall_rear_x(constants.CARD_SEAT_Z) - hollow_front_x()
    return constants.CARD_SEAT_Z + offset / profile.lean_tan()


def hollow_profile() -> list[models.ProfilePoint]:
    """Section (X, Z) of the hollow under the back block, open at the body underside, over |Y| <= inner half width.

    Points run counter-clockwise from the underside at the compartment wall: along the underside to the front boundary,
    up to the rear face of the wall behind slot 0, along that face to the roof, and back along the roof.
    """
    roof = hollow_roof_z()
    back_x = compartment_wall_span().end
    return [
        models.ProfilePoint(x=back_x, z=constants.BODY_BOTTOM_Z),
        models.ProfilePoint(x=hollow_front_x(), z=constants.BODY_BOTTOM_Z),
        models.ProfilePoint(x=hollow_front_x(), z=hollow_knee_z()),
        models.ProfilePoint(x=back_wall_rear_x(roof), z=roof),
        models.ProfilePoint(x=back_x, z=roof),
    ]


def hollow_roof_thickness() -> float:
    """Thickness of the roof of the hollow: from its flat roof to the wall top."""
    return constants.WALL_TOP_Z - max(point.z for point in hollow_profile())


def hollow_roof_length() -> float:
    """Length along X of the printed bridge over the hollow (3.94)."""
    return back_wall_rear_x(hollow_roof_z()) - compartment_wall_span().end


def side_wall_thickness_at_compartment() -> float:
    """Thickness of the side walls beside the driver compartment (1.935)."""
    return floor.half_width() - constants.DRIVER_COMPARTMENT_HALF_WIDTH


def lugs() -> list[models.Lug]:
    """The four lugs that seat the driver board, in the order of the driver board's mounting holes.

    Each lug stands ``DRIVER_STANDOFF`` proud of the compartment wall, reaches from its hole to the side wall, and is
    ``2 * DRIVER_LUG_HALF_SIZE`` high around the hole. A lower lug also runs down to the box floor; an upper lug
    has a 45 degree gusset under it.
    """
    result: list[models.Lug] = []
    wall_x = compartment_wall_span().start
    x_span = models.Span(start=constants.DRIVER_BOARD_BACK_X, end=wall_x)
    board_middle = constants.DRIVER_BOARD_BOTTOM_Z + constants.DRIVER_BOARD_HEIGHT / 2
    for hole in driver.mount_hole_row_positions():
        inner = abs(hole.row_y) - constants.DRIVER_LUG_HALF_SIZE
        y_span = models.Span(start=inner, end=constants.DRIVER_COMPARTMENT_HALF_WIDTH)
        is_lower = hole.row_z < board_middle
        z_low = constants.BOX_FLOOR_Z if is_lower else hole.row_z - constants.DRIVER_LUG_HALF_SIZE
        block = models.Box(
            x_span=x_span, y_span=y_span, z_span=models.Span(start=z_low, end=hole.row_z + constants.DRIVER_LUG_HALF_SIZE)
        )
        if hole.row_y < 0:
            block = block.mirrored_y()
        gusset = (
            []
            if is_lower
            else [
                models.ProfilePoint(x=wall_x, z=z_low - constants.DRIVER_STANDOFF),
                models.ProfilePoint(x=wall_x, z=z_low),
                models.ProfilePoint(x=x_span.start, z=z_low),
            ]
        )
        result.append(models.Lug(block=block, gusset=gusset))
    return result


def driver_screw_holes() -> list[models.Cylinder]:
    """The four horizontal insert holes through the lugs and the compartment wall (X 8.45 to 11.55), in lug order."""
    x_span = models.Span(start=constants.DRIVER_BOARD_BACK_X, end=compartment_wall_span().end)
    return [
        floor.row_cylinder(constants.INSERT_HOLE_DIAMETER_HORIZONTAL, x_span, hole.row_y, hole.row_z)
        for hole in driver.mount_hole_row_positions()
    ]


def wire_window(underside_z: float | None = None) -> models.Box:
    """The window through the compartment wall for the driver link wires: |Y| <= 10.5, from the underside (that of the
    regular tray's body when ``underside_z`` is not given) to Z = 10."""
    return models.Box(
        x_span=compartment_wall_span(),
        y_span=floor.symmetric_span(constants.WIRE_WINDOW_HALF_WIDTH),
        z_span=models.Span(start=constants.BODY_BOTTOM_Z if underside_z is None else underside_z, end=constants.WIRE_WINDOW_TOP_Z),
    )


def connector_notch_roof_z(row_x: float) -> float:
    """Row-frame Z of the roof of a connector notch at ``row_x``: ``CHAIN_NOTCH_TOP_Z`` at the end of the notch, rising
    toward the tray's back end at ``CHAIN_NOTCH_ROOF_ANGLE``."""
    rise = (constants.CHAIN_NOTCH_END_X - row_x) * math.tan(math.radians(constants.CHAIN_NOTCH_ROOF_ANGLE))
    return constants.CHAIN_NOTCH_TOP_Z + rise


def connector_notch_profile() -> list[models.ProfilePoint]:
    """Section (X, Z) of a connector notch: flat bottom, open at the tray's back end, and a roof that rises toward it.

    Points run from the bottom at the back end, along the bottom to the end of the notch, up that end to the top of the
    notch, and back along the roof to the tray's back end. Each notch goes through the full thickness of its side wall.
    """
    start = constants.TRAY_START_X
    end = constants.CHAIN_NOTCH_END_X
    return [
        models.ProfilePoint(x=start, z=constants.CHAIN_NOTCH_BOTTOM_Z),
        models.ProfilePoint(x=end, z=constants.CHAIN_NOTCH_BOTTOM_Z),
        models.ProfilePoint(x=end, z=constants.CHAIN_NOTCH_TOP_Z),
        models.ProfilePoint(x=start, z=connector_notch_roof_z(start)),
    ]


def connector_notches() -> list[models.Box]:
    """The bounding blocks of the two connector notches, one through each side wall, +Y side first (the shape is
    ``connector_notch_profile``). They are the passage of the chain connectors when the driver board slides in."""
    profile_points = connector_notch_profile()
    notch = models.Box(
        x_span=models.Span(start=constants.TRAY_START_X, end=constants.CHAIN_NOTCH_END_X),
        y_span=models.Span(start=constants.DRIVER_COMPARTMENT_HALF_WIDTH, end=floor.half_width()),
        z_span=models.Span(
            start=constants.CHAIN_NOTCH_BOTTOM_Z, end=max(point.z for point in profile_points)
        ),
    )
    return [notch, notch.mirrored_y()]


def solder_reliefs() -> list[models.Box]:
    """The two windows through the compartment wall behind the rows of holes of the chain connectors, socket first.

    Each is ``2 * CHAIN_RELIEF_HALF_WIDTH`` wide across the row, reaches ``CHAIN_RELIEF_END_MARGIN`` past the axis of the
    top and bottom hole, and has the full thickness of the compartment wall, so the pin tails and their solder joints
    on the back of the driver board have room.
    """
    reliefs: list[models.Box] = []
    for kind in (models.ChainConnectorKind.SOCKET, models.ChainConnectorKind.HEADER):
        pins = driver.chain_pins(kind)
        row_y = pins[0].row_y
        reliefs.append(
            models.Box(
                x_span=compartment_wall_span(),
                y_span=models.Span(
                    start=row_y - constants.CHAIN_RELIEF_HALF_WIDTH, end=row_y + constants.CHAIN_RELIEF_HALF_WIDTH
                ),
                z_span=models.Span(
                    start=min(pin.row_z for pin in pins) - constants.CHAIN_RELIEF_END_MARGIN,
                    end=max(pin.row_z for pin in pins) + constants.CHAIN_RELIEF_END_MARGIN,
                ),
            )
        )
    return reliefs


def driver_board_ceiling_clearance() -> float:
    """Smallest distance from the top edge of the driver board up to the compartment ceiling over the X it occupies.

    The ceiling is lowest at the board's back face, the largest X it occupies.
    """
    board = frames.driver_board_box()
    return ceiling_z(board.x_span.end) - board.z_span.end
