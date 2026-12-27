"""
Fit checks of the battery bay and the PowerBoost of the controller tray: the battery on its two ledges, the lip of the
tongue and the tongue bent to release it, the ways the battery, the PowerBoost, the screws, the screwdriver and the two
plugs go in and out, and the walls left round them.
"""

import math

import manifold3d
import numpy
import pydantic

from lit_card_tray import constants, models
from lit_card_tray.layout import battery_bay, check_battery, controller_tray, floor, powerboost
from lit_card_tray.mechanical import controller_parts, fit_assembly, fit_controller, fit_results, fit_sweeps, solids
from lit_card_tray.mechanical import models as mech_models

_FAR_BELOW: float = -60.0
"""Z from which things are pushed up into the tray."""

_FAR_ABOVE: float = 70.0
"""Z to which the room for the USB plug is looked at."""

_FAR_OUT: float = 110.0
"""Y to which the battery and the plug are drawn out of the +Y side of the tray."""

_DRIVER_END_X: float = 80.0
"""X in the card bin from which the screwdriver reaches to a screw."""

_TONGUE_STEPS: int = 34
"""Number of pieces of the outline of the bent tongue along its length."""

_TONGUE_CUT_MARGIN: float = 0.1
"""How much wider than the tongue the cut is that removes it before the bent one is added."""

_LOWERED: float = 0.5
"""How far the battery is moved down to show that each ledge is under it."""

_PULLED: float = 1.5
"""How far the battery is moved toward +Y from each place it can take, to show that the lip holds it."""

_LONGER: float = 0.4
"""How much longer than drawn the battery is taken to be when the lip rises behind it."""

_POSE_STEP: float = 0.05
"""Step of the lift of the -Y end of the battery in the search of the places it can take."""

_POSE_LIMIT: float = 9.0
"""Lift at which that search gives up."""

_TILT_PARTS: int = 2
"""Number of tilts tried on each side of the level pack, up to the largest."""

_RISE_STEPS: int = 10
"""Number of heights at which the lip is looked at while it comes up behind a longer pack."""

_PROBE_WIDTH: float = 0.2
"""Width of the slabs that measure the tongue and the cell in the mesh."""

_CYLINDER_SEGMENTS: int = 128

_MIN_PART_GAP: float = 0.5
_MIN_LIP_OVER_PACK: float = 2.9
_MIN_LIP_AT_EDGES: float = 2.0
_MIN_HELD_HEIGHT: float = 1.0
_MAX_RISE: float = 2.0
_MAX_ROOF_GAP: float = 0.8
_SLOPE_GAP_RANGE: tuple[float, float] = (0.4, 0.6)
_MIN_WALL: float = 1.6
_MIN_WINDOW_WALL: float = 1.8
_RAY_X_BAY: float = 35.0
_RAY_X_CHAMBER: float = 20.0
_RAY_X_WINDOW: float = 18.0
_RAY_X_BOSS: float = 13.0
_RAY_Y_WINDOW: float = 32.0
_RAY_Z: float = 20.0
_RAY_Z_WINDOW: float = 40.0
_RAY_Z_WEB: float = 39.0
_RAY_X_LEFT_OF_WEB: float = 20.0


def measure(model: fit_assembly.Assembly) -> mech_models.Findings:
    """Every fit check and measurement of the battery bay and the PowerBoost."""
    checks = [
        *_overlaps(model),
        *_cradle_checks(model),
        *_roof_checks(model),
        *_retention_checks(model),
        *_tongue_checks(model),
        *_powerboost_checks(model),
        *_wall_checks(model),
    ]
    findings = mech_models.Findings(checks=checks, measurements=_measurements(model))
    for sweep in (_battery_sweep(model), _powerboost_sweep(model), _driver_sweep(model), _plug_sweep(model)):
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


def _pack_outline(y_end: float) -> solids.Solid:
    """The two cells, their web and the lead, from the -Y end of the battery to ``y_end`` (the lead as far beyond it)."""
    pack = battery_bay.battery_box()
    radius = constants.CONTROLLER_BATTERY_THICKNESS / 2
    length = y_end - pack.y_span.start
    cells = [
        manifold3d.Manifold.cylinder(length, radius, radius, _CYLINDER_SEGMENTS)
        .rotate((-90.0, 0.0, 0.0))
        .translate((center.x, pack.y_span.start, center.z))
        for center in battery_bay.cell_centers()
    ]
    web = battery_bay.web_box()
    lead = battery_bay.lead_box()
    reach = lead.y_span.end - pack.y_span.end
    return solids.union([
        *cells,
        solids.block((web.x_span.start, web.x_span.end), (pack.y_span.start, y_end), (web.z_span.start, web.z_span.end)),
        solids.block((lead.x_span.start, lead.x_span.end), (y_end - radius, y_end + reach), (lead.z_span.start, lead.z_span.end)),
    ])


def _powerboost(model: fit_assembly.Assembly) -> solids.Solid:
    return model.union(list(controller_parts.POWERBOOST_NAMES))


def _controller_board(model: fit_assembly.Assembly) -> solids.Solid:
    return model.union(list(controller_parts.BOARD_PART_NAMES))


def _wires() -> solids.Solid:
    """The room of the wires from the controller board: from the compartment wall into the chamber, as wide and high as
    the wire window."""
    start = controller_tray.chamber_x_span().start
    half = constants.WIRE_WINDOW_HALF_WIDTH
    return solids.block(
        (start, controller_tray.deck_hole_x()), (-half, half), (constants.BODY_BOTTOM_Z, constants.WIRE_WINDOW_TOP_Z)
    )


def _overlaps(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    body = fit_controller.tray_body(model)
    others = {
        "the tray": body,
        "the controller board": _controller_board(model),
        "the wires": _wires(),
        "the push button": model.solid(controller_parts.PART_BUTTON),
        "the light sensor": model.solid(controller_parts.PART_SENSOR),
    }
    mine = {
        "battery": model.solid(controller_parts.PART_BATTERY),
        "battery plug": model.solid(controller_parts.PART_PLUG),
        "PowerBoost": _powerboost(model),
    }
    checks = [
        fit_results.zero_volume(f"{name} does not overlap {label}", solids.overlap_volume(solid, other))
        for name, solid in mine.items()
        for label, other in others.items()
    ]
    screws = model.solid(controller_parts.PART_POWERBOOST_SCREWS)
    checks += [
        fit_results.zero_volume(f"PowerBoost screws do not overlap {label}", solids.overlap_volume(screws, other))
        for label, other in others.items()
        if label != "the tray"
    ]
    checks += [
        fit_results.zero_volume(f"{first} do not overlap {second}", solids.overlap_volume(a, b))
        for first, second, a, b in (
            ("battery", "PowerBoost", mine["battery"], mine["PowerBoost"]),
            ("battery", "battery plug", mine["battery"], mine["battery plug"]),
            ("battery plug", "PowerBoost", mine["battery plug"], mine["PowerBoost"]),
            ("PowerBoost screws", "PowerBoost", screws, mine["PowerBoost"]),
        )
    ]
    ring = math.pi / 4 * (constants.SCREW_DIAMETER**2 - constants.CONTROLLER_BOSS_PILOT_DIAMETER**2)
    thread = ring * powerboost.thread_engagement() * len(constants.POWERBOOST_HOLES)
    checks.append(
        fit_results.equals(
            "PowerBoost screws: volume in the walls of the pilot holes, where they cut their thread (mm^3)",
            solids.overlap_volume(screws, body), thread, 0.2,
        )
    )
    return checks


def _cradle_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    body = fit_controller.tray_body(model)
    battery = model.solid(controller_parts.PART_BATTERY)
    partition, front = _wall_gaps(model)
    clearance = constants.CONTROLLER_BAY_CLEARANCE
    bay = controller_tray.bay_x_span()
    channel = battery_bay.channel_x_span()
    ledge_z = (constants.BOX_FLOOR_Z, constants.CONTROLLER_BAY_LEDGE_WIDTH + solids.CONTACT_PROBE)
    ledges = {
        "partition-side": solids.clip(body, x_range=(bay.start - clearance, channel.start), z_range=ledge_z),
        "bin-side": solids.clip(body, x_range=(channel.end, bay.end + clearance), z_range=ledge_z),
    }
    checks = [
        fit_results.equals("battery to the partition", partition, clearance, fit_results.ROUND_TOLERANCE_MM),
        fit_results.equals("battery to the front wall of the bay", front, clearance, fit_results.ROUND_TOLERANCE_MM),
    ]
    for label, shift in (("in the middle", 0.0), ("against the partition", -clearance), ("against the front wall", clearance)):
        lowered = solids.translated(battery, (shift, 0.0, -_LOWERED))
        holds = {name: solids.overlap_volume(lowered, ledge) for name, ledge in ledges.items()}
        checks.append(
            fit_results.check(
                f"battery {label}: both ledges are under the lower cell",
                all(volume > constants.INTERFERENCE_TOLERANCE_MM3 for volume in holds.values()),
                f"battery moved {_LOWERED} mm down overlaps "
                + ", ".join(f"the {name} ledge by {volume:.3f} mm^3" for name, volume in holds.items()),
            )
        )
    end = solids.bounds(battery).low[1] + floor.half_width()
    checks.append(
        fit_results.equals(
            "battery -Y end inside the -Y face of the tray", end, constants.CONTROLLER_BATTERY_END_MARGIN,
            fit_results.ROUND_TOLERANCE_MM,
        )
    )
    return checks


def _wall_gaps(model: fit_assembly.Assembly) -> tuple[float, float]:
    """Distance of the battery to the partition and to the front wall of the bay, above the ledges."""
    body = fit_controller.tray_body(model)
    battery = model.solid(controller_parts.PART_BATTERY)
    walls = solids.clip(
        body, z_range=(constants.CONTROLLER_BAY_LEDGE_WIDTH + _LOWERED, constants.CONTROLLER_WINDOW_BOTTOM_Z - _LOWERED)
    )
    middle = controller_tray.bay_x_span().center
    return (
        solids.min_gap(battery, solids.clip(walls, x_range=(-solids.UNBOUNDED, middle))),
        solids.min_gap(battery, solids.clip(walls, x_range=(middle, solids.UNBOUNDED))),
    )


def _tongue_part(model: fit_assembly.Assembly) -> solids.Solid:
    """The free length of the tongue with its lip, cut out of the tray."""
    span = battery_bay.tongue_x_span()
    return solids.clip(
        fit_controller.tray_body(model),
        x_range=(span.start - _TONGUE_CUT_MARGIN, span.end + _TONGUE_CUT_MARGIN),
        y_range=(constants.CONTROLLER_TONGUE_ROOT_Y, _FAR_OUT),
        z_range=(constants.BOX_FLOOR_Z - 1.0, constants.CONTROLLER_LIP_TOP_Z + solids.CONTACT_PROBE),
    )


class _Pose(pydantic.BaseModel):
    """A place the battery can take in the bay: moved along X, and each end lifted from where it rests."""

    shift: float
    lift_inner: float
    lift_outer: float


def _posed(battery: solids.Solid, pose: _Pose) -> solids.Solid:
    """The battery moved to a pose: tilted about the line under its -Y end, then moved."""
    low = solids.bounds(battery).low
    angle = math.degrees(math.atan((pose.lift_outer - pose.lift_inner) / constants.CONTROLLER_BATTERY_LENGTH))
    turned = battery.translate((0.0, -low[1], -low[2])).rotate((angle, 0.0, 0.0)).translate((0.0, low[1], low[2]))
    return solids.translated(turned, (pose.shift, 0.0, pose.lift_inner))


def _is_free(battery: solids.Solid, body: solids.Solid, pose: _Pose) -> bool:
    return solids.overlap_volume(_posed(battery, pose), body) <= constants.INTERFERENCE_TOLERANCE_MM3


def _lifts(battery: solids.Solid, body: solids.Solid, shift: float, tilt: float) -> list[_Pose]:
    """The free poses with one shift and tilt, from the lowest lift upward to the first at which the pack is stopped."""
    result: list[_Pose] = []
    for step in range(int(_POSE_LIMIT / _POSE_STEP) + 1):
        lift = step * _POSE_STEP - min(tilt, 0.0)
        pose = _Pose(shift=shift, lift_inner=lift, lift_outer=lift + tilt)
        if _is_free(battery, body, pose):
            result.append(pose)
        elif result:
            break
    return result


def _poses(model: fit_assembly.Assembly) -> list[_Pose]:
    """Every sampled place of the battery: at both walls and in the middle, level and tilted as far as the roof allows."""
    battery = model.solid(controller_parts.PART_BATTERY)
    body = fit_controller.tray_body(model)
    level = _lifts(battery, body, 0.0, 0.0)
    largest = max((pose.lift_inner for pose in level), default=0.0)
    clearance = constants.CONTROLLER_BAY_CLEARANCE
    return [
        pose
        for shift in (-clearance, 0.0, clearance)
        for part in range(-_TILT_PARTS, _TILT_PARTS + 1)
        for pose in _lifts(battery, body, shift, largest * part / _TILT_PARTS)
    ]


def _retention_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """Wherever the battery can be, the lip is in its way out, and the roof keeps it near where it rests."""
    battery = model.solid(controller_parts.PART_BATTERY)
    tongue = _tongue_part(model)
    lip = solids.clip(tongue, y_range=(battery_bay.lip_y_span().start - _TONGUE_CUT_MARGIN, _FAR_OUT))
    poses = _poses(model)
    heights: list[float] = []
    for pose in poses:
        caught = solids.intersection(solids.translated(_posed(battery, pose), (0.0, _PULLED, 0.0)), lip)
        empty = solids.is_empty(caught)
        heights.append(0.0 if empty else solids.bounds(caught).high[2] - solids.bounds(caught).low[2])
    least = min(heights, default=0.0)
    rise = max((max(pose.lift_inner, pose.lift_outer) for pose in poses), default=_POSE_LIMIT)
    return [
        fit_results.at_least(
            "battery: height of the lip in its way, the least over every place it can take, moved toward +Y",
            least,
            _MIN_HELD_HEIGHT,
            f" over {len(poses)} places (both walls and the middle, level and tilted)",
        ),
        fit_results.at_most("battery: the highest either end can rise before the roof stops it", rise, _MAX_RISE),
    ]


def _roof_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    body = fit_controller.tray_body(model)
    battery = model.solid(controller_parts.PART_BATTERY)
    bay = controller_tray.bay_x_span()
    roof = battery_bay.bay_roof_x_span()
    upper = battery_bay.cell_centers()[1]
    above = solids.clip(body, z_range=(upper.z, solids.UNBOUNDED))
    sloped = solids.clip(body, z_range=(constants.CONTROLLER_BAY_SIDE_Z + _LOWERED, solids.UNBOUNDED))
    flat = solids.min_gap(battery, solids.clip(above, x_range=(roof.start + 1.0, roof.end - 1.0)))
    slopes = [
        solids.min_gap(battery, solids.clip(sloped, x_range=span))
        for span in ((bay.start - 1.0, roof.start - 0.5), (roof.end + 0.5, bay.end + 1.0))
    ]
    low, high = _SLOPE_GAP_RANGE
    return [
        fit_results.at_most("battery to the flat top of the bay", flat, _MAX_ROOF_GAP),
        fit_results.check(
            "battery to the 45 degree slopes of the bay",
            all(low <= gap <= high for gap in slopes),
            ", ".join(f"{gap:.3f}" for gap in slopes) + f" (between {low} and {high})",
        ),
    ]


def _cell_bottom(model: fit_assembly.Assembly, offset: float) -> float:
    """Lowest Z of the battery in a thin slab ``offset`` along X from the middle of the bay, at its +Y end."""
    centre = controller_tray.bay_x_span().center + offset
    end = battery_bay.battery_box().y_span.end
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
        fit_controller.tray_body(model),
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
    plate = solids.clip(tongue, y_range=(constants.CONTROLLER_TONGUE_ROOT_Y, lip_start - _LOWERED))
    measured = _measured_tongue(model)
    half = measured.width / 2 - _PROBE_WIDTH
    deflection = measured.lip_top - solids.bounds(battery).low[2] + constants.CONTROLLER_RELEASE_MARGIN
    return [
        fit_results.at_least("battery above the tongue", solids.min_gap(battery, plate), _MIN_PART_GAP),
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


def _powerboost_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    body = fit_controller.tray_body(model)
    module = _powerboost(model)
    partition = solids.clip(body, x_range=(controller_tray.partition_x_span().start - solids.CONTACT_PROBE, solids.UNBOUNDED))
    gaps = [
        mech_models.Labelled(label=label, value=solids.min_gap(module, other))
        for label, other in (
            ("partition", partition),
            ("push button", model.solid(controller_parts.PART_BUTTON)),
            ("light sensor", model.solid(controller_parts.PART_SENSOR)),
            ("wires", _wires()),
            ("controller board joints", model.solid(controller_parts.PART_JOINTS)),
            ("battery", model.solid(controller_parts.PART_BATTERY)),
        )
    ]
    return [fit_results.smallest_at_least("PowerBoost: distance to its neighbours", gaps, _MIN_PART_GAP)]


def _thickness(body: solids.Solid, start: solids.Vector, direction: solids.Vector) -> float:
    """Thickness of the first wall that the ray from ``start`` (in air) meets; 0 where the ray finds no wall."""
    hits = solids.ray_distances(body, start, direction)
    return hits[1] - hits[0] if len(hits) > 1 else 0.0


def _wall_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    body = fit_controller.tray_body(model)
    screw = powerboost.pilot_holes()[0]
    screw_y, screw_z = screw.y_span.start, screw.z_span.start
    under_roof = constants.CONTROLLER_BAY_SIDE_Z
    walls = [
        mech_models.Labelled(label=label, value=_thickness(body, start, direction))
        for label, start, direction in (
            ("partition", (_RAY_X_CHAMBER, 0.0, _RAY_Z), solids.PLUS_X),
            ("front wall of the bay", (_RAY_X_BAY, 0.0, _RAY_Z), solids.PLUS_X),
            ("+Y side wall below the window", (_RAY_X_WINDOW, floor.half_width() + 1.0, _RAY_Z), solids.MINUS_Y),
            ("over the battery bay", (_RAY_X_BAY, 0.0, under_roof), solids.PLUS_Z),
            ("between the bay and a screwdriver hole", (_RAY_X_BAY, screw_y, under_roof), solids.PLUS_Z),
            ("compartment wall behind a pilot hole", (_RAY_X_BOSS, screw_y, screw_z), solids.MINUS_X),
        )
    ]
    round_window = [
        mech_models.Labelled(label=label, value=_thickness(body, start, direction))
        for label, start, direction in (
            ("toward the compartment", (_RAY_X_WINDOW, _RAY_Y_WINDOW, _RAY_Z_WINDOW), solids.MINUS_X),
            ("above", (_RAY_X_WINDOW, _RAY_Y_WINDOW, _RAY_Z_WINDOW), solids.PLUS_Z),
            ("toward the bay", (_RAY_X_LEFT_OF_WEB, _RAY_Y_WINDOW, _RAY_Z_WEB), solids.PLUS_X),
        )
    ]
    return [
        fit_results.smallest_at_least(
            "controller tray: walls round the battery bay and the PowerBoost", walls, _MIN_WALL - solids.CONTACT_PROBE
        ),
        fit_results.smallest_at_least(
            "controller tray: walls round the plug window", round_window, _MIN_WINDOW_WALL - solids.CONTACT_PROBE
        ),
    ]


def _battery_sweep(model: fit_assembly.Assembly) -> mech_models.Findings:
    """The battery with its lead slides out along Y through the +Y side wall, with the tongue bent and the plug out."""
    obstacles = {
        "the controller tray": bent_tray(fit_controller.tray_body(model)),
        "the PowerBoost": _powerboost(model),
    }
    return fit_sweeps.sweep_check(
        "battery slides out of the +Y side over its full length, the tongue bent", _pack_outline(_FAR_OUT), obstacles
    )


def _powerboost_sweep(model: fit_assembly.Assembly) -> mech_models.Findings:
    boxes = [powerboost.plate_box(), *powerboost.component_boxes()]
    swept = solids.union([
        solids.block(
            (box.x_span.start, box.x_span.end), (box.y_span.start, box.y_span.end), (_FAR_BELOW, box.z_span.end)
        )
        for box in boxes
    ])
    obstacles = {
        "the controller tray": fit_controller.tray_body(model),
        "the push button": model.solid(controller_parts.PART_BUTTON),
        "the light sensor": model.solid(controller_parts.PART_SENSOR),
        "the controller board": _controller_board(model),
    }
    return fit_sweeps.sweep_check("PowerBoost goes straight up into the control chamber from below", swept, obstacles)


def _driver_sweep(model: fit_assembly.Assembly) -> mech_models.Findings:
    """Screw and screwdriver come from the card bin, on the axis of each screw; the USB plug comes from above."""
    result = mech_models.Findings()
    obstacles = {"the controller tray": fit_controller.tray_body(model), "the PowerBoost": _powerboost(model)}
    for index, head in enumerate(powerboost.screw_heads()):
        path = solids.cylinder(
            0, (head.x_span.end, _DRIVER_END_X), (head.y_span.start, head.z_span.start), constants.SCREW_HEAD_DIAMETER
        )
        result = result + fit_sweeps.sweep_check(f"screw {index + 1} of the PowerBoost and its driver come straight in", path, obstacles)
    connector = powerboost.usb_box()
    length, width = constants.CONTROLLER_USB_PLUG_SIZE
    plug = solids.block(
        (connector.x_span.center - length / 2, connector.x_span.center + length / 2),
        (connector.y_span.center - width / 2, connector.y_span.center + width / 2),
        (connector.z_span.end, _FAR_ABOVE),
    )
    return result + fit_sweeps.sweep_check("micro-B plug goes down through the deck to the connector", plug, obstacles)


def _plug_sweep(model: fit_assembly.Assembly) -> mech_models.Findings:
    """The plug goes straight along Y from outside, through the window, to the socket of the PowerBoost."""
    socket = powerboost.jst_box()
    margin = constants.CONTROLLER_PLUG_MARGIN
    swept = solids.block(
        (socket.x_span.start - margin, socket.x_span.end + margin),
        (socket.y_span.end, _FAR_OUT),
        (socket.z_span.start - margin, socket.z_span.end + margin - solids.CONTACT_PROBE),
    )
    obstacles = {"the controller tray": fit_controller.tray_body(model), "the PowerBoost": _powerboost(model)}
    return fit_sweeps.sweep_check("battery plug goes straight in through the window from outside", swept, obstacles)


def _measurements(model: fit_assembly.Assembly) -> list[mech_models.Measurement]:
    partition, front = _wall_gaps(model)
    module = _powerboost(model)
    body = fit_controller.tray_body(model)
    battery = model.solid(controller_parts.PART_BATTERY)
    wall = controller_tray.partition_x_span().start
    parts_end = solids.bounds(module).high[0]
    lead_end = solids.bounds(battery).high[1]
    plate = solids.clip(
        _tongue_part(model), y_range=(constants.CONTROLLER_TONGUE_ROOT_Y, battery_bay.lip_y_span().start - _LOWERED)
    )
    measured = _measured_tongue(model)
    poses = _poses(model)
    return [
        fit_results.measurement("battery to the partition", partition, constants.CONTROLLER_BAY_CLEARANCE),
        fit_results.measurement("battery to the front wall of the bay", front, constants.CONTROLLER_BAY_CLEARANCE),
        fit_results.measurement(
            "battery: top of the pack below the flat top of the bay",
            battery_bay.bay_roof_z() - solids.bounds(battery).high[2],
        ),
        fit_results.measurement(
            "battery: highest either end can rise", max(max(pose.lift_inner, pose.lift_outer) for pose in poses)
        ),
        fit_results.measurement("battery above the tongue", solids.min_gap(battery, plate)),
        fit_results.measurement(
            "lip of the tongue above the lowest line of the battery", measured.lip_top - solids.bounds(battery).low[2]
        ),
        fit_results.measurement("tongue: free length", measured.free_length, battery_bay.tongue_length()),
        fit_results.measurement("tongue: deflection that frees the battery", battery_bay.release_deflection()),
        fit_results.measurement("tongue: strain (%)", 100 * check_battery.tongue_strain()),
        fit_results.measurement("tongue: stiffness at the lip (N per mm)", check_battery.tongue_stiffness()),
        fit_results.measurement("tongue: force at the lip that frees the battery (N)", check_battery.release_force()),
        fit_results.measurement("tongue tip beyond the +Y face", battery_bay.tongue_protrusion()),
        fit_results.measurement("battery lead end beyond the +Y face", lead_end - floor.half_width(), battery_bay.lead_protrusion()),
        fit_results.measurement("PowerBoost: highest part to the partition", wall - parts_end),
        fit_results.measurement("PowerBoost to the push button", solids.min_gap(module, model.solid(controller_parts.PART_BUTTON))),
        fit_results.measurement("PowerBoost to the light sensor", solids.min_gap(module, model.solid(controller_parts.PART_SENSOR))),
        fit_results.measurement("PowerBoost: its lower edge above the wire window", solids.bounds(module).low[2] - constants.WIRE_WINDOW_TOP_Z),
        fit_results.measurement(
            "battery plug: from its free end to the +Y face",
            floor.half_width() - solids.bounds(model.solid(controller_parts.PART_PLUG)).high[1],
        ),
        fit_results.measurement("deck and bay: end of the deck (start of the card bin) along X", solids.bounds(solids.clip(body, z_range=(constants.WALL_TOP_Z - 1.0, constants.WALL_TOP_Z), x_range=(wall, controller_tray.bay_front_wall_x_span().end + 10.0), y_range=(-1.0, 1.0))).high[0]),
    ]
