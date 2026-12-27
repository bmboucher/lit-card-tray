"""
The battery bay of the controller tray, in its row frame: the bay that is open downward and through both side walls, the
two 45 degree ledges that carry the battery, the retaining tongue between them, the window in the +Y side wall for the
plug and lead, and the battery itself.

The battery is two round cells, one above the other, with their axes along Y. The lower cell lies in the V of the ledges,
so the pack slides in and out along Y through the +Y side wall. Its -Y end is held by the next tray and its +Y end by the
lip of the tongue, which is released by bending the tongue down below the box floor (possible only out of the box).
"""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import controller_tray, floor, powerboost

_LEAD_MODEL_X: tuple[float, float] = (6.0, 12.0)
"""Distances from the battery's -X face between which the display model of the lead leaves its +Y end."""

_LEAD_MODEL_Z: tuple[float, float] = (28.0, 32.0)
"""Heights above the bottom of the battery between which the display model of the lead leaves its +Y end."""

_ROOT_JOIN: float = 0.5
"""How far the root of the tongue reaches into each ledge."""


def bay_roof_z() -> float:
    """Z of the flat top of the bay (45.8): the slopes rise at 45 degrees from the walls to the roof width."""
    return constants.CONTROLLER_BAY_SIDE_Z + (controller_tray.bay_x_span().length - constants.CONTROLLER_BAY_ROOF_WIDTH) / 2


def bay_roof_x_span() -> models.Span:
    """X extent of the flat top of the bay."""
    center = controller_tray.bay_x_span().center
    half = constants.CONTROLLER_BAY_ROOF_WIDTH / 2
    return models.Span(start=center - half, end=center + half)


def bay_profile() -> list[models.ProfilePoint]:
    """Section (X, Z) of the battery bay, open at the box floor; it is cut over the whole width of the tray."""
    span = controller_tray.bay_x_span()
    roof = bay_roof_x_span()
    return [
        models.ProfilePoint(x=span.start, z=constants.BOX_FLOOR_Z),
        models.ProfilePoint(x=span.end, z=constants.BOX_FLOOR_Z),
        models.ProfilePoint(x=span.end, z=constants.CONTROLLER_BAY_SIDE_Z),
        models.ProfilePoint(x=roof.end, z=bay_roof_z()),
        models.ProfilePoint(x=roof.start, z=bay_roof_z()),
        models.ProfilePoint(x=span.start, z=constants.CONTROLLER_BAY_SIDE_Z),
    ]


#### Cradle ####


def channel_x_span() -> models.Span:
    """X extent of the gap between the toes of the two ledges, in which the tongue lies."""
    center = controller_tray.bay_x_span().center
    half = constants.CONTROLLER_BAY_CHANNEL_WIDTH / 2
    return models.Span(start=center - half, end=center + half)


def ledges() -> list[models.Prism]:
    """The two 45 degree ledges, along the partition and along the front wall of the bay, over the whole tray width."""
    bay = controller_tray.bay_x_span()
    channel = channel_x_span()
    width = constants.CONTROLLER_BAY_LEDGE_WIDTH
    toe_z = width - (channel.start - bay.start)
    y_span = floor.symmetric_span(floor.half_width())
    result: list[models.Prism] = []
    for wall_x, toe_x in ((bay.start, channel.start), (bay.end, channel.end)):
        profile = [
            models.ProfilePoint(x=wall_x, z=constants.BOX_FLOOR_Z),
            models.ProfilePoint(x=toe_x, z=constants.BOX_FLOOR_Z),
            models.ProfilePoint(x=toe_x, z=toe_z),
            models.ProfilePoint(x=wall_x, z=width),
        ]
        result.append(models.Prism(profile=profile, y_span=y_span))
    return result


def finger_scoop() -> models.Box:
    """The room cut from both ledges at the +Y face, beside the tip of the tongue, for a finger nail."""
    center = controller_tray.bay_x_span().center
    half = constants.CONTROLLER_SCOOP_WIDTH / 2
    return models.Box(
        x_span=models.Span(start=center - half, end=center + half),
        y_span=models.Span(start=floor.half_width() - constants.CONTROLLER_SCOOP_LENGTH, end=floor.half_width()),
        z_span=models.Span(start=constants.BOX_FLOOR_Z, end=constants.CONTROLLER_BAY_LEDGE_WIDTH),
    )


def rest_z() -> float:
    """Z of the lowest line of the pack when both ledges carry the lower cell."""
    radius = constants.CONTROLLER_BATTERY_THICKNESS / 2
    half_bay = controller_tray.bay_x_span().length / 2
    return radius * math.sqrt(2.0) - half_bay + constants.CONTROLLER_BAY_LEDGE_WIDTH - radius


def contact_offset() -> float:
    """Distance along X from the middle of the bay to the line on which a ledge touches the lower cell (6.68)."""
    return constants.CONTROLLER_BATTERY_THICKNESS / 2 / math.sqrt(2.0)


#### Tongue ####


def tongue_x_span() -> models.Span:
    """X extent of the tongue, in the middle of the channel."""
    center = controller_tray.bay_x_span().center
    half = constants.CONTROLLER_TONGUE_WIDTH / 2
    return models.Span(start=center - half, end=center + half)


def tongue_z_span() -> models.Span:
    """Z extent of the tongue: flat on the box floor and on the print bed."""
    return models.Span(start=constants.BOX_FLOOR_Z, end=constants.BOX_FLOOR_Z + constants.CONTROLLER_TONGUE_THICKNESS)


def lip_y_span() -> models.Span:
    """Y extent of the lip at the tip of the tongue, just beyond the +Y end of the battery."""
    start = battery_box().y_span.end + constants.CONTROLLER_LIP_GAP
    return models.Span(start=start, end=start + constants.CONTROLLER_LIP_LENGTH)


def tongue_box() -> models.Box:
    """The flat cantilever from its root to its tip."""
    return models.Box(
        x_span=tongue_x_span(),
        y_span=models.Span(start=constants.CONTROLLER_TONGUE_ROOT_Y, end=lip_y_span().end),
        z_span=tongue_z_span(),
    )


def tongue_root_box() -> models.Box:
    """The block that joins the root of the tongue to both ledges."""
    channel = channel_x_span()
    return models.Box(
        x_span=models.Span(start=channel.start - _ROOT_JOIN, end=channel.end + _ROOT_JOIN),
        y_span=models.Span(
            start=constants.CONTROLLER_TONGUE_ROOT_Y - constants.CONTROLLER_TONGUE_ROOT_LENGTH,
            end=constants.CONTROLLER_TONGUE_ROOT_Y,
        ),
        z_span=tongue_z_span(),
    )


def tongue_lip() -> models.CrossPrism:
    """The lip on the tip of the tongue: a block with upright faces and a flat top."""
    y_span = lip_y_span()
    bottom = tongue_z_span().end
    top = constants.CONTROLLER_LIP_TOP_Z
    profile = [
        models.CrossPoint(row_y=y_span.start, row_z=bottom),
        models.CrossPoint(row_y=y_span.end, row_z=bottom),
        models.CrossPoint(row_y=y_span.end, row_z=top),
        models.CrossPoint(row_y=y_span.start, row_z=top),
    ]
    return models.CrossPrism(profile=profile, x_span=tongue_x_span())


def release_deflection() -> float:
    """How far the lip has to move down to free the battery, with its margin (3.3)."""
    return constants.CONTROLLER_LIP_TOP_Z - constants.CONTROLLER_BATTERY_BOTTOM_Z + constants.CONTROLLER_RELEASE_MARGIN


def tongue_length() -> float:
    """Length of the cantilever from its root to the middle of the lip (44.6)."""
    return lip_y_span().center - constants.CONTROLLER_TONGUE_ROOT_Y


def tongue_protrusion() -> float:
    """How far the tip of the tongue reaches beyond the +Y face of the tray (0.53)."""
    return lip_y_span().end - floor.half_width()


def face_protrusion() -> float:
    """How far anything of the controller tray reaches beyond its +Y face, into the spare width of the box: the tip of the
    tongue or the lead end of the battery, whichever is farther (0.53)."""
    return max(tongue_protrusion(), lead_protrusion())


def ledge_face_below_contact() -> float:
    """Length of the sloped face of a ledge below the line on which it touches the lower cell, where it is shortest: beside
    the channel or the finger scoop."""
    widest = max(constants.CONTROLLER_BAY_CHANNEL_WIDTH, constants.CONTROLLER_SCOOP_WIDTH)
    return (contact_offset() - widest / 2) * math.sqrt(2.0)


#### Window for the plug and the lead ####


def plug_box() -> models.Box:
    """The battery plug mated with the socket of the PowerBoost, its length along Y (a display model)."""
    socket = powerboost.jst_box()
    length = constants.CONTROLLER_PLUG_SIZE[0]
    return models.Box(
        x_span=socket.x_span,
        y_span=models.Span(start=socket.y_span.end, end=socket.y_span.end + length),
        z_span=socket.z_span,
    )


def plug_window() -> models.Box:
    """The window through the +Y side wall opposite the battery socket, from the mouth of the socket to the face."""
    socket = powerboost.jst_box()
    margin = constants.CONTROLLER_PLUG_MARGIN
    return models.Box(
        x_span=models.Span(start=socket.x_span.start - margin, end=socket.x_span.end + margin),
        y_span=models.Span(start=socket.y_span.end, end=floor.half_width()),
        z_span=models.Span(start=constants.CONTROLLER_WINDOW_BOTTOM_Z, end=socket.z_span.end + margin),
    )


def lead_way() -> models.CrossPrism:
    """The opening that joins the window to the battery bay, for the lead: as deep in Y as the lead way, and with a roof
    that rises at 45 degrees from the partition toward the face, so that it prints without support."""
    face = floor.half_width()
    depth = constants.CONTROLLER_LEAD_WAY_WIDTH
    bottom = constants.CONTROLLER_WINDOW_BOTTOM_Z
    side = constants.CONTROLLER_BAY_SIDE_Z
    profile = [
        models.CrossPoint(row_y=face - depth, row_z=bottom),
        models.CrossPoint(row_y=face, row_z=bottom),
        models.CrossPoint(row_y=face, row_z=side + depth),
        models.CrossPoint(row_y=face - depth, row_z=side),
    ]
    x_span = models.Span(start=plug_window().x_span.end, end=controller_tray.bay_x_span().start + depth)
    return models.CrossPrism(profile=profile, x_span=x_span)


#### Battery ####


def battery_box() -> models.Box:
    """The outline box of the battery pack without its lead, resting in the middle of the V of the ledges."""
    x_start = controller_tray.bay_x_span().start + constants.CONTROLLER_BAY_CLEARANCE
    y_start = -floor.half_width() + constants.CONTROLLER_BATTERY_END_MARGIN
    z_start = constants.CONTROLLER_BATTERY_BOTTOM_Z
    return models.Box(
        x_span=models.Span(start=x_start, end=x_start + constants.CONTROLLER_BATTERY_THICKNESS),
        y_span=models.Span(start=y_start, end=y_start + constants.CONTROLLER_BATTERY_LENGTH),
        z_span=models.Span(start=z_start, end=z_start + constants.CONTROLLER_BATTERY_HEIGHT),
    )


def cell_centers() -> list[models.ProfilePoint]:
    """(X, Z) of the axes of the two cells, the lower one first."""
    pack = battery_box()
    radius = constants.CONTROLLER_BATTERY_THICKNESS / 2
    return [models.ProfilePoint(x=pack.x_span.center, z=z) for z in (pack.z_span.start + radius, pack.z_span.end - radius)]


def web_box() -> models.Box:
    """The flat web between the two cells."""
    pack = battery_box()
    half = constants.CONTROLLER_BATTERY_WEB_WIDTH / 2
    lower, upper = cell_centers()
    return models.Box(
        x_span=models.Span(start=pack.x_span.center - half, end=pack.x_span.center + half),
        y_span=pack.y_span,
        z_span=models.Span(start=lower.z, end=upper.z),
    )


def lead_box() -> models.Box:
    """The room the lead takes beyond the +Y end of the battery (a display model; its place on that end is assumed)."""
    battery = battery_box()
    length = constants.CONTROLLER_BATTERY_LENGTH_WITH_LEAD - constants.CONTROLLER_BATTERY_LENGTH
    return models.Box(
        x_span=models.Span(start=battery.x_span.start + _LEAD_MODEL_X[0], end=battery.x_span.start + _LEAD_MODEL_X[1]),
        y_span=models.Span(start=battery.y_span.end, end=battery.y_span.end + length),
        z_span=models.Span(start=battery.z_span.start + _LEAD_MODEL_Z[0], end=battery.z_span.start + _LEAD_MODEL_Z[1]),
    )


def lead_protrusion() -> float:
    """How far the lead end of the battery reaches beyond the +Y face of the tray (0.33)."""
    return lead_box().y_span.end - floor.half_width()
