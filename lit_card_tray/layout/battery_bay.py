"""
The battery bay of the middle piece of the controller tray, in the tray's row frame: the slanted bay through both side
walls behind the slanted wall, the cradle under it, the retaining tongue, the lead notch, and the battery pack and its
lead.

The pack is one obround sleeve that lies crosswise (its length along Y), leaning with the slanted wall, its front flat
against that wall. It slides in and out along Y through the +Y side wall. A thin skin closes the bay on the -Y face, and
the lip of the tongue holds the +Y end; it is released by bending the tongue down below the box floor (possible only out
of the box). The two wires leave the +Y end at the edge of the front flat, cross the insert to the back flat and run
into the chamber through the notch in the +Y wall.

Points of the pack are (X, Z): the axes of its lower and upper round edges and its middle.
"""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import controller_tray, floor, powerboost

_ARC_STEP_DEGREES: float = 3.0
"""Largest angle between two points of an arc of the pack or bay outline."""

_ROOF_EDGE_DEGREES: float = 45.0
"""Slope from vertical of the two roof faces of the bay."""

_DISPLAY_SLEEVE_THICKNESS: float = 0.4
"""Thickness of the pack's sleeve round the insulating inserts (display model)."""

_DISPLAY_INSERT_RECESS: float = 0.5
"""How far an insert lies inside the end of the sleeve (display model)."""

_LEAD_ALONG_END_Y: float = 22.0
"""Row Y up to which the lead lies flat on the back of the pack (display model)."""

_LEAD_LOW_Z: float = 12.0
"""Height of the low run of the free lead (display model)."""

_LEAD_RUN_X: float = 21.5
"""X of the free run of the lead (display model)."""

_LEAD_RUN_Y: float = 28.5
"""Row Y beside the plug up which the free lead runs (display model)."""


#### The pack ####


def lower_cell_axis() -> models.ProfilePoint:
    """(X, Z) of the axis of the lower round edge of the pack: the front flat stands ``CONTROLLER_BAY_CLEARANCE`` from
    the back face of the slanted wall and the lowest line is at ``CONTROLLER_BATTERY_BOTTOM_Z``."""
    axis_z = constants.CONTROLLER_BATTERY_BOTTOM_Z + _pack_radius()
    reach = (_pack_radius() + constants.CONTROLLER_BAY_CLEARANCE) / math.cos(controller_tray.lean_angle())
    return models.ProfilePoint(x=controller_tray.slant_back_x(axis_z) - reach, z=axis_z)


def upper_cell_axis() -> models.ProfilePoint:
    """(X, Z) of the axis of the upper round edge of the pack."""
    return _up(lower_cell_axis(), _flat_length())


def pack_center() -> models.ProfilePoint:
    """(X, Z) of the middle of the pack's section."""
    return _up(lower_cell_axis(), _flat_length() / 2)


def battery_section() -> list[models.ProfilePoint]:
    """Section (X, Z) of the pack: the obround round the line between the two axes."""
    return _obround(_pack_radius())


def insert_section() -> list[models.ProfilePoint]:
    """Section (X, Z) of an insulating insert, inside the sleeve (display model)."""
    return _obround(_pack_radius() - _DISPLAY_SLEEVE_THICKNESS)


def insert_recess_spans() -> list[models.Span]:
    """Y extents of the two hollows in the ends of the sleeve, -Y first (display model)."""
    pack = battery_y_span()
    return [
        models.Span(start=pack.start, end=pack.start + _DISPLAY_INSERT_RECESS),
        models.Span(start=pack.end - _DISPLAY_INSERT_RECESS, end=pack.end),
    ]


def battery_y_span() -> models.Span:
    """Y extent of the pack without its wires."""
    skin_face = -floor.half_width() + constants.CONTROLLER_BAY_SKIN_THICKNESS
    start = skin_face + constants.CONTROLLER_BATTERY_END_MARGIN
    return models.Span(start=start, end=start + constants.CONTROLLER_BATTERY_LENGTH)


def battery_prism() -> models.Prism:
    """The pack."""
    return models.Prism(profile=battery_section(), y_span=battery_y_span())


def battery_box() -> models.Box:
    """The box that bounds the leaning pack, without its wires."""
    lower, upper, radius = lower_cell_axis(), upper_cell_axis(), _pack_radius()
    return models.Box(
        x_span=models.Span(start=upper.x - radius, end=lower.x + radius),
        y_span=battery_y_span(),
        z_span=models.Span(start=lower.z - radius, end=upper.z + radius),
    )


#### The bay ####


def bay_radius() -> float:
    """Radius of the round edges of the bay (9.8)."""
    return _pack_radius() + constants.CONTROLLER_BAY_CLEARANCE


def bay_roof_z() -> float:
    """Z of the flat top of the bay (40.063): its two 45 degree slopes are tangent to the upper arc."""
    rise = bay_radius() / math.cos(math.radians(_ROOF_EDGE_DEGREES))
    return upper_cell_axis().z + rise - constants.CONTROLLER_BAY_ROOF_WIDTH / 2


def bay_roof_x_span() -> models.Span:
    """X extent of the flat top of the bay."""
    center, half = upper_cell_axis().x, constants.CONTROLLER_BAY_ROOF_WIDTH / 2
    return models.Span(start=center - half, end=center + half)


def bay_profile() -> list[models.ProfilePoint]:
    """Section (X, Z) of the battery bay: the obround of the pack with its clearance, its top drawn out into a roof. The
    front flat coincides with the back face of the slanted wall."""
    lean = math.degrees(controller_tray.lean_angle())
    lower, upper, radius = lower_cell_axis(), upper_cell_axis(), bay_radius()
    roof = bay_roof_x_span()
    return [
        *_arc(lower, radius, lean + 180.0, lean + 360.0),
        *_arc(upper, radius, lean, _ROOF_EDGE_DEGREES),
        models.ProfilePoint(x=roof.end, z=bay_roof_z()),
        models.ProfilePoint(x=roof.start, z=bay_roof_z()),
        *_arc(upper, radius, 180.0 - _ROOF_EDGE_DEGREES, lean + 180.0),
    ]


def bay_y_span() -> models.Span:
    """Y extent of the bay: from the skin on the -Y face to the +Y face."""
    return models.Span(start=skin_y_span().end, end=floor.half_width())


def skin_y_span() -> models.Span:
    """Y extent of the skin that closes the bay on the -Y face."""
    face = -floor.half_width()
    return models.Span(start=face, end=face + constants.CONTROLLER_BAY_SKIN_THICKNESS)


def wall_bearing() -> tuple[float, float]:
    """Length of the pack that lies in the -Y and in the +Y side wall."""
    inner, pack = floor.inner_half_width(), battery_y_span()
    return -inner - pack.start, pack.end - inner


#### Cradle ####


def cradle_top_z() -> float:
    """Z of the top of the cradle: where the lower arc of the bay crosses its back face."""
    half = constants.CONTROLLER_CRADLE_HALF_WIDTH
    return lower_cell_axis().z - math.sqrt(bay_radius() ** 2 - half**2)


def cradle_profile() -> list[models.ProfilePoint]:
    """Section (X, Z) of the cradle before the bay is cut from it: the block between the floor and the slanted wall
    that guides the lower edge of the pack across the tray."""
    back = lower_cell_axis().x - constants.CONTROLLER_CRADLE_HALF_WIDTH
    bottom, top = controller_tray.floor_top_z(), cradle_top_z()
    return [
        models.ProfilePoint(x=back, z=bottom),
        models.ProfilePoint(x=controller_tray.slant_back_x(bottom), z=bottom),
        models.ProfilePoint(x=controller_tray.slant_back_x(top), z=top),
        models.ProfilePoint(x=back, z=top),
    ]


#### Tongue ####


def channel_x_span() -> models.Span:
    """X extent of the channel in which the tongue lies."""
    return _around(lower_cell_axis().x, constants.CONTROLLER_BAY_CHANNEL_WIDTH)


def channel_box() -> models.Box:
    """The channel of the tongue, from its root to the +Y face, from the box floor up into the bay."""
    return models.Box(
        x_span=channel_x_span(),
        y_span=models.Span(start=constants.CONTROLLER_TONGUE_ROOT_Y, end=floor.half_width()),
        z_span=models.Span(start=constants.BOX_FLOOR_Z, end=lower_cell_axis().z),
    )


def finger_scoop() -> models.Box:
    """The room cut from the cradle and the +Y wall beside the tip of the tongue, for a finger nail."""
    return models.Box(
        x_span=_around(lower_cell_axis().x, constants.CONTROLLER_SCOOP_WIDTH),
        y_span=models.Span(start=floor.half_width() - constants.CONTROLLER_SCOOP_LENGTH, end=floor.half_width()),
        z_span=models.Span(start=constants.BOX_FLOOR_Z, end=cradle_top_z()),
    )


def tongue_x_span() -> models.Span:
    """X extent of the tongue, under the axis of the lower round edge of the pack."""
    return _around(lower_cell_axis().x, constants.CONTROLLER_TONGUE_WIDTH)


def tongue_z_span() -> models.Span:
    """Z extent of the tongue: flat on the box floor and on the print bed."""
    return models.Span(start=constants.BOX_FLOOR_Z, end=constants.BOX_FLOOR_Z + constants.CONTROLLER_TONGUE_THICKNESS)


def lip_y_span() -> models.Span:
    """Y extent of the lip at the tip of the tongue, just beyond the +Y end of the battery."""
    start = battery_y_span().end + constants.CONTROLLER_LIP_GAP
    return models.Span(start=start, end=start + constants.CONTROLLER_LIP_LENGTH)


def tongue_box() -> models.Box:
    """The flat cantilever from its root to its tip."""
    return models.Box(
        x_span=tongue_x_span(),
        y_span=models.Span(start=constants.CONTROLLER_TONGUE_ROOT_Y, end=lip_y_span().end),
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
    """How far the tip of the tongue reaches beyond the +Y face of the tray (0.93)."""
    return lip_y_span().end - floor.half_width()


def lead_protrusion() -> float:
    """How far the wires across the +Y end of the pack reach beyond the +Y face of the tray (0.93)."""
    return battery_y_span().end + wire_diameter() - floor.half_width()


def face_protrusion() -> float:
    """How far anything of the controller tray reaches beyond its +Y face, into the spare width of the box: the tip of the
    tongue or the wires of the battery, whichever is farther (0.93)."""
    return max(tongue_protrusion(), lead_protrusion())


#### Lead ####


def wire_diameter() -> float:
    """Diameter of one wire of the battery lead: what the wires add to the length of the pack (1.5)."""
    return constants.CONTROLLER_BATTERY_LENGTH_WITH_LEAD - constants.CONTROLLER_BATTERY_LENGTH


def plug_box() -> models.Box:
    """The battery plug mated with the socket of the PowerBoost, its length along Y (a display model)."""
    socket = powerboost.jst_box()
    length = constants.CONTROLLER_PLUG_SIZE[0]
    return models.Box(
        x_span=socket.x_span,
        y_span=models.Span(start=socket.y_span.end, end=socket.y_span.end + length),
        z_span=socket.z_span,
    )


def lead_notch() -> models.Prism:
    """The notch through the +Y side wall, along the back flat of the pack, through which the wires pass; its upper edge
    is a 45 degree roof."""
    lean = controller_tray.lean_angle()
    width, depth = constants.CONTROLLER_LEAD_NOTCH_WIDTH, constants.CONTROLLER_LEAD_NOTCH_DEPTH
    run = depth / math.tan(math.radians(_ROOF_EDGE_DEGREES) + lean)
    profile = [
        _on_pack(-width / 2, bay_radius()),
        _on_pack(-width / 2, bay_radius() + depth),
        _on_pack(width / 2 - run, bay_radius() + depth),
        _on_pack(width / 2, bay_radius()),
    ]
    return models.Prism(profile=profile, y_span=models.Span(start=floor.inner_half_width(), end=floor.half_width()))


def lead_boxes() -> list[models.Prism]:
    """The two straight runs of the lead on the pack (display model): across the insert of the +Y end from the front flat
    to the back flat, then flat on the back of the pack toward -Y."""
    half = constants.CONTROLLER_BATTERY_WIRE_PAIR_WIDTH / 2
    radius, wire = _pack_radius(), wire_diameter()
    end = battery_y_span().end
    spans = (
        (-radius, radius, models.Span(start=end, end=end + wire)),
        (radius, radius + wire, models.Span(start=_LEAD_ALONG_END_Y, end=end + wire)),
    )
    return [
        models.Prism(
            profile=[_on_pack(-half, near), _on_pack(-half, far), _on_pack(half, far), _on_pack(half, near)],
            y_span=y_span,
        )
        for near, far, y_span in spans
    ]


def lead_path() -> list[tuple[float, float, float]]:
    """(X, Y, Z) of the centre line of the free run of the lead, from the back of the pack to the plug (display model)."""
    start = _on_pack(0.0, _pack_radius() + wire_diameter())
    plug = plug_box()
    return [
        (start.x, _LEAD_ALONG_END_Y, start.z),
        (_LEAD_RUN_X, _LEAD_ALONG_END_Y, _LEAD_LOW_Z),
        (_LEAD_RUN_X, _LEAD_RUN_Y, _LEAD_LOW_Z),
        (_LEAD_RUN_X, _LEAD_RUN_Y, plug.z_span.center),
        (plug.x_span.center, plug.y_span.end + constants.CONTROLLER_BATTERY_WIRE_PAIR_WIDTH / 2, plug.z_span.center),
    ]


def lead_node_size() -> tuple[float, float, float]:
    """Size along X, Y and Z of the blocks whose hulls make the free run of the lead (display model)."""
    return wire_diameter(), constants.CONTROLLER_BATTERY_WIRE_PAIR_WIDTH, wire_diameter()


def lead_model_length() -> float:
    """Length of the modelled lead from the edge of the back flat of the pack, where it leaves the insert, to the plug."""
    path = lead_path()
    along_pack = battery_y_span().end + wire_diameter() / 2 - _LEAD_ALONG_END_Y
    return along_pack + sum(math.dist(first, second) for first, second in zip(path, path[1:]))


###### PRIVATE ######


def _pack_radius() -> float:
    return constants.CONTROLLER_BATTERY_THICKNESS / 2


def _flat_length() -> float:
    return constants.CONTROLLER_BATTERY_HEIGHT - constants.CONTROLLER_BATTERY_THICKNESS


def _obround(radius: float) -> list[models.ProfilePoint]:
    lean = math.degrees(controller_tray.lean_angle())
    return [
        *_arc(lower_cell_axis(), radius, lean + 180.0, lean + 360.0),
        *_arc(upper_cell_axis(), radius, lean, lean + 180.0),
    ]


def _up(point: models.ProfilePoint, distance: float) -> models.ProfilePoint:
    """``point`` moved up the slant."""
    up_x, up_z = controller_tray.slant_unit()
    return models.ProfilePoint(x=point.x + distance * up_x, z=point.z + distance * up_z)


def _on_pack(along: float, outward: float) -> models.ProfilePoint:
    """The point ``along`` up the slant and ``outward`` toward the back end from the middle of the pack."""
    out_x, out_z = controller_tray.back_unit()
    base = _up(pack_center(), along)
    return models.ProfilePoint(x=base.x + outward * out_x, z=base.z + outward * out_z)


def _arc(center: models.ProfilePoint, radius: float, start: float, end: float) -> list[models.ProfilePoint]:
    """Points of a circle from angle ``start`` to ``end`` (degrees from +X toward +Z), both included."""
    count = math.ceil((end - start) / _ARC_STEP_DEGREES)
    angles = [math.radians(start + (end - start) * index / count) for index in range(count + 1)]
    return [
        models.ProfilePoint(x=center.x + radius * math.cos(angle), z=center.z + radius * math.sin(angle))
        for angle in angles
    ]


def _around(center: float, width: float) -> models.Span:
    return models.Span(start=center - width / 2, end=center + width / 2)
