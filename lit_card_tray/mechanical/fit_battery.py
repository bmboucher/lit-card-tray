"""
Fit checks of the battery bay of the controller tray's middle piece and of the PowerBoost on the back piece: the pack held
in its slanted bay, the lip of the tongue and the tongue bent to release it, the lead, the ways the battery, the
PowerBoost, its screws, the screwdriver and the two plugs go in and out, and the walls left round them.
"""

import math
import typing

import manifold3d
import numpy
import pydantic
import shapely

from lit_card_tray import constants, models
from lit_card_tray.layout import battery_bay, check_battery, controller_tray, floor, powerboost
from lit_card_tray.mechanical import controller_parts, fit_assembly, fit_plan, fit_results, fit_sweeps, solids
from lit_card_tray.mechanical import models as mech_models

_FAR_BELOW: float = -60.0
"""Z from which things are pushed up into the tray."""

_FAR_ABOVE: float = 70.0
"""Z to which the room for the USB plug is looked at."""

_FAR_OUT: float = 110.0
"""Y to which the battery and the plug are drawn out of the +Y side of the tray."""

_DRIVER_END_X: float = 80.0
"""X from which the screwdriver reaches to a screw of the PowerBoost, or the board comes in."""

_SERVICE_TRAVEL: float = 35.0
"""How far the middle piece is slid from the back piece while the battery plug is fitted."""

_TONGUE_STEPS: int = 34
"""Number of pieces of the outline of the bent tongue along its length."""

_TONGUE_CUT_MARGIN: float = 0.1
"""How much wider than the tongue the cut is that removes it before the bent one is added."""

_PUSHED: float = 1.0
"""How far the battery is moved along X and Z to show that the bay holds it."""

_PUSHED_TO_SKIN: float = 0.3
"""How far the battery is moved toward the skin on the -Y face, which stops it."""

_PUSHED_TO_LIP: float = 0.8
"""How far the battery is moved toward +Y, where the lip stops it."""

_TILT_DEGREES: float = 3.0
"""Tilt about its lower edge, and of one end against the other, that the bay does not allow."""

_PLAY: float = 0.3
"""Shift along X and Z within the clearance of the bay, at which the lip is still looked at."""

_PULLED: float = 1.5
"""How far the battery is moved toward +Y from each place it can take, to show that the lip holds it."""

_LONGER: float = 0.4
"""How much longer than drawn the battery is taken to be when the lip rises behind it."""

_POSE_STEP: float = 0.05
"""Step of the lift of the battery in the search of how far it can rise."""

_POSE_LIMIT: float = 9.0
"""Lift at which that search gives up."""

_RISE_STEPS: int = 10
"""Number of heights at which the lip is looked at while it comes up behind a longer pack."""

_LIP_MARGIN: float = 0.5
"""How far before the lip the flat part of the tongue ends."""

_PROBE_WIDTH: float = 0.2
"""Width of the slabs that measure the tongue and the cell in the mesh."""

_MIN_PART_GAP: float = 0.5
_MIN_RESTING_ABOVE_TONGUE: float = 0.3
_MIN_PLUG_SIDE: float = 0.45
"""Room on each side of the sheath above the mouth of the connector. The opening leaves ``CONTROLLER_USB_PLUG_MARGIN``
(0.5); two concentric 48-sided outlines that far apart measure about 0.499 between a corner and a facet, and the limit is
kept below that."""
_WALL_DIRECTIONS: int = 72
"""Number of directions round an insert hole in which the wall of its boss is measured."""
_MIN_LIP_OVER_PACK: float = 2.9
_MIN_LIP_AT_EDGES: float = 2.0
_MIN_HELD_HEIGHT: float = 1.0
_MAX_RISE: float = 2.0
_MAX_ROOF_GAP: float = 0.8
_BAY_GAP_TOLERANCE: float = 5.0e-3
"""Tolerance for a gap between the outlines of the pack and the bay, both drawn with arc steps of 3 degrees."""

_MIN_SKIN: float = 0.6
_MIN_WALL_OVER_BAY: float = 8.0
_MIN_WALL_BEHIND_BAY: float = 8.0
_MIN_RIB: float = 1.2
_MIN_WALL_TO_BACK: float = 1.5
_MIN_BOSS_WALL: float = 1.5
_MIN_LUG_WALL: float = 1.0
"""Least wall round an insert hole of a PowerBoost lug in any direction. It is thinner than that of a boss
only at the two 45 degree shoulders (1.096), which are cut back for the solder joints of the leads."""
_MIN_LUG_TO_JOINT: float = 0.4
_LUG_FACE_INSET: float = 0.05
"""How far inside a lug face its wall is also measured, where the gusset adds nothing above the ridge."""
_MIN_NOTCH_PLAY: float = 1.0
_MIN_NOTCH_GAP: float = 0.5
_MIN_NOTCH_ROOM: float = 0.5
_PLAY_LIMIT: float = 3.0
_MIN_ENGAGEMENT: float = 2.0
_WALL_SECTION_END_X: float = 60.0
_SIDE_WALL_OPENINGS: int = 4
"""Separate openings of the +Y side wall: the three inlet slots and the bay with the lead notch and the tongue's channel."""

_SECTION_MIN_AREA: float = 0.5
"""Openings of the wall section smaller than this (mm^2) are slivers of the arcs, not openings."""


def measure(model: fit_assembly.Assembly) -> mech_models.Findings:
    """Every fit check and measurement of the battery bay and the PowerBoost."""
    checks = [
        *_overlaps(model),
        *_cradle_checks(model),
        *_roof_checks(model),
        *_retention_checks(model),
        *_tongue_checks(model),
        *_lead_checks(model),
        *_powerboost_checks(model),
        *_joint_checks(model),
        *_wall_checks(model),
    ]
    findings = mech_models.Findings(checks=checks, measurements=_measurements(model))
    for sweep in (_battery_sweep(model), _powerboost_sweeps(model), _driver_sweep(model), _plug_sweep(model)):
        findings = findings + sweep
    return findings


def bent_tray(body: solids.Solid) -> solids.Solid:
    """The tray with the tongue bent down far enough to free the battery."""
    span = battery_bay.tongue_x_span()
    removed = solids.block(
        (span.start - _TONGUE_CUT_MARGIN, span.end + _TONGUE_CUT_MARGIN),
        (constants.CONTROLLER_TONGUE_ROOT_Y, _FAR_OUT),
        (constants.BOX_FLOOR_Z - 1.0, constants.CONTROLLER_LIP_TOP_Z + solids.CONTACT_PROBE),
    )
    return solids.union([solids.difference(body, removed), bent_tongue()])


def bent_tongue() -> solids.Solid:
    """The tongue with its lip at the release deflection, in the shape of a loaded cantilever."""
    root = constants.CONTROLLER_TONGUE_ROOT_Y
    end = battery_bay.tongue_box().y_span.end
    bottom = battery_bay.tongue_z_span().start
    top = battery_bay.tongue_z_span().end
    stations = [root + (end - root) * step / _TONGUE_STEPS for step in range(_TONGUE_STEPS + 1)]
    plate = [(y, bottom - _deflection(y)) for y in stations] + [(y, top - _deflection(y)) for y in reversed(stations)]
    lip = [(point.row_y, point.row_z - _deflection(point.row_y)) for point in battery_bay.tongue_lip().profile]
    span = battery_bay.tongue_x_span()
    return solids.union([_cross_solid(plate, span), _cross_solid(lip, span)])


###### PRIVATE ######


def _deflection(row_y: float) -> float:
    """Deflection of the tongue at ``row_y``, for a load at the lip on a cantilever fixed at its root."""
    fraction = max(0.0, row_y - constants.CONTROLLER_TONGUE_ROOT_Y) / battery_bay.tongue_length()
    shape = (3 * fraction**2 - fraction**3) / 2 if fraction <= 1.0 else 1.0 + 1.5 * (fraction - 1.0)
    return battery_bay.release_deflection() * shape


def _cross_solid(outline: list[tuple[float, float]], x_span: models.Span) -> solids.Solid:
    """The prism of a (Y, Z) outline between two values of X."""
    section = manifold3d.CrossSection([outline])
    if section.area() == 0.0:
        section = manifold3d.CrossSection([list(reversed(outline))])
    axes = numpy.array([[0.0, 0.0, 1.0, x_span.start], [1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]])
    return section.extrude(x_span.length).transform(axes)


def _powerboost(model: fit_assembly.Assembly) -> solids.Solid:
    return model.union(list(controller_parts.POWERBOOST_NAMES))


def _controller_board(model: fit_assembly.Assembly) -> solids.Solid:
    return model.union(list(controller_parts.BOARD_PART_NAMES))


def _back(model: fit_assembly.Assembly) -> solids.Solid:
    return model.solid(controller_parts.PART_BACK_BODY)


def _middle(model: fit_assembly.Assembly) -> solids.Solid:
    return model.solid(controller_parts.PART_MIDDLE_BODY)


def _wires() -> solids.Solid:
    """The room of the wires from the controller board: from the panel forward, as wide and high as the wire window."""
    start = controller_tray.panel_x()
    half = constants.WIRE_WINDOW_HALF_WIDTH
    return solids.block(
        (start, controller_tray.deck_hole_x()), (-half, half), (constants.CONTROLLER_BODY_BOTTOM_Z, constants.WIRE_WINDOW_TOP_Z)
    )


def _overlaps(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    others = {
        "the back piece": _back(model),
        "the middle piece": _middle(model),
        "the front piece": model.solid(controller_parts.PART_FRONT_BODY),
        "the controller board": _controller_board(model),
        "the wires": _wires(),
        "the push button": model.solid(controller_parts.PART_BUTTON),
        "the light sensor": model.solid(controller_parts.PART_SENSOR),
    }
    mine = {
        "battery": model.solid(controller_parts.PART_BATTERY),
        "battery lead": model.solid(controller_parts.PART_BATTERY_LEAD),
        "battery plug": model.solid(controller_parts.PART_PLUG),
        "PowerBoost": _powerboost(model),
    }
    checks = [
        fit_results.zero_volume(f"{name} does not overlap {label}", solids.overlap_volume(solid, other))
        for name, solid in mine.items()
        for label, other in others.items()
    ]
    screws = model.solid(controller_parts.PART_POWERBOOST_SCREWS)
    inserts = model.solid(controller_parts.PART_POWERBOOST_INSERTS)
    checks += [
        fit_results.zero_volume(f"PowerBoost {kind} do not overlap {label}", solids.overlap_volume(solid, other))
        for kind, solid in (("screws", screws), ("inserts", inserts))
        for label, other in others.items()
    ]
    checks += [
        fit_results.zero_volume(f"{first} do not overlap {second}", solids.overlap_volume(a, b))
        for first, second, a, b in (
            ("battery", "PowerBoost", mine["battery"], mine["PowerBoost"]),
            ("battery", "battery plug", mine["battery"], mine["battery plug"]),
            ("battery", "battery lead", mine["battery"], mine["battery lead"]),
            ("battery lead", "battery plug", mine["battery lead"], mine["battery plug"]),
            ("battery lead", "PowerBoost", mine["battery lead"], mine["PowerBoost"]),
            ("battery plug", "PowerBoost", mine["battery plug"], mine["PowerBoost"]),
            ("PowerBoost screws", "PowerBoost", screws, mine["PowerBoost"]),
        )
    ]
    return checks


#### The pack in its bay ####


def _inner_part(body: solids.Solid, z_range: solids.Range) -> solids.Solid:
    """What a body has between the side walls in the given heights, in front of the chamber."""
    half = floor.inner_half_width() - solids.CONTACT_PROBE
    return solids.clip(body, x_range=(battery_bay.pack_center().x - 15.0, solids.UNBOUNDED), y_range=(-half, half), z_range=z_range)


def _wall_gaps(model: fit_assembly.Assembly) -> list[mech_models.Labelled]:
    """Distance of the pack to the slanted wall, to the cradle and to the edges of the hole in each side wall."""
    middle = _middle(model)
    battery = model.solid(controller_parts.PART_BATTERY)
    inner, half = floor.inner_half_width(), floor.half_width()
    cradle = battery_bay.cradle_top_z()
    skin = battery_bay.skin_y_span().end
    regions = {
        "slanted wall": _inner_part(middle, (cradle + 1.0, battery_bay.bay_roof_z() - 1.0)),
        "cradle": _inner_part(middle, (constants.BOX_FLOOR_Z, cradle)),
        "hole in the -Y wall": solids.clip(middle, y_range=(skin + solids.CONTACT_PROBE, -inner)),
        "hole in the +Y wall": solids.clip(middle, y_range=(inner, half)),
    }
    return [mech_models.Labelled(label=label, value=solids.min_gap(battery, other)) for label, other in regions.items()]


def _cradle_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    battery = model.solid(controller_parts.PART_BATTERY)
    middle = _middle(model)
    center = battery_bay.pack_center()
    to_skin = solids.distance_or_unbounded(solids.first_distance(middle, (center.x, 0.0, center.z), solids.MINUS_Y))
    end = solids.bounds(battery).low[1] + to_skin
    return [
        fit_results.all_equal(
            "battery to the slanted wall, the cradle and the hole edges",
            _wall_gaps(model),
            constants.CONTROLLER_BAY_CLEARANCE,
            _BAY_GAP_TOLERANCE,
        ),
        fit_results.equals(
            "battery -Y end to the skin over the bay", end, constants.CONTROLLER_BATTERY_END_MARGIN,
            fit_results.ROUND_TOLERANCE_MM,
        ),
    ]


def _tongue_part(model: fit_assembly.Assembly) -> solids.Solid:
    """The free length of the tongue with its lip, cut out of the middle piece."""
    span = battery_bay.tongue_x_span()
    return solids.clip(
        _middle(model),
        x_range=(span.start - _TONGUE_CUT_MARGIN, span.end + _TONGUE_CUT_MARGIN),
        y_range=(constants.CONTROLLER_TONGUE_ROOT_Y, _FAR_OUT),
        z_range=(constants.BOX_FLOOR_Z - 1.0, constants.CONTROLLER_LIP_TOP_Z + solids.CONTACT_PROBE),
    )


class _Move(pydantic.BaseModel):
    """A displacement of the pack: a shift, a tilt about its lower edge (about Y) and one of its ends against the other
    (about X), in degrees."""

    label: str
    shift: tuple[float, float, float] = (0.0, 0.0, 0.0)
    lean: float = 0.0
    yaw: float = 0.0


def _moved(battery: solids.Solid, move: _Move) -> solids.Solid:
    lower, center = battery_bay.lower_cell_axis(), solids.center(battery)
    turned = battery.translate((-lower.x, 0.0, -lower.z)).rotate((0.0, move.lean, 0.0)).translate((lower.x, 0.0, lower.z))
    turned = turned.translate((0.0, -center[1], -center[2])).rotate((move.yaw, 0.0, 0.0)).translate((0.0, center[1], center[2]))
    return solids.translated(turned, move.shift)


def _held_moves() -> list[_Move]:
    """Every movement that the bay, the skin or the lip stops."""
    return [
        _Move(label="1.0 toward +X", shift=(_PUSHED, 0.0, 0.0)),
        _Move(label="1.0 toward -X", shift=(-_PUSHED, 0.0, 0.0)),
        _Move(label="1.0 up", shift=(0.0, 0.0, _PUSHED)),
        _Move(label="1.0 down", shift=(0.0, 0.0, -_PUSHED)),
        _Move(label="0.3 toward -Y", shift=(0.0, -_PUSHED_TO_SKIN, 0.0)),
        _Move(label="0.8 toward +Y", shift=(0.0, _PUSHED_TO_LIP, 0.0)),
        _Move(label="tipped back", lean=-_TILT_DEGREES),
        _Move(label="tipped forward", lean=_TILT_DEGREES),
        _Move(label="+Y end up", yaw=_TILT_DEGREES),
        _Move(label="+Y end down", yaw=-_TILT_DEGREES),
    ]


def _is_free(body: solids.Solid, battery: solids.Solid) -> bool:
    return solids.overlap_volume(battery, body) <= constants.INTERFERENCE_TOLERANCE_MM3


def _places(model: fit_assembly.Assembly) -> list[solids.Solid]:
    """The pack at every place within its play that it can take."""
    body = _middle(model)
    battery = model.solid(controller_parts.PART_BATTERY)
    shifts = (-_PLAY, 0.0, _PLAY)
    moved = [solids.translated(battery, (along, 0.0, up)) for along in shifts for up in shifts]
    return [place for place in moved if _is_free(body, place)]


def _highest_rise(model: fit_assembly.Assembly) -> float:
    body = _middle(model)
    battery = model.solid(controller_parts.PART_BATTERY)
    rise = 0.0
    while rise < _POSE_LIMIT and _is_free(body, solids.translated(battery, (0.0, 0.0, rise + _POSE_STEP))):
        rise += _POSE_STEP
    return rise


def _retention_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The bay holds the pack, and wherever within its play it is, the lip is in its way out."""
    body = _middle(model)
    battery = model.solid(controller_parts.PART_BATTERY)
    free = [move.label for move in _held_moves() if _is_free(body, _moved(battery, move))]
    tongue = _tongue_part(model)
    lip = solids.clip(tongue, y_range=(battery_bay.lip_y_span().start - _TONGUE_CUT_MARGIN, _FAR_OUT))
    places = _places(model)
    heights: list[float] = []
    for place in places:
        caught = solids.intersection(solids.translated(place, (0.0, _PULLED, 0.0)), lip)
        empty = solids.is_empty(caught)
        heights.append(0.0 if empty else solids.bounds(caught).high[2] - solids.bounds(caught).low[2])
    return [
        fit_results.check(
            "battery: every movement out of its place is stopped",
            not free,
            f"{len(_held_moves())} movements, free: {', '.join(free) or 'none'}",
        ),
        fit_results.at_least(
            "battery: height of the lip in its way, the least over every place it can take, moved toward +Y",
            min(heights, default=0.0),
            _MIN_HELD_HEIGHT,
            f" over {len(places)} places within its play",
        ),
        fit_results.at_most("battery: the highest it can rise before the roof stops it", _highest_rise(model), _MAX_RISE),
    ]


def _roof_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    middle = _middle(model)
    battery = model.solid(controller_parts.PART_BATTERY)
    roof = battery_bay.bay_roof_x_span()
    upper = battery_bay.upper_cell_axis()
    inner = floor.inner_half_width()
    skin = battery_bay.skin_y_span().end + solids.CONTACT_PROBE
    walls = solids.union([
        solids.clip(middle, y_range=(skin, -inner), z_range=(upper.z, solids.UNBOUNDED)),
        solids.clip(middle, y_range=(inner, solids.UNBOUNDED), z_range=(upper.z, solids.UNBOUNDED)),
    ])
    flat = solids.min_gap(battery, solids.clip(walls, x_range=(roof.start + 1.0, roof.end - 1.0)))
    slopes = [
        mech_models.Labelled(label=label, value=solids.min_gap(battery, solids.clip(walls, x_range=span)))
        for label, span in (
            ("back slope", (-solids.UNBOUNDED, roof.start - 0.5)),
            ("front slope", (roof.end + 0.5, solids.UNBOUNDED)),
        )
    ]
    return [
        fit_results.at_most("battery to the flat top of the bay", flat, _MAX_ROOF_GAP),
        fit_results.all_equal(
            "battery to the round and 45 degree faces above its upper edge",
            slopes,
            constants.CONTROLLER_BAY_CLEARANCE,
            _BAY_GAP_TOLERANCE,
        ),
    ]


def _cell_bottom(model: fit_assembly.Assembly, offset: float) -> float:
    """Lowest Z of the battery in a thin slab ``offset`` along X from the axis of its lower edge, at its +Y end."""
    centre = battery_bay.lower_cell_axis().x + offset
    end = battery_bay.battery_y_span().end
    slab = solids.clip(
        model.solid(controller_parts.PART_BATTERY),
        x_range=(centre - _PROBE_WIDTH / 2, centre + _PROBE_WIDTH / 2),
        y_range=(end - 2.0, end - 1.0),
    )
    return solids.bounds(slab).low[2]


class _Tongue(pydantic.BaseModel):
    """The tongue as measured in the mesh."""

    width: float
    thickness: float
    free_length: float
    lip_top: float

    def strain(self, deflection: float) -> float:
        """Strain at the root when the lip is bent down by ``deflection``."""
        return 1.5 * self.thickness * deflection / self.free_length**2


def _measured_tongue(model: fit_assembly.Assembly) -> _Tongue:
    """Width and thickness at mid length, the length from the root (the end of the slits) to the middle of the lip, and
    the height of the lip, all from the mesh."""
    tongue = _tongue_part(model)
    lip_start = battery_bay.lip_y_span().start
    middle = solids.bounds(solids.clip(tongue, y_range=(lip_start / 2, lip_start / 2 + 1.0)))
    lip = solids.bounds(solids.clip(tongue, y_range=(lip_start + _PROBE_WIDTH, _FAR_OUT)))
    slit_x = middle.high[0] + _PROBE_WIDTH
    slit = solids.clip(
        _middle(model),
        x_range=(slit_x, slit_x + _PROBE_WIDTH),
        y_range=(-floor.half_width() / 2, lip_start),
        z_range=(constants.BOX_FLOOR_Z + _PROBE_WIDTH, constants.BOX_FLOOR_Z + 2 * _PROBE_WIDTH),
    )
    root = -floor.half_width() / 2 if solids.is_empty(slit) else solids.bounds(slit).high[1]
    inner = solids.bounds(
        solids.clip(tongue, y_range=(lip_start - 1.0, _FAR_OUT), z_range=(middle.high[2] + _PROBE_WIDTH, _FAR_ABOVE))
    ).low[1]
    return _Tongue(
        width=middle.high[0] - middle.low[0],
        thickness=middle.high[2] - middle.low[2],
        free_length=(inner + lip.high[1]) / 2 - root,
        lip_top=lip.high[2],
    )


def _lip_rises_behind_longer_pack(model: fit_assembly.Assembly) -> float:
    """Largest overlap of the lip, at any height on its way up, with a battery that is longer than drawn."""
    longer = solids.translated(model.solid(controller_parts.PART_BATTERY), (0.0, _LONGER, 0.0))
    lip = solids.clip(_tongue_part(model), y_range=(battery_bay.lip_y_span().start - 1.0, _FAR_OUT))
    travel = battery_bay.release_deflection()
    return max(
        solids.overlap_volume(solids.translated(lip, (0.0, 0.0, -travel * step / _RISE_STEPS)), longer)
        for step in range(_RISE_STEPS + 1)
    )


def _tongue_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    battery = model.solid(controller_parts.PART_BATTERY)
    tongue = _tongue_part(model)
    lip_start = battery_bay.lip_y_span().start
    plate = solids.clip(tongue, y_range=(constants.CONTROLLER_TONGUE_ROOT_Y, lip_start - _LIP_MARGIN))
    measured = _measured_tongue(model)
    half = measured.width / 2 - _PROBE_WIDTH
    deflection = measured.lip_top - solids.bounds(battery).low[2] + constants.CONTROLLER_RELEASE_MARGIN
    return [
        fit_results.at_least("battery above the tongue", solids.min_gap(battery, plate), _MIN_PART_GAP),
        fit_results.at_least(
            "battery resting on the edges of its holes above the tongue",
            solids.min_gap(solids.translated(battery, (0.0, 0.0, -constants.CONTROLLER_BAY_CLEARANCE)), plate),
            _MIN_RESTING_ABOVE_TONGUE,
        ),
        fit_results.at_least(
            "lip above the round end of the cell, at the middle of the lip",
            measured.lip_top - _cell_bottom(model, 0.0),
            _MIN_LIP_OVER_PACK,
        ),
        fit_results.check(
            "lip above the round end of the cell, at both edges of the lip",
            all(measured.lip_top - _cell_bottom(model, offset) >= _MIN_LIP_AT_EDGES for offset in (-half, half)),
            ", ".join(f"{measured.lip_top - _cell_bottom(model, offset):.3f}" for offset in (-half, half))
            + f" (at least {_MIN_LIP_AT_EDGES})",
        ),
        fit_results.equals("tongue: width in the mesh", measured.width, constants.CONTROLLER_TONGUE_WIDTH),
        fit_results.equals("tongue: thickness in the mesh", measured.thickness, constants.CONTROLLER_TONGUE_THICKNESS),
        fit_results.equals(
            "tongue: length from the end of its slits to the middle of the lip in the mesh",
            measured.free_length,
            battery_bay.tongue_length(),
        ),
        fit_results.at_most(
            "strain of the tongue bent to release the battery, from the measured tongue (%)",
            100 * measured.strain(deflection),
            0.8,
        ),
        fit_results.zero_volume(
            f"the lip comes up behind a battery {_LONGER} mm longer", _lip_rises_behind_longer_pack(model)
        ),
        fit_results.zero_volume("bent tongue does not overlap the battery", solids.overlap_volume(bent_tongue(), battery)),
        fit_results.check(
            "bent tongue goes below the box floor, so the box floor locks it",
            solids.bounds(bent_tongue()).low[2] < constants.BOX_FLOOR_Z,
            f"lowest point at Z {solids.bounds(bent_tongue()).low[2]:.3f}",
        ),
    ]


def _notch_walls(model: fit_assembly.Assembly) -> solids.Solid:
    """The +Y side wall round the lead notch."""
    center = battery_bay.pack_center()
    return solids.clip(
        _middle(model), x_range=(-solids.UNBOUNDED, center.x - 5.0), y_range=(floor.inner_half_width(), floor.half_width()),
        z_range=(center.z - 10.0, center.z + 3.0),
    )


def _lead_in_notch(lead: solids.Solid) -> solids.Solid:
    """The part of the lead in the +Y side wall and beyond it, behind the pack."""
    return solids.clip(
        lead,
        x_range=(-solids.UNBOUNDED, battery_bay.pack_center().x - 5.0),
        y_range=(floor.inner_half_width(), solids.UNBOUNDED),
    )


def _play(lead: solids.Solid, walls: solids.Solid, direction: tuple[float, float]) -> float:
    """How far the lead can be moved along the (X, Z) ``direction`` before it meets the walls."""
    travel = 0.0
    while travel < _PLAY_LIMIT:
        step = travel + _POSE_STEP
        moved = solids.translated(lead, (step * direction[0], 0.0, step * direction[1]))
        if solids.overlap_volume(moved, walls) > constants.INTERFERENCE_TOLERANCE_MM3:
            break
        travel = step
    return travel


def _lead_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The lead passes the notch in the +Y wall and stays clear of what is in the chamber."""
    lead = model.solid(controller_parts.PART_BATTERY_LEAD)
    notch = _notch_walls(model)
    gaps = [
        mech_models.Labelled(label=label, value=solids.min_gap(lead, other))
        for label, other in (
            ("back piece", _back(model)),
            ("push button", model.solid(controller_parts.PART_BUTTON)),
            ("light sensor", model.solid(controller_parts.PART_SENSOR)),
            ("PowerBoost", _powerboost(model)),
            ("controller board joints", model.solid(controller_parts.PART_JOINTS)),
        )
    ]
    spare = constants.BOX_INNER_WIDTH - constants.ROW_COUNT * constants.TRAY_WIDTH
    up_x, up_z = controller_tray.slant_unit()
    in_notch = _lead_in_notch(lead)
    sideways = _play(in_notch, notch, (up_x, up_z)) + _play(in_notch, notch, (-up_x, -up_z))
    outward = _play(in_notch, notch, controller_tray.back_unit())
    return [
        fit_results.zero_volume("battery lead does not overlap the walls of the lead notch", solids.overlap_volume(lead, notch)),
        fit_results.at_least("battery lead: distance to the walls of the lead notch", solids.min_gap(in_notch, notch), _MIN_NOTCH_GAP),
        fit_results.at_least("battery lead: play across the lead notch, both ways together", sideways, _MIN_NOTCH_PLAY),
        fit_results.at_least("battery lead: room left in the depth of the lead notch", outward, _MIN_NOTCH_ROOM),
        fit_results.smallest_at_least("battery lead: distance to the parts in the chamber", gaps, _MIN_PART_GAP),
        fit_results.at_most(
            "battery lead beyond the +Y face, with a millimetre of the spare width of the box left",
            solids.bounds(lead).high[1] - floor.half_width(),
            spare - 1.0,
        ),
    ]


def _powerboost_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    module = _powerboost(model)
    gaps = [
        mech_models.Labelled(label=label, value=solids.min_gap(module, other))
        for label, other in (
            ("middle piece", _middle(model)),
            ("push button", model.solid(controller_parts.PART_BUTTON)),
            ("light sensor", model.solid(controller_parts.PART_SENSOR)),
            ("wires", _wires()),
            ("controller board joints", model.solid(controller_parts.PART_JOINTS)),
            ("battery", model.solid(controller_parts.PART_BATTERY)),
        )
    ]
    inserts = solids.bounds(model.solid(controller_parts.PART_POWERBOOST_INSERTS))
    screws = solids.bounds(model.solid(controller_parts.PART_POWERBOOST_SCREWS))
    engagement = inserts.high[0] - max(screws.low[0], inserts.low[0])
    usb = powerboost.usb_plug_box()
    plug = _sheath(usb.z_span.start, usb.z_span.end)
    chamber = solids.union([_back(model), model.solid(controller_parts.PART_BUTTON), model.solid(controller_parts.PART_SENSOR)])
    return [
        fit_results.smallest_at_least("PowerBoost: distance to its neighbours", gaps, _MIN_PART_GAP),
        fit_results.at_least("PowerBoost screws: length in their inserts", engagement, _MIN_ENGAGEMENT),
        fit_results.zero_volume("body of a mated micro-B plug meets nothing in the chamber", solids.overlap_volume(plug, chamber)),
        *_plug_room_checks(model),
    ]


def _sheath(bottom: float, top: float) -> solids.Solid:
    """The sheath of a micro-B plug on the axis of the connector, from ``bottom`` to ``top``."""
    caps = [
        solids.cylinder(2, (bottom, top), (cap.x_span.start, cap.y_span.start), cap.diameter)
        for cap in powerboost.usb_plug_caps()
    ]
    return solids.hull(solids.union(caps))


def _plug_room_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The sheath of the plug has room beside it down to the mouth of the connector."""
    back = _back(model)
    mouth = solids.bounds(model.solid(controller_parts.PART_POWERBOOST_PARTS)).high[2]
    above = solids.clip(back, z_range=(mouth + solids.CONTACT_PROBE, solids.UNBOUNDED))
    return [
        fit_results.at_least(
            "micro-B plug sheath: room on each side above the mouth", solids.min_gap(_sheath(mouth, _FAR_ABOVE), above), _MIN_PLUG_SIDE
        ),
    ]


#### Walls ####


def _thickness(body: solids.Solid, start: solids.Vector, direction: solids.Vector) -> float:
    """Thickness of the first wall that the ray from ``start`` (in air) meets; 0 where the ray finds no wall."""
    hits = solids.ray_distances(body, start, direction)
    return hits[1] - hits[0] if len(hits) > 1 else 0.0


def _side_wall_openings(model: fit_assembly.Assembly) -> list[shapely.Polygon]:
    """The openings of the +Y side wall around the bay, as areas in (X, Z), from a section of the middle piece through the
    middle of the wall."""
    middle_y = (floor.inner_half_width() + floor.half_width()) / 2
    section = _middle(model).rotate((90.0, 0.0, 0.0)).slice(middle_y)
    x_range = (controller_tray.card_part_start_x(), _WALL_SECTION_END_X)
    z_range = (-controller_tray.deck_seat_z(), -controller_tray.floor_top_z())
    opened = fit_plan.rectangle(x_range, z_range) - section
    return [_outline_of(part) for part in opened.decompose() if float(part.area()) > _SECTION_MIN_AREA]


def _outline_of(section: manifold3d.CrossSection) -> shapely.Polygon:
    """The outer contour of a connected area."""
    contours = typing.cast("list[numpy.ndarray]", section.to_polygons())  # pyright: ignore[reportUnknownMemberType]
    return shapely.Polygon(contours[0])


def _opening_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    openings = _side_wall_openings(model)
    between = [
        mech_models.Labelled(label=f"openings {first + 1} and {second + 1}", value=openings[first].distance(openings[second]))
        for first in range(len(openings))
        for second in range(first + 1, len(openings))
    ]
    back = controller_tray.card_part_start_x()
    to_back = [
        mech_models.Labelled(label=f"opening {index + 1}", value=shape.bounds[0] - back)
        for index, shape in enumerate(openings)
    ]
    return [
        fit_results.check(
            "controller tray: the inlet slots and the bay are separate openings of the +Y wall",
            len(openings) == _SIDE_WALL_OPENINGS,
            f"{len(openings)} openings (expected {_SIDE_WALL_OPENINGS})",
        ),
        fit_results.smallest_at_least("controller tray: wall between the openings of the +Y wall", between, _MIN_RIB),
        fit_results.smallest_at_least(
            "controller tray: wall between the openings of the +Y wall and its back face", to_back, _MIN_WALL_TO_BACK
        ),
    ]


def _walls_round(back: solids.Solid, name: str, hole: models.Cylinder, position_x: float) -> list[mech_models.Labelled]:
    """The plastic round one insert hole at ``position_x``, in every direction across the hole."""
    start = (position_x, hole.y_span.start, hole.z_span.start)
    walls: list[mech_models.Labelled] = []
    for step in range(_WALL_DIRECTIONS):
        angle = 2 * math.pi * step / _WALL_DIRECTIONS
        direction = (0.0, math.cos(angle), math.sin(angle))
        label = f"{name} at X {position_x:.2f}, {360 * step / _WALL_DIRECTIONS:g} degrees from +Y"
        walls.append(mech_models.Labelled(label=label, value=_thickness(back, start, direction)))
    return walls


def _boss_walls(model: fit_assembly.Assembly) -> list[mech_models.Labelled]:
    """The thinnest plastic round each insert hole of the two PowerBoost bosses, over every direction across the hole, the
    side toward the USB plug included."""
    back = _back(model)
    holes = powerboost.insert_holes()[: len(constants.POWERBOOST_HOLES)]
    return [
        wall
        for index, hole in enumerate(holes)
        for wall in _walls_round(back, f"boss {index + 1}", hole, hole.x_span.center)
    ]


def _lug_walls(model: fit_assembly.Assembly) -> list[mech_models.Labelled]:
    """The same for the two PowerBoost lugs, half way along the hole and just inside the lug face."""
    back = _back(model)
    holes = powerboost.insert_holes()[len(constants.POWERBOOST_HOLES) :]
    return [
        wall
        for index, hole in enumerate(holes)
        for position_x in (hole.x_span.center, hole.x_span.end - _LUG_FACE_INSET)
        for wall in _walls_round(back, f"PowerBoost lug {index + 1}", hole, position_x)
    ]


def _joint_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The back piece keeps clear of the solder joints on the back of the PowerBoost."""
    back = _back(model)
    joints = model.solid(controller_parts.PART_POWERBOOST_JOINTS)
    return [
        fit_results.zero_volume(
            "solder joints on the back of the PowerBoost do not overlap the back piece", solids.overlap_volume(joints, back)
        ),
        fit_results.at_least(
            "solder joints on the back of the PowerBoost: distance to the back piece",
            solids.min_gap(joints, back),
            _MIN_LUG_TO_JOINT,
        ),
    ]


def _wall_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    middle = _middle(model)
    center = battery_bay.pack_center()
    skin = _thickness(middle, (center.x, 0.0, center.z), solids.MINUS_Y)
    wall_y = (floor.inner_half_width() + floor.half_width()) / 2
    roof = (battery_bay.upper_cell_axis().x, wall_y, battery_bay.bay_roof_z() - _PROBE_WIDTH)
    over = _thickness(middle, roof, solids.PLUS_Z)
    upper = battery_bay.upper_cell_axis()
    behind = _thickness(middle, (upper.x, -wall_y, upper.z), solids.MINUS_X)
    return [
        fit_results.at_least("controller tray: skin over the battery bay on the -Y face", skin, _MIN_SKIN),
        fit_results.at_least("controller tray: side wall above the roof of the bay", over, _MIN_WALL_OVER_BAY),
        fit_results.at_least("controller tray: side wall behind the battery bay", behind, _MIN_WALL_BEHIND_BAY),
        *_opening_checks(model),
        fit_results.smallest_at_least(
            "controller tray: walls round the insert holes of the PowerBoost bosses", _boss_walls(model),
            _MIN_BOSS_WALL - solids.CONTACT_PROBE,
        ),
        fit_results.smallest_at_least(
            "controller tray: walls round the insert holes of the PowerBoost lugs", _lug_walls(model), _MIN_LUG_WALL
        ),
    ]


#### Ways in and out ####


def _drawn_out(solid: solids.Solid, offset: tuple[float, float, float]) -> solids.Solid:
    """The space that a convex part passes when it is moved by ``offset``."""
    return solids.hull(solids.union([solid, solids.translated(solid, offset)]))


def _pack_and_lead(model: fit_assembly.Assembly) -> list[solids.Solid]:
    """The pack and the two runs of its lead that lie on it, as convex parts."""
    lead = model.solid(controller_parts.PART_BATTERY_LEAD)
    parts = [model.solid(controller_parts.PART_BATTERY)]
    for run in battery_bay.lead_boxes():
        outline = [(point.x, point.z) for point in run.profile]
        section = manifold3d.CrossSection([outline])
        if section.area() == 0.0:
            section = manifold3d.CrossSection([outline[::-1]])
        region = section.extrude(run.y_span.length).rotate((90.0, 0.0, 0.0)).translate((0.0, run.y_span.end, 0.0))
        parts.append(solids.intersection(lead, region))
    return parts


def _battery_sweep(model: fit_assembly.Assembly) -> mech_models.Findings:
    """The battery with the lead on it slides along Y through the +Y side wall with the tongue bent, and not with it up."""
    swept = solids.union([_drawn_out(part, (0.0, _FAR_OUT, 0.0)) for part in _pack_and_lead(model)])
    obstacles = {
        "the middle piece": bent_tray(_middle(model)),
        "the PowerBoost": _powerboost(model),
        "the push button": model.solid(controller_parts.PART_BUTTON),
    }
    result = fit_sweeps.sweep_check(
        "battery slides out of the +Y side over its full length, the tongue bent", swept, obstacles
    )
    held = solids.overlap_volume(swept, _middle(model))
    result += mech_models.Findings(
        checks=[
            fit_results.check(
                "battery cannot slide out with the tongue up",
                held > constants.INTERFERENCE_TOLERANCE_MM3,
                f"the swept volume overlaps the middle piece by {held:.3f} mm^3 (expected more than 0)",
            )
        ]
    )
    return result


def _powerboost_sweeps(model: fit_assembly.Assembly) -> mech_models.Findings:
    """The PowerBoost goes onto its bosses and lugs of the back piece alone from below and from the front. With leads soldered
    into it, it goes up in front of the lugs by the length of a solder joint and then straight back."""
    boxes = [powerboost.plate_box(), *powerboost.component_boxes()]
    from_below = solids.union([
        solids.block(
            (box.x_span.start, box.x_span.end), (box.y_span.start, box.y_span.end), (_FAR_BELOW, box.z_span.end)
        )
        for box in boxes
    ])
    from_front = solids.union([
        solids.block(
            (box.x_span.start, _DRIVER_END_X), (box.y_span.start, box.y_span.end), (box.z_span.start, box.z_span.end)
        )
        for box in boxes
    ])
    obstacles = {
        "the back piece": _back(model),
        "the push button": model.solid(controller_parts.PART_BUTTON),
        "the light sensor": model.solid(controller_parts.PART_SENSOR),
        "the controller board": _controller_board(model),
    }
    result = fit_sweeps.sweep_check("PowerBoost goes straight up into the chamber from below", from_below, obstacles)
    result += fit_sweeps.sweep_check("PowerBoost comes straight onto its bosses and lugs from the front", from_front, obstacles)
    for name, path in _soldered_paths(model, from_below):
        result += fit_sweeps.sweep_check(name, path, obstacles)
    return result


def _soldered_paths(model: fit_assembly.Assembly, from_below: solids.Solid) -> list[tuple[str, solids.Solid]]:
    """The ways in of the board with the solder joints on its back: each joint drawn out toward +X, and the board with its
    joints moved that far forward and pushed up from below."""
    offset = constants.POWERBOOST_BACK_JOINT_LENGTH
    rods = solids.pieces(model.solid(controller_parts.PART_POWERBOOST_JOINTS))
    front = solids.union([_drawn_out(rod, (_DRIVER_END_X, 0.0, 0.0)) for rod in rods])
    raised = solids.union([_drawn_out(rod, (0.0, 0.0, _FAR_BELOW)) for rod in rods])
    below = solids.translated(solids.union([from_below, raised]), (offset, 0.0, 0.0))
    return [
        ("solder joints of the PowerBoost come straight back between the lugs", front),
        (f"PowerBoost with its solder joints goes up from below {offset:g} mm in front of its seats", below),
    ]


def _driver_sweep(model: fit_assembly.Assembly) -> mech_models.Findings:
    """Screw and screwdriver come from the front under the deck, on the axis of each of the four screws of the PowerBoost;
    the USB plug comes from above."""
    result = mech_models.Findings()
    obstacles = {"the back piece": _back(model), "the PowerBoost": _powerboost(model)}
    for index, head in enumerate(powerboost.screw_heads()):
        path = solids.cylinder(
            0, (head.x_span.end, _DRIVER_END_X), (head.y_span.start, head.z_span.start), constants.SCREW_HEAD_DIAMETER
        )
        result = result + fit_sweeps.sweep_check(f"screw {index + 1} of the PowerBoost and its driver come straight in", path, obstacles)
    plug = _sheath(powerboost.usb_box().z_span.end, _FAR_ABOVE)
    obstacles["the push button"] = model.solid(controller_parts.PART_BUTTON)
    return result + fit_sweeps.sweep_check("micro-B plug goes down through the deck to the connector", plug, obstacles)


def _plug_sweep(model: fit_assembly.Assembly) -> mech_models.Findings:
    """The plug goes along Y into the socket of the PowerBoost with the middle piece slid forward."""
    swept = _drawn_out(model.solid(controller_parts.PART_PLUG), (0.0, _FAR_OUT, 0.0))
    slid = solids.union([_middle(model), *_pack_and_lead(model), model.solid(controller_parts.PART_JOINT_INSERTS)])
    obstacles = {
        "the back piece": _back(model),
        "the PowerBoost": _powerboost(model),
        "the push button": model.solid(controller_parts.PART_BUTTON),
        f"the middle piece slid {_SERVICE_TRAVEL:g} forward": solids.translated(slid, (_SERVICE_TRAVEL, 0.0, 0.0)),
    }
    return fit_sweeps.sweep_check(
        "battery plug goes straight into its socket along Y with the card part slid forward", swept, obstacles
    )


#### Measurements ####


def _measurements(model: fit_assembly.Assembly) -> list[mech_models.Measurement]:
    return [*_bay_measurements(model), *_chamber_measurements(model)]


def _bay_measurements(model: fit_assembly.Assembly) -> list[mech_models.Measurement]:
    battery = model.solid(controller_parts.PART_BATTERY)
    lead = model.solid(controller_parts.PART_BATTERY_LEAD)
    middle = _middle(model)
    plate = solids.clip(
        _tongue_part(model), y_range=(constants.CONTROLLER_TONGUE_ROOT_Y, battery_bay.lip_y_span().start - _LIP_MARGIN)
    )
    measured = _measured_tongue(model)
    wall_y = (floor.inner_half_width() + floor.half_width()) / 2
    back = controller_tray.card_part_start_x()
    upper = battery_bay.upper_cell_axis()
    behind = solids.distance_or_unbounded(solids.first_distance(middle, (upper.x, -wall_y, upper.z), solids.MINUS_X))
    roof = (upper.x, wall_y, battery_bay.bay_roof_z() - _PROBE_WIDTH)
    wall = next(item for item in _wall_gaps(model) if item.label == "slanted wall")
    return [
        fit_results.measurement("battery to the back face of the slanted wall", wall.value, constants.CONTROLLER_BAY_CLEARANCE),
        fit_results.measurement(
            "battery: top of the pack below the flat top of the bay",
            battery_bay.bay_roof_z() - solids.bounds(battery).high[2],
        ),
        fit_results.measurement("battery: the highest it can rise", _highest_rise(model)),
        fit_results.measurement("battery above the tongue", solids.min_gap(battery, plate)),
        fit_results.measurement("battery bay: back-most point to the back face of the middle piece", upper.x - behind - back),
        fit_results.measurement("side wall above the roof of the bay", _thickness(middle, roof, solids.PLUS_Z)),
        fit_results.measurement(
            "lip of the tongue above the lowest line of the battery", measured.lip_top - solids.bounds(battery).low[2]
        ),
        fit_results.measurement("tongue: free length", measured.free_length, battery_bay.tongue_length()),
        fit_results.measurement("tongue: deflection that frees the battery", battery_bay.release_deflection()),
        fit_results.measurement("tongue: strain (%)", 100 * check_battery.tongue_strain()),
        fit_results.measurement("tongue: stiffness at the lip (N per mm)", check_battery.tongue_stiffness()),
        fit_results.measurement("tongue: force at the lip that frees the battery (N)", check_battery.release_force()),
        fit_results.measurement("tongue tip beyond the +Y face", solids.bounds(middle).high[1] - floor.half_width(), battery_bay.tongue_protrusion()),
        fit_results.measurement("battery lead end beyond the +Y face", solids.bounds(lead).high[1] - floor.half_width(), battery_bay.lead_protrusion()),
        fit_results.measurement("battery lead: modelled length from the pack to the plug", battery_bay.lead_model_length()),
        fit_results.measurement(
            "battery lead: smallest gap to the middle piece, with the loose run in the chamber as drawn",
            solids.min_gap(lead, _middle(model)),
        ),
    ]


def _chamber_measurements(model: fit_assembly.Assembly) -> list[mech_models.Measurement]:
    battery = model.solid(controller_parts.PART_BATTERY)
    module = _powerboost(model)
    parts_mesh = model.solid(controller_parts.PART_POWERBOOST_PARTS)
    button = model.solid(controller_parts.PART_BUTTON)

    def part(box: models.Box) -> solids.Solid:
        return solids.clip(
            parts_mesh,
            x_range=(box.x_span.start, box.x_span.end),
            y_range=(box.y_span.start, box.y_span.end),
            z_range=(box.z_span.start, box.z_span.end),
        )

    return [
        fit_results.measurement("battery to the push button", solids.min_gap(battery, button)),
        fit_results.measurement("battery to the PowerBoost inductor", solids.min_gap(battery, part(powerboost.inductor_box()))),
        fit_results.measurement("battery to the mated battery plug", solids.min_gap(battery, model.solid(controller_parts.PART_PLUG))),
        fit_results.measurement("battery to the PowerBoost parts block", solids.min_gap(battery, part(powerboost.parts_box()))),
        fit_results.measurement(
            "battery to the PowerBoost board", solids.min_gap(battery, model.solid(controller_parts.PART_POWERBOOST_BOARD))
        ),
        fit_results.measurement("PowerBoost to the push button", solids.min_gap(module, button)),
        fit_results.measurement("PowerBoost to the light sensor", solids.min_gap(module, model.solid(controller_parts.PART_SENSOR))),
        fit_results.measurement("PowerBoost: its lower edge above the wire window", solids.bounds(module).low[2] - constants.WIRE_WINDOW_TOP_Z),
        fit_results.measurement(
            "battery plug: from its free end to the +Y side wall",
            floor.inner_half_width() - solids.bounds(model.solid(controller_parts.PART_PLUG)).high[1],
        ),
    ]
