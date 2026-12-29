"""
Fit checks of the deck end of the controller tray, the back and the middle piece together: the screw joint and the way
the two come apart, the seam between deck and slanted wall, the grille, the straight ways of the insert iron and the
screwdriver, and the rear card leaning in the bin.

The card is a slab of the card's size laid against the face of the slanted wall as that face is measured in the mesh.
"""

import math

import manifold3d
import numpy

from lit_card_tray import constants, models
from lit_card_tray.layout import (
    battery_bay,
    cards,
    compartment,
    controller_joint,
    controller_tray,
    floor,
    frames,
    grille,
    powerboost,
)
from lit_card_tray.mechanical import controller_parts, fit_assembly, fit_plan, fit_results, fit_sweeps, solids
from lit_card_tray.mechanical import models as mech_models

_SEAM_GAP_RANGE: tuple[float, float] = (0.05, 0.2)
_CONTACT_STEP: float = 0.02
"""How much farther than the modelled seam gap the middle piece is moved to show that it then meets the back piece."""

_SLIDE_DISTANCE: float = 40.0
_SLIDE_STEP: float = 0.2

_SEAM_X: tuple[float, float, float] = (34.0, 37.5, 0.1)
"""First and last X and the step of the vertical rays over the seam."""

_SEAM_ROWS: tuple[float, ...] = (-32.0, -15.0, 0.0, 15.0, 32.0)
_RAY_TOP_Z: float = 60.0
_RAY_FAR_Z: float = -5.0
_RAY_TOLERANCE: float = 1.0e-3

_SECTION_HEIGHTS: tuple[float, ...] = (53.05, 54.5, 55.95)
"""Heights at which the deck is cut to look at the openings of the grille."""

_SECTION_EDGE: float = 0.01
_AREA_ZERO: float = 1.0e-2
"""Largest opening area (mm^2) in a solid zone that is taken as none (the outlines of the round zones are polygons)."""

_RAYS_PER_SLIT: int = 5

_INSERT_TOOL_DIAMETER: float = 5.0
_POWERBOOST_IRON_DIAMETER: float = 10.0
_SCREWDRIVER_DIAMETER: float = 4.0
_POWERBOOST_IRON_START_X: float = 45.0
_TOOL_REACH: float = 30.0
"""How far behind the tray, or behind an open face, a tool comes from."""

_SHAFT_CLIP_DIAMETER: float = 2.2
"""Diameter of the rod that takes the shaft out of a screw, leaving its head."""

_HEAD_PROBE_OFFSET: float = 1.5
"""Distance from a screw axis at which the face under its head is looked for."""

_MIN_BOSS_WALL: float = 1.2
_MIN_UNDER_HEAD: float = 1.2
_MIN_BEYOND_HOLE: float = 0.6
_MIN_ENGAGEMENT: float = 2.0
_MIN_CARD_EDGE: float = 2.0
_LID_GAP_TOLERANCE: float = 5.0e-3
_WALL_FACE_PROBES: tuple[float, float] = (10.0, 40.0)
"""Heights at which the face of the slanted wall is found, to lay the card against it."""

_WALL_PROBE_START_X: float = 60.0
_CARD_STAND_OFF: float = 1.0e-3


def measure(model: fit_assembly.Assembly) -> mech_models.Findings:
    """Every check and measurement of the joint, the seam, the grille, the tool paths and the leaning card."""
    checks = [
        *_pieces_meet(model),
        *_seam_rays(model),
        *_grille_rays(model),
        *_grille_section(model),
        *_joint_screws(model),
        *_joint_walls(model),
        *_tool_paths(model),
        *_card_checks(model),
    ]
    findings = mech_models.Findings(checks=checks, measurements=_measurements(model))
    return findings + _slide(model) + _screwdriver_sweeps(model)


###### PRIVATE ######


def _section(corners: list[tuple[float, float]]) -> manifold3d.CrossSection:
    """The area of a closed outline, whichever way round its corners go."""
    section = manifold3d.CrossSection([corners])
    return section if section.area() > 0.0 else manifold3d.CrossSection([corners[::-1]])


#### Joint and seam ####


def _back(model: fit_assembly.Assembly) -> solids.Solid:
    return model.solid(controller_parts.PART_BACK_BODY)


def _middle(model: fit_assembly.Assembly) -> solids.Solid:
    return model.solid(controller_parts.PART_MIDDLE_BODY)


def _pieces_meet(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The back and the middle piece do not overlap, stand the seam gap apart, and meet the back piece at the panel, on the
    wall tops, on the ledge and under both lower joint lugs when moved that far."""
    back, middle = _back(model), _middle(model)
    gap = solids.min_gap(back, middle)
    low, high = _SEAM_GAP_RANGE
    reach = constants.CONTROLLER_SEAM_GAP + _CONTACT_STEP
    inner, half = floor.inner_half_width(), floor.half_width()
    ledge = controller_tray.ledge_x_span()
    seat = controller_tray.deck_seat_z()
    regions: list[tuple[str, solids.Vector, solids.Solid]] = [
        (
            "panel",
            (-reach, 0.0, 0.0),
            solids.clip(back, x_range=(constants.TRAY_START_X, controller_tray.panel_x()), z_range=(0.0, seat)),
        ),
        ("+Y wall top", (0.0, 0.0, reach), solids.clip(back, x_range=(20.0, 30.0), y_range=(inner, half))),
        ("-Y wall top", (0.0, 0.0, reach), solids.clip(back, x_range=(20.0, 30.0), y_range=(-half, -inner))),
        ("ledge", (0.0, 0.0, reach), solids.clip(back, x_range=(ledge.start, ledge.end), y_range=(-inner, inner))),
    ]
    for label, lug in zip(("+Y lower joint lug", "-Y lower joint lug"), controller_joint.lower_lugs(), strict=True):
        region = solids.clip(
            back,
            x_range=(controller_tray.card_part_start_x(), max(point.x for point in lug.profile)),
            y_range=(lug.y_span.start, lug.y_span.end),
            z_range=(0.0, max(point.z for point in lug.profile)),
        )
        regions.append((label, (0.0, 0.0, reach), region))
    contacts = [
        (label, solids.overlap_volume(solids.translated(middle, offset), region)) for label, offset, region in regions
    ]
    return [
        fit_results.zero_volume(
            "back piece and middle piece do not overlap", solids.overlap_volume(back, middle)
        ),
        fit_results.check(
            "smallest gap between back and middle piece",
            low <= gap <= high,
            f"{gap:.3f} (between {low:.3f} and {high:.3f})",
        ),
        fit_results.check(
            f"middle piece, moved {reach:g} mm, meets the back piece at the panel, on both wall tops, on the ledge and under both lower joint lugs",
            all(volume > constants.INTERFERENCE_TOLERANCE_MM3 for _, volume in contacts),
            ", ".join(f"{label} {volume:.3f} mm^3" for label, volume in contacts),
        ),
    ]


def _seam_rays(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """No vertical line passes the seam between the deck and the head of the slanted wall."""
    both = solids.union([_back(model), _middle(model)])
    start, end, step = _SEAM_X
    lowest = controller_tray.deck_seat_z()
    low: list[str] = []
    count = 0
    for position_x in numpy.arange(start, end + step / 2, step):
        for row_y in _SEAM_ROWS:
            count += 1
            hit = solids.top_hit(both, float(position_x), row_y, _RAY_TOP_Z, _RAY_FAR_Z)
            if hit is None or hit < lowest - _RAY_TOLERANCE:
                low.append(f"X {position_x:.2f} Y {row_y:g}: {hit if hit is None else round(hit, 3)}")
    return [
        fit_results.check(
            "no vertical line of sight through the seam between deck and slanted wall",
            not low,
            f"{count} rays, {len(low)} reach below Z {lowest:.1f}: {'; '.join(low[:4]) or 'none'}",
        )
    ]


def _lead_on_pack(model: fit_assembly.Assembly) -> solids.Solid:
    """The two runs of the lead that lie on the pack, cut out of the lead's mesh."""
    lead = model.solid(controller_parts.PART_BATTERY_LEAD)
    runs: list[solids.Solid] = []
    for run in battery_bay.lead_boxes():
        section = _section([(point.x, point.z) for point in run.profile])
        region = section.extrude(run.y_span.length).rotate((90.0, 0.0, 0.0)).translate((0.0, run.y_span.end, 0.0))
        runs.append(solids.intersection(lead, region))
    return solids.union(runs)


def _slide(model: fit_assembly.Assembly) -> mech_models.Findings:
    """The middle piece with the pack, the lead on it and the joint inserts slides off the back piece along +X."""
    moving = solids.union([
        _middle(model),
        model.solid(controller_parts.PART_BATTERY),
        _lead_on_pack(model),
        model.solid(controller_parts.PART_JOINT_INSERTS),
    ])
    staying = model.union([
        controller_parts.PART_BACK_BODY,
        controller_parts.PART_LOWER_JOINT_INSERTS,
        *controller_parts.BOARD_PART_NAMES,
        controller_parts.PART_INSERTS,
        controller_parts.PART_SCREWS,
        *controller_parts.POWERBOOST_NAMES,
        controller_parts.PART_POWERBOOST_SCREWS,
        controller_parts.PART_POWERBOOST_INSERTS,
        controller_parts.PART_POWERBOOST_JOINTS,
        controller_parts.PART_PLUG,
        controller_parts.PART_BUTTON,
        controller_parts.PART_SENSOR,
    ])
    steps = round(_SLIDE_DISTANCE / _SLIDE_STEP)
    overlaps = [
        (step * _SLIDE_STEP, solids.overlap_volume(solids.translated(moving, (step * _SLIDE_STEP, 0.0, 0.0)), staying))
        for step in range(steps + 1)
    ]
    travel, worst = max(overlaps, key=lambda item: item[1])
    return mech_models.Findings(
        checks=[
            fit_results.zero_volume(
                f"middle piece with the pack slides {_SLIDE_DISTANCE:g} mm off the back piece along +X",
                worst,
                note=f", {len(overlaps)} positions at {_SLIDE_STEP:g} mm, most at {travel:.1f}",
            )
        ]
    )


#### Grille ####


def _grille_rays(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """A vertical ray anywhere over the top opening of a slit meets the back piece inside the deck; a ray along the slit's
    slope passes the deck."""
    back = _back(model)
    top, under = controller_tray.deck_z_span().end, controller_tray.deck_z_span().start
    angle = grille.slant_angle()
    down = (math.sin(angle), 0.0, -math.cos(angle))
    open_above: list[int] = []
    closed_along: list[int] = []
    slits = grille.slits()
    for index, slit in enumerate(slits):
        across = [point.x for point in slit.profile if point.z == top]
        row_y = slit.y_span.center
        width = max(across) - min(across)
        for part in range(_RAYS_PER_SLIT):
            position_x = min(across) + width * (part + 0.5) / _RAYS_PER_SLIT
            hit = solids.top_hit(back, position_x, row_y, _RAY_TOP_Z, _RAY_FAR_Z)
            if hit is None or not under < hit < top - _RAY_TOLERANCE:
                open_above.append(index)
                break
        start = ((min(across) + max(across)) / 2 - down[0] / -down[2], row_y, top + 1.0)
        through = (top + 1.0 - under) / -down[2]
        if any(distance < through + 1.0 for distance in solids.ray_distances(back, start, down)):
            closed_along.append(index)
    return [
        fit_results.check(
            "grille: no vertical line of sight through any slit",
            not open_above and bool(slits),
            f"{len(slits)} slits, {_RAYS_PER_SLIT} rays each; open from above: {sorted(set(open_above)) or 'none'}",
        ),
        fit_results.check(
            "grille: every slit is open along its own slope",
            not closed_along and bool(slits),
            f"{len(slits)} rays at {math.degrees(angle):.2f} degrees, blocked: {closed_along or 'none'}",
        ),
    ]


def _openings(back: solids.Solid, height: float) -> list[manifold3d.CrossSection]:
    """The slits as cut through the deck at ``height``: the openings of that section but those round the button, the
    sensor and the USB plug."""
    half = floor.half_width()
    x_range = (controller_tray.panel_x() + _SECTION_EDGE, controller_tray.deck_top_front_x() - _SECTION_EDGE)
    opened = fit_plan.rectangle(x_range, (-half + _SECTION_EDGE, half - _SECTION_EDGE)) - back.slice(height)
    usb = powerboost.usb_opening()
    others = [
        (controller_tray.deck_hole_x(), constants.CONTROLLER_BUTTON_ROW_Y),
        (controller_tray.deck_hole_x(), constants.CONTROLLER_SENSOR_ROW_Y),
        (usb.x_span.center, usb.y_span.center),
    ]
    result: list[manifold3d.CrossSection] = []
    for part in opened.decompose():
        if not any(_covers(part, point) for point in others):
            result.append(part)
    return result


def _covers(section: manifold3d.CrossSection, point: tuple[float, float]) -> bool:
    marker = fit_plan.rectangle((point[0] - 0.05, point[0] + 0.05), (point[1] - 0.05, point[1] + 0.05))
    return float((section ^ marker).area()) > 0.0


def _zone_section(zone: models.PlanZone) -> manifold3d.CrossSection:
    shapes = [_section([(point.x, point.row_y) for point in outline]) for outline in zone.outlines]
    return manifold3d.CrossSection.batch_boolean(shapes, manifold3d.OpType.Add)


def _grille_section(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """Sections through the deck: the number and area of the slits are the layout's and none reaches into a solid zone."""
    back = _back(model)
    checks: list[mech_models.CheckResult] = []
    in_zones: list[str] = []
    counts: list[int] = []
    areas: list[mech_models.Labelled] = []
    for height in _SECTION_HEIGHTS:
        slits = _openings(back, height)
        counts.append(len(slits))
        areas.append(mech_models.Labelled(label=f"Z {height:g}", value=sum(float(slit.area()) for slit in slits)))
        opened = manifold3d.CrossSection.batch_boolean(slits, manifold3d.OpType.Add)
        for zone in grille.solid_zones():
            area = float((opened ^ _zone_section(zone)).area())
            if area > _AREA_ZERO:
                in_zones.append(f"{zone.name} at Z {height:g}: {area:.3f} mm^2")
    wanted = len(grille.slits())
    checks.append(
        fit_results.check(
            "grille: the number of slits in the sections of the deck is the layout's",
            all(count == wanted for count in counts),
            f"{counts} (expected {wanted})",
        )
    )
    checks.append(
        fit_results.all_equal(
            "grille: open area in the sections of the deck (mm^2)", areas, grille.open_area(), fit_plan.AREA_TOLERANCE
        )
    )
    checks.append(
        fit_results.check(
            "grille: no slit reaches into a solid zone", not in_zones, "; ".join(in_zones) or "none"
        )
    )
    return checks


#### Screws, inserts and tools ####


def _screw_heads(model: fit_assembly.Assembly) -> list[solids.Solid]:
    """The heads of the two joint screws, without their shafts."""
    screws = model.solid(controller_parts.PART_JOINT_SCREWS)
    for position in controller_joint.screw_positions():
        shaft = solids.cylinder(
            0, (constants.TRAY_START_X, controller_tray.deck_front_x()), (position.row_y, position.row_z),
            _SHAFT_CLIP_DIAMETER,
        )
        screws = solids.difference(screws, shaft)
    return solids.pieces(screws)


def _joint_screws(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The screws pass their holes, their heads sit on the back face of the panel and they reach into the
    inserts."""
    screws = model.solid(controller_parts.PART_JOINT_SCREWS)
    back = _back(model)
    others = {
        "the back piece": back,
        "the middle piece": _middle(model),
        "the controller board and its parts": model.union(list(controller_parts.BOARD_PART_NAMES)),
        "the battery plug": model.solid(controller_parts.PART_PLUG),
        "the battery": model.solid(controller_parts.PART_BATTERY),
    }
    checks = [
        fit_results.zero_volume(f"joint screws do not overlap {label}", solids.overlap_volume(screws, other))
        for label, other in others.items()
    ]
    seats: list[mech_models.Expected] = []
    for index, (position, head) in enumerate(zip(controller_joint.screw_positions(), _screw_heads(model), strict=False)):
        start = (constants.TRAY_START_X - 1.0, position.row_y + _HEAD_PROBE_OFFSET, position.row_z)
        face = start[0] + solids.distance_or_unbounded(solids.first_distance(back, start, solids.PLUS_X))
        label = f"screw {index + 1}"
        seats.append(mech_models.Expected(label=label, measured=solids.bounds(head).high[0], expected=face))
    checks.append(fit_results.all_match("joint screws: head on the face of the panel", seats))
    inserts = solids.bounds(model.solid(controller_parts.PART_JOINT_INSERTS))
    engagement = min(solids.bounds(screws).high[0], inserts.high[0]) - inserts.low[0]
    checks.append(fit_results.at_least("joint screws: length in their inserts", engagement, _MIN_ENGAGEMENT))
    return checks


def _joint_walls(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """Plastic round each insert hole of the joint, beyond its end, and under each screw head."""
    middle, back = _middle(model), _back(model)
    around: list[mech_models.Labelled] = []
    beyond: list[mech_models.Labelled] = []
    under: list[mech_models.Labelled] = []
    for index, hole in enumerate(controller_joint.insert_holes()):
        row_y, row_z = hole.y_span.start, hole.z_span.start
        middle_x = hole.x_span.center
        for label, direction in (
            ("+Y", solids.PLUS_Y), ("-Y", solids.MINUS_Y), ("+Z", solids.PLUS_Z), ("-Z", solids.MINUS_Z)
        ):
            hits = solids.ray_distances(middle, (middle_x, row_y, row_z), direction)
            wall = hits[1] - hits[0] if len(hits) > 1 else 0.0
            around.append(mech_models.Labelled(label=f"hole {index + 1} {label}", value=wall))
        hits = solids.ray_distances(middle, (hole.x_span.start - _CONTACT_STEP, row_y, row_z), solids.PLUS_X)
        deep = hits[1] - hits[0] if len(hits) > 1 else 0.0
        beyond.append(mech_models.Labelled(label=f"hole {index + 1}", value=deep))
        hits = solids.ray_distances(back, (constants.TRAY_START_X - 1.0, row_y + _HEAD_PROBE_OFFSET, row_z), solids.PLUS_X)
        cover = hits[1] - hits[0] if len(hits) > 1 else 0.0
        under.append(mech_models.Labelled(label=f"screw {index + 1}", value=cover))
    return [
        fit_results.smallest_at_least("walls round the insert holes of the joint", around, _MIN_BOSS_WALL),
        fit_results.smallest_at_least("boss beyond the end of each insert hole of the joint", beyond, _MIN_BEYOND_HOLE),
        fit_results.smallest_at_least("panel under each joint screw head", under, _MIN_UNDER_HEAD),
    ]


def _rod_along_x(x_range: solids.Range, row_y: float, row_z: float, diameter: float) -> solids.Solid:
    return solids.cylinder(0, x_range, (row_y, row_z), diameter)


def _tool_paths(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The insert iron reaches every insert straight, each with only the piece it is pressed into."""
    back, middle = _back(model), _middle(model)
    paths: list[tuple[str, solids.Solid, solids.Solid]] = []
    for index, hole in enumerate(powerboost.insert_holes()):
        path = _rod_along_x(
            (powerboost.back_x() + solids.CONTACT_PROBE, _POWERBOOST_IRON_START_X),
            hole.y_span.start, hole.z_span.start, _POWERBOOST_IRON_DIAMETER,
        )
        paths.append((f"{_POWERBOOST_IRON_DIAMETER:g} mm iron reaches PowerBoost insert {index + 1} from the front", path, back))
    for index, hole in enumerate(compartment.driver_screw_holes()):
        path = _rod_along_x(
            (constants.TRAY_START_X - _TOOL_REACH, hole.x_span.start - solids.CONTACT_PROBE),
            hole.y_span.start, hole.z_span.start, _INSERT_TOOL_DIAMETER,
        )
        paths.append((f"{_INSERT_TOOL_DIAMETER:g} mm iron reaches controller board insert {index + 1} from behind", path, back))
    for index, hole in enumerate(controller_joint.insert_holes()):
        path = _rod_along_x(
            (hole.x_span.start - _TOOL_REACH, hole.x_span.start - solids.CONTACT_PROBE),
            hole.y_span.start, hole.z_span.start, _INSERT_TOOL_DIAMETER,
        )
        paths.append((f"{_INSERT_TOOL_DIAMETER:g} mm iron reaches joint insert {index + 1} from the open back face", path, middle))
    return [
        fit_results.zero_volume(name, solids.overlap_volume(path, obstacle)) for name, path, obstacle in paths
    ]


def _screwdriver_sweeps(model: fit_assembly.Assembly) -> mech_models.Findings:
    """A screwdriver from behind reaches the joint screws with the controller board mounted, and the board's screws."""
    board = model.union(list(controller_parts.BOARD_PART_NAMES))
    obstacles = {"the back piece": _back(model), "the controller board and its parts": board}
    start = constants.TRAY_START_X - _TOOL_REACH
    result = mech_models.Findings()
    for index, screw in enumerate(solids.pieces(model.solid(controller_parts.PART_JOINT_SCREWS))):
        _, row_y, row_z = solids.center(screw)
        head = solids.bounds(screw).low[0]
        path = _rod_along_x((start, head - solids.CONTACT_PROBE), row_y, row_z, _SCREWDRIVER_DIAMETER)
        result = result + fit_sweeps.sweep_check(
            f"screwdriver reaches joint screw {index + 1} from the back end with the controller board mounted", path, obstacles
        )
    front = frames.driver_face_x(models.BoardSide.FRONT)
    screws = solids.clip(
        model.solid(controller_parts.PART_SCREWS), x_range=(-solids.UNBOUNDED, front - solids.CONTACT_PROBE)
    )
    for index, head_solid in enumerate(solids.pieces(screws)):
        extent = solids.bounds(head_solid)
        centre = solids.center(head_solid)
        path = _rod_along_x((start, extent.low[0] - solids.CONTACT_PROBE), centre[1], centre[2], _SCREWDRIVER_DIAMETER)
        result = result + fit_sweeps.sweep_check(
            f"screwdriver reaches controller board screw {index + 1} from the back end", path, obstacles
        )
    return result


#### The leaning card ####


def _wall_face(model: fit_assembly.Assembly) -> tuple[float, float]:
    """X of the foot of the face of the slanted wall on the floor, and its lean from vertical (radians), both from rays
    against the middle piece."""
    middle = _middle(model)
    low, high = _WALL_FACE_PROBES
    faces = [
        _WALL_PROBE_START_X
        - solids.distance_or_unbounded(solids.first_distance(middle, (_WALL_PROBE_START_X, 0.0, height), solids.MINUS_X))
        for height in (low, high)
    ]
    slope = (faces[0] - faces[1]) / (high - low)
    foot = faces[0] + slope * (low - controller_tray.floor_top_z())
    return foot, math.atan(slope)


def _card(model: fit_assembly.Assembly) -> solids.Solid:
    """The rear card: its bottom back edge on the floor at the foot of the wall, leaning on the wall's face."""
    foot, angle = _wall_face(model)
    up = (-math.sin(angle), math.cos(angle))
    out = (math.cos(angle), math.sin(angle))
    base = (foot + _CARD_STAND_OFF, controller_tray.floor_top_z())
    height, thickness = constants.CARD_HEIGHT, constants.CARD_THICKNESS
    corners = [
        base,
        (base[0] + thickness * out[0], base[1] + thickness * out[1]),
        (base[0] + height * up[0] + thickness * out[0], base[1] + height * up[1] + thickness * out[1]),
        (base[0] + height * up[0], base[1] + height * up[1]),
    ]
    section = _section(corners)
    width = constants.CARD_WIDTH
    return section.extrude(width).rotate((90.0, 0.0, 0.0)).translate((0.0, width / 2, 0.0))


def _card_edge_distances(card_x: float) -> list[mech_models.Measurement]:
    """Distance in plan from the top back edge of the rear card to the button, the sensor and the USB plug."""
    hole_x = controller_tray.deck_hole_x()
    usb = powerboost.usb_opening()
    rows = (
        ("button axis", hole_x),
        ("edge of the button hole", hole_x + constants.CONTROLLER_BUTTON_HOLE_DIAMETER / 2),
        ("edge of the button's solid zone", hole_x + constants.CONTROLLER_BUTTON_ZONE_RADIUS),
        ("edge of the sensor seat", hole_x + constants.CONTROLLER_SENSOR_SEAT_DIAMETER / 2),
        ("edge of the sensor's solid zone", hole_x + constants.CONTROLLER_SENSOR_ZONE_RADIUS),
        ("body of a mated USB plug", powerboost.usb_plug_box().x_span.end),
        ("edge of the USB opening", usb.x_span.end),
    )
    return [
        fit_results.measurement(f"rear card: top edge to the {label} in plan", card_x - position)
        for label, position in rows
    ]


def _card_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    card = _card(model)
    extent = solids.bounds(card)
    card_x = extent.low[0]
    lid_gap = constants.BOX_INNER_HEIGHT - extent.high[2]
    others = {
        "the tray": solids.union([_back(model), _middle(model)]),
        "the push button": model.solid(controller_parts.PART_BUTTON),
        "the light sensor": model.solid(controller_parts.PART_SENSOR),
    }
    zones = (
        ("button's solid zone", controller_tray.deck_hole_x() + constants.CONTROLLER_BUTTON_ZONE_RADIUS),
        ("sensor's solid zone", controller_tray.deck_hole_x() + constants.CONTROLLER_SENSOR_ZONE_RADIUS),
        ("body of a mated USB plug", powerboost.usb_plug_box().x_span.end),
    )
    checks = [
        fit_results.zero_volume(f"rear card does not overlap {label}", solids.overlap_volume(card, other))
        for label, other in others.items()
    ]
    checks += [
        fit_results.at_least(f"rear card: top edge clear of the {label} in plan", card_x - position, _MIN_CARD_EDGE)
        for label, position in zones
    ]
    checks.append(
        fit_results.equals(
            "rear card: gap to the lid equals that over a pile of ten cards",
            lid_gap,
            cards.stack_lid_clearance(constants.PILE_CARD_COUNT),
            _LID_GAP_TOLERANCE,
        )
    )
    return checks


#### Measurements ####


def _measurements(model: fit_assembly.Assembly) -> list[mech_models.Measurement]:
    _, angle = _wall_face(model)
    extent = solids.bounds(_card(model))
    low, high = grille.sight_band()
    screws = solids.bounds(model.solid(controller_parts.PART_JOINT_SCREWS))
    joint = solids.bounds(model.solid(controller_parts.PART_JOINT_INSERTS))
    hole = powerboost.insert_holes()[0]
    axis = (powerboost.back_x() + _CONTACT_STEP, hole.y_span.start, hole.z_span.start)
    room = solids.ray_distances(_back(model), axis, solids.PLUS_Z)
    open_area = sum(float(slit.area()) for slit in _openings(_back(model), _SECTION_HEIGHTS[1]))
    return [
        fit_results.measurement(
            "slanted wall: lean from vertical (degrees)", math.degrees(angle), math.degrees(controller_tray.lean_angle())
        ),
        fit_results.measurement(
            "rear card: gap to the lid", constants.BOX_INNER_HEIGHT - extent.high[2],
            cards.stack_lid_clearance(constants.PILE_CARD_COUNT),
        ),
        fit_results.measurement("pile of ten cards in a regular tray: gap to the lid", cards.stack_lid_clearance(constants.PILE_CARD_COUNT)),
        *_card_edge_distances(extent.low[0]),
        fit_results.measurement("grille: open area at the deck surface (mm^2)", open_area, grille.open_area()),
        fit_results.measurement("grille: open area across the flow (mm^2)", open_area * math.cos(grille.slant_angle()), grille.flow_area()),
        fit_results.measurement("grille: sight band, smallest angle from vertical (degrees)", math.degrees(low)),
        fit_results.measurement("grille: sight band, largest angle from vertical (degrees)", math.degrees(high)),
        fit_results.measurement(
            "joint screws: length in their inserts", min(screws.high[0], joint.high[0]) - joint.low[0],
            controller_joint.insert_engagement(),
        ),
        fit_results.measurement(
            "PowerBoost inserts: room from their axes to the underside of the deck, for the iron",
            room[0] if room else solids.UNBOUNDED,
            powerboost.iron_room(),
        ),
    ]
