# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (shapely ships incomplete type information; this file only calls it)
"""
Checks of the jig that need only the plan. Every check returns a ``CheckResult``: its name, its measured values and a
list of problems, which is empty when it passed.
"""

import itertools
import math

import shapely

from lit_card_tray import constants
from lit_card_tray.bevel_jig import geometry, models

TOLERANCE: float = 1e-6
"""Rounding allowed when a computed length is compared with its limit."""


def check_all(plan: models.JigPlan) -> list[models.CheckResult]:
    """Every check that needs only the plan, in the order of the report."""
    return [
        check_tip(plan),
        check_fine_cut(plan),
        check_paper_clearance(plan),
        check_cross_bar(plan),
        check_index_holes(plan),
        check_screws(plan),
        check_insert_walls(plan),
        check_spring(plan),
        check_blank_fit(plan),
        check_footprint(plan),
        check_counterbore_walls(plan),
    ]


def check_tip(plan: models.JigPlan) -> models.CheckResult:
    """With the FINE bar and the carrier pressed down, the finished tip is on the paper and the finished length is the sheet
    length, at every setting. The length with the carrier centred in its holes is reported without a limit."""
    heights: list[float] = []
    lengths: list[float] = []
    problems: list[str] = []
    for angle in plan.angles:
        height = plan.to_base(angle, plan.stop_bar_fine.front_u + plan.finished_length, 0.0)[1]
        length = _sanded_length(plan, plan.stop_bar_fine, angle)
        heights.append(height)
        lengths.append(length)
        if abs(height) > constants.BEVEL_JIG_TIP_HEIGHT_LIMIT + TOLERANCE:
            problems.append(f"at {angle:g} degrees the tip is {height:+.3f} from the paper")
        if abs(length - constants.DIVIDER_SHEET_LENGTH) > constants.BEVEL_JIG_LENGTH_LIMIT + TOLERANCE:
            problems.append(f"at {angle:g} degrees the finished length is {length:.3f}")
    # A carrier left centred stands the radial play higher, so the paper stops the cut that much sooner along the sheet.
    centred = [
        length + plan.hole_lift / math.sin(math.radians(angle))
        for angle, length in zip(plan.angles, lengths, strict=True)
    ]
    detail = (
        f"with the carrier pressed down, tip height {_per_angle(plan, heights, '+.3f')} (limit +/-{constants.BEVEL_JIG_TIP_HEIGHT_LIMIT:g}); "
        f"finished length {_per_angle(plan, lengths, '.3f')} (limit {constants.DIVIDER_SHEET_LENGTH:g} "
        f"+/-{constants.BEVEL_JIG_LENGTH_LIMIT:g}). For information, no limit: left centred in its holes "
        f"({plan.hole_lift:g} higher, the play of a screw in its hole) the finished length would be "
        f"{_per_angle(plan, centred, '.3f')}"
    )
    return models.CheckResult(name="1 tip on the paper", problems=problems, detail=detail)


def check_fine_cut(plan: models.JigPlan) -> models.CheckResult:
    """The FINE pass cuts a little deeper, measured normal to the paper, than the COARSE pass."""
    step = plan.stop_bar_fine.front_u - plan.stop_bar_coarse.front_u
    depths = [step * math.sin(math.radians(angle)) for angle in plan.angles]
    low, high = constants.BEVEL_JIG_FINE_CUT_RANGE
    problems = [
        f"at {angle:g} degrees the COARSE cut ends {depth:.3f} shallower"
        for angle, depth in zip(plan.angles, depths, strict=True)
        if not low - TOLERANCE <= depth <= high + TOLERANCE
    ]
    detail = f"COARSE shallower than FINE by {_per_angle(plan, depths, '.3f')} (limit {low:g} to {high:g})"
    return models.CheckResult(name="2 fine pass depth", problems=problems, detail=detail)


def check_paper_clearance(plan: models.JigPlan) -> models.CheckResult:
    """Everything but the feet and the sheet stays above the paper."""
    limit = constants.BEVEL_JIG_PAPER_CLEARANCE
    lowest = min(
        (plan.to_base(angle, u, v)[1], name, angle)
        for angle in plan.angles
        for name, points in geometry.assembly_outlines(plan).items()
        for u, v in points
    )
    base = plan.base
    base_lowest = {
        "cheek belly": base.strip.vertical[0],
        "cross bar": base.cross_bar.vertical[0],
    }
    problems = [
        f"{name} is {height:.3f} above the paper" for name, height in base_lowest.items() if height < limit - TOLERANCE
    ]
    if lowest[0] < limit - TOLERANCE:
        problems.append(f"the {lowest[1]} is {lowest[0]:.3f} above the paper at {lowest[2]:g} degrees")
    detail = (
        f"lowest point of the carrier assembly {lowest[0]:.3f} ({lowest[1]} at {lowest[2]:g} degrees), of the base "
        f"{min(base_lowest.values()):.3f} (limit {limit:g})"
    )
    return models.CheckResult(name="3 clear of the paper", problems=problems, detail=detail)


def check_cross_bar(plan: models.JigPlan) -> models.CheckResult:
    """The carrier assembly does not meet the rear cross bar at any setting."""
    bar = shapely.Polygon(plan.base.cross_bar.corners)
    gaps = [
        min(
            float(shapely.Polygon(geometry.posed(plan, angle, points)).distance(bar))
            for points in geometry.assembly_outlines(plan).values()
        )
        for angle in plan.angles
    ]
    limit = constants.BEVEL_JIG_CROSS_BAR_CLEARANCE
    problems = [
        f"at {angle:g} degrees the carrier assembly is {gap:.3f} from the cross bar"
        for angle, gap in zip(plan.angles, gaps, strict=True)
        if gap < limit - TOLERANCE
    ]
    detail = f"smallest gap {min(gaps):.3f} (limit {limit:g})"
    return models.CheckResult(name="4 carrier clear of the cross bar", problems=problems, detail=detail)


def check_index_holes(plan: models.JigPlan) -> models.CheckResult:
    """Material between the index holes and from them to the cheek outline. Where the holes are is measured on the
    exported base by the mesh checks."""
    centers = [(hole.x, hole.z) for hole in plan.index_holes]
    web = min(math.dist(first, second) for first, second in itertools.pairwise(centers))
    web -= constants.BEVEL_JIG_CLEARANCE_HOLE_DIAMETER
    margin = _cheek_margin(plan)
    pivot_margin = _pivot_margin(plan)

    problems: list[str] = []
    if web < constants.BEVEL_JIG_INDEX_WEB - TOLERANCE:
        problems.append(f"only {web:.3f} between neighbouring index holes")
    if margin < constants.BEVEL_JIG_CHEEK_MARGIN - TOLERANCE:
        problems.append(f"only {margin:.3f} from a hole or the recess to the cheek outline")
    if pivot_margin < constants.BEVEL_JIG_PIVOT_MARGIN - TOLERANCE:
        problems.append(f"only {pivot_margin:.3f} around the pivot counterbore")
    detail = (
        f"web {web:.3f} (limit {constants.BEVEL_JIG_INDEX_WEB:g}), margin to the outline {margin:.3f} "
        f"(limit {constants.BEVEL_JIG_CHEEK_MARGIN:g}), around the pivot counterbore {pivot_margin:.3f} (limit "
        f"{constants.BEVEL_JIG_PIVOT_MARGIN:g}); radius about the pivot hole "
        f"{math.dist(centers[0], (0.0, plan.pivot_hole_height)):.3f}"
    )
    return models.CheckResult(name="5 index holes", problems=problems, detail=detail)


def check_screws(plan: models.JigPlan) -> models.CheckResult:
    """Every screw has enough thread in its insert and does not reach the bottom of the hole."""
    threads = {screw.name: constants.SCREW_LENGTH - screw.floor - screw.gap for screw in plan.screws}
    depth = constants.BEVEL_JIG_INSERT_HOLE_DEPTH
    problems = [
        f"{name}: {thread:.3f} of thread (needs {constants.BEVEL_JIG_MIN_THREAD:g}, the hole is {depth:g} deep)"
        for name, thread in threads.items()
        if not constants.BEVEL_JIG_MIN_THREAD - TOLERANCE <= thread <= depth
    ]
    listed = ", ".join(f"{name} {thread:.2f}" for name, thread in threads.items())
    detail = f"{len(plan.screws)} screws; thread in the insert: {listed} (limit {constants.BEVEL_JIG_MIN_THREAD:g})"
    return models.CheckResult(name="6 screw engagement", problems=problems, detail=detail)


def check_insert_walls(plan: models.JigPlan) -> models.CheckResult:
    """Plastic round every insert hole, to the faces of the carrier and to the other holes."""
    walls = [(_face_wall(plan, hole), f"{hole.name} and an outer face") for hole in plan.insert_holes]
    walls += [
        (_box_distance(first, second), f"{first.name} and {second.name}")
        for first, second in itertools.combinations(plan.insert_holes, 2)
    ]
    limit = constants.BEVEL_JIG_INSERT_WALL
    problems = [f"wall of {wall:.3f} at {names}" for wall, names in walls if wall < limit - TOLERANCE]
    thinnest = min(walls)
    detail = f"{len(plan.insert_holes)} holes; thinnest wall {thinnest[0]:.3f} ({thinnest[1]}; limit {limit:g})"
    return models.CheckResult(name="7 walls of the insert holes", problems=problems, detail=detail)


def check_spring(plan: models.JigPlan) -> models.CheckResult:
    """The bump is deflected by every sheet, the beam clears every sheet and the beam's bending stress is limited."""
    spring = plan.spring
    preload = constants.BEVEL_JIG_SHEET_MIN_THICKNESS - spring.bump_top_v
    clearance = spring.beam_underside_v - constants.BEVEL_JIG_SHEET_MAX_THICKNESS
    deflection = max(constants.BEVEL_JIG_SHEET_MAX_THICKNESS - spring.bump_top_v, 0.0)

    # Beam fixed at both ends with a load at the middle: stress = 12 E deflection thickness / span^2.
    modulus = constants.BEVEL_JIG_PETG_MODULUS_MPA
    stress = 12 * modulus * deflection * spring.beam_thickness / spring.span**2
    inertia = spring.width * spring.beam_thickness**3 / 12
    force = 192 * modulus * inertia * deflection / spring.span**3

    margin = constants.BEVEL_JIG_SPRING_MARGIN
    problems: list[str] = []
    if preload < margin - TOLERANCE:
        problems.append(f"the bump is deflected only {preload:.3f} by the thinnest sheet")
    if clearance < margin - TOLERANCE:
        problems.append(f"the beam clears the thickest sheet by only {clearance:.3f}")
    if stress > constants.BEVEL_JIG_SPRING_STRESS_LIMIT_MPA:
        problems.append(f"the bending stress is {stress:.1f} MPa")
    detail = (
        f"thinnest sheet deflects the bump {preload:.3f} and the beam clears the thickest by {clearance:.3f} (limits "
        f"{margin:g}); at the thickest, deflection {deflection:.2f}, stress {stress:.1f} MPa (limit "
        f"{constants.BEVEL_JIG_SPRING_STRESS_LIMIT_MPA:g}), force about {force:.0f} N"
    )
    return models.CheckResult(name="8 spring", problems=problems, detail=detail)


def check_blank_fit(plan: models.JigPlan) -> models.CheckResult:
    """The blank fits between the spring blocks and reaches past the nose and below the paper."""
    play = (plan.spring.span - plan.sheet_width) / 2
    low, high = constants.BEVEL_JIG_SHEET_PLAY_RANGE
    front = plan.stop_bar_fine.front_u
    end = front + plan.blank_length
    nose = max(u for u, _ in plan.carrier_profile)
    rear_x = plan.base.rear_foot.horizontal[0]
    corners = [plan.to_base(angle, end, plan.sheet_thickness) for angle in plan.angles]
    tilts = [math.degrees(math.atan2(-z, x - rear_x)) for x, z in corners]

    problems: list[str] = []
    if not low - TOLERANCE <= play <= high + TOLERANCE:
        problems.append(f"the play at each side is {play:.3f}")
    if end <= nose:
        problems.append(f"the blank ends at u {end:.2f}, not past the nose at {nose:g}")
    problems += [
        f"at {angle:g} degrees the blank does not reach the paper"
        for angle, (_, z) in zip(plan.angles, corners, strict=True)
        if z >= 0.0
    ]
    detail = (
        f"play {play:.3f} a side (limit {low:g} to {high:g}); blank ends {end - nose:.2f} past the nose; lowest corner "
        f"before sanding {_per_angle(plan, [z for _, z in corners], '+.2f')}; the jig starts tilted by "
        f"{_per_angle(plan, tilts, '.2f')} degrees"
    )
    return models.CheckResult(name="9 blank fit", problems=problems, detail=detail)


def check_footprint(plan: models.JigPlan) -> models.CheckResult:
    """The width over the feet."""
    width = plan.base.outer_width
    limit = constants.BEVEL_JIG_MIN_FOOT_WIDTH
    problems = [] if width >= limit - TOLERANCE else [f"the width over the feet is only {width:.2f}"]
    detail = f"width over the feet {width:.2f} (limit {limit:g})"
    return models.CheckResult(name="10 footprint", problems=problems, detail=detail)


def check_counterbore_walls(plan: models.JigPlan) -> models.CheckResult:
    """Wall beside every counterbore of every part: in the stop bars, the spring bar's end blocks and the cheeks."""
    radius = constants.BEVEL_JIG_COUNTERBORE_DIAMETER / 2
    walls: list[tuple[float, str]] = []
    for bar in (plan.stop_bar_coarse, plan.stop_bar_fine):
        beside = (bar.screw_u - bar.back_u, bar.front_u - bar.screw_u, bar.length / 2 - bar.screw_y)
        walls.append((min(beside) - radius, f"{bar.grit.value} stop bar"))
    spring = plan.spring
    blocks = (spring.width / 2, spring.outer_width / 2 - spring.screw_y, spring.screw_y - spring.span / 2)
    walls.append((min(blocks) - radius, "spring bar"))
    walls.append((min(_cheek_margin(plan), _pivot_margin(plan)), "cheeks"))

    limit = constants.BEVEL_JIG_COUNTERBORE_WALL
    problems = [f"wall of {wall:.3f} beside a counterbore of the {name}" for wall, name in walls if wall < limit - TOLERANCE]
    detail = f"{', '.join(f'{name} {wall:.2f}' for wall, name in walls)} (limit {limit:g})"
    return models.CheckResult(name="11 walls beside the counterbores", problems=problems, detail=detail)


def base_overhang(plan: models.JigPlan) -> float:
    """Steepest overhang of the base's cheek outline printed upside down, in degrees from the vertical: of the edges that
    face the bed without lying on it."""
    top = plan.base.top_z
    steepest = 0.0
    points = list(geometry.cheek_outline(plan).exterior.coords)
    for (start_x, start_z), (end_x, end_z) in zip(points, points[1:]):
        # The outline runs counter-clockwise, so the outward normal of an edge is (rise, -run).
        run, rise = end_x - start_x, end_z - start_z
        toward_bed = -run / math.hypot(run, rise)  # upward in use is toward the bed in print
        on_bed = abs(start_z - top) < TOLERANCE and abs(end_z - top) < TOLERANCE
        if toward_bed > TOLERANCE and not on_bed:
            steepest = max(steepest, math.degrees(math.asin(min(toward_bed, 1.0))))
    return steepest


###### PRIVATE ######


def _per_angle(plan: models.JigPlan, values: list[float], number_format: str) -> str:
    return ", ".join(
        f"{angle:g}: {format(value, number_format)}" for angle, value in zip(plan.angles, values, strict=True)
    )


def _sanded_length(plan: models.JigPlan, bar: models.StopBar, angle: float) -> float:
    """Length of the sheet after sanding until the paper plane cuts the rear face (v = 0)."""
    reference_u = bar.front_u + plan.finished_length
    height = plan.to_base(angle, reference_u, 0.0)[1]
    return plan.finished_length + height / math.sin(math.radians(angle))


def _cheek_margin(plan: models.JigPlan) -> float:
    """Smallest material between a counterbore or the recess and the outline of the cheek with its feet."""
    outline = geometry.cheek_outline(plan)
    radius = constants.BEVEL_JIG_COUNTERBORE_DIAMETER / 2
    openings = [geometry.disc((0.0, plan.pivot_hole_height), radius), geometry.index_recess(plan, radius)]
    if not all(outline.contains(opening) for opening in openings):
        return 0.0
    return min(float(outline.exterior.distance(opening)) for opening in openings)


def _pivot_margin(plan: models.JigPlan) -> float:
    """Smallest material around the pivot counterbore."""
    outline = geometry.cheek_outline(plan)
    opening = geometry.disc((0.0, plan.pivot_hole_height), constants.BEVEL_JIG_COUNTERBORE_DIAMETER / 2)
    return float(outline.exterior.distance(opening)) if outline.contains(opening) else 0.0


def _face_wall(plan: models.JigPlan, hole: models.InsertHole) -> float:
    """Smallest wall between the hole and a face of the carrier other than the one it opens in. The ledge, which only
    adds material, is left out."""
    profile = shapely.Polygon(plan.carrier_profile)
    radius = hole.diameter / 2
    half_width = plan.carrier_width / 2
    if hole.face != models.HoleFace.REFERENCE:
        center = shapely.Point(hole.u, hole.v)
        outline = float(profile.exterior.distance(center)) - radius if profile.contains(center) else 0.0
        return min(outline, plan.carrier_width - hole.depth)
    (u_low, u_high), _, _ = hole.bounds
    on_reference = [u for u, v in plan.carrier_profile if v == 0.0]
    skin = -hole.depth - min(v for _, v in plan.carrier_profile)
    return min(u_low - min(on_reference), max(on_reference) - u_high, half_width - abs(hole.y) - radius, skin)


def _box_distance(first: models.InsertHole, second: models.InsertHole) -> float:
    gaps = [
        max(first_low - second_high, second_low - first_high, 0.0)
        for (first_low, first_high), (second_low, second_high) in zip(first.bounds, second.bounds, strict=True)
    ]
    return math.hypot(*gaps)
