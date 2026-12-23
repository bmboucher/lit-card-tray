"""
Fit checks of the spacer. Every check returns a list of problem strings; an empty list means the check passed.

The walls between cavities are measured on the plan of every cavity and the range of z it occupies (``features``).
"""

import itertools

import trimesh

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import features, geometry, models, spacer
from lit_card_tray.pcb.driver_board import contact_table
from lit_card_tray.pcb.driver_board import models as driver_models

OUTER_FACE_NAME: str = "outer face"
"""Name used for the outer faces of the spacer in a wall report."""

POCKET_FLOOR_NAME: str = "pocket floor"
"""Name used for the pocket floor in a wall report (the skin above a cavity that is closed at the top)."""

UNDERSIDE_NAME: str = "underside"
"""Name used for the underside of the spacer in a wall report (the skin under a cavity that is closed at the bottom)."""


def check_all(plan: models.SpacerPlan) -> list[str]:
    """Every check that needs only the plan and the driver board's contact table (checks 1 to 5 of the specification)."""
    return [
        *check_pin_positions(plan),
        *check_guide_holes(plan),
        *check_walls(plan),
        *check_hole_positions(plan),
        *check_compression(),
        *check_pin_fit(),
        *check_screws(plan),
        *check_inside_board(plan),
        *check_reliefs_in_pocket(plan),
    ]


def check_pin_positions(
    plan: models.SpacerPlan, contacts: list[driver_models.ContactRow] | None = None
) -> list[str]:
    """Every surface contact of the board under test has a pin of the plan at (``TEST_JIG_DUT_X`` + x,
    ``TEST_JIG_DUT_Y`` + y), within ``PCB_GEOMETRY_TOLERANCE``, and the plan has no other pin. The transform is restated
    here, not taken from ``geometry``, so that a mirrored or shifted frame there is caught."""
    rows = geometry.contact_rows() if contacts is None else contacts
    surface = [row for row in rows if row.kind in contact_table.SURFACE_KINDS]
    problems: list[str] = []
    for row in surface:
        pins = [pin for pin in plan.pins if (pin.reference, pin.pad) == (row.reference, row.pad)]
        if len(pins) != 1:
            problems.append(f"contact {row.reference}.{row.pad} has {len(pins)} pins, expected one")
            continue
        wanted_x = constants.TEST_JIG_DUT_X + row.x
        wanted_y = constants.TEST_JIG_DUT_Y + row.y
        if max(abs(pins[0].position.x - wanted_x), abs(pins[0].position.y - wanted_y)) > constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(
                f"pin {pins[0].name} is at ({pins[0].position.x}, {pins[0].position.y}), "
                f"expected ({wanted_x:.3f}, {wanted_y:.3f})"
            )
    known = {(row.reference, row.pad) for row in surface}
    problems += [f"pin {pin.name} touches no surface contact" for pin in plan.pins if (pin.reference, pin.pad) not in known]
    return problems


def check_guide_holes(plan: models.SpacerPlan) -> list[str]:
    """Every pogo pin of the geometry has exactly one guide hole, and the plan has no other."""
    guided = [feature.members[0] for feature in features.of_plan(plan) if feature.kind == features.FeatureKind.GUIDE]
    expected = [pin.name for pin in geometry.pogo_pins()]
    problems = [f"pin {name} has no guide hole" for name in expected if guided.count(name) != 1]
    problems += [f"guide hole of unknown pin {name}" for name in guided if name not in expected]
    return problems


def check_walls(plan: models.SpacerPlan) -> list[str]:
    """Every wall between two cavities, and between a cavity and an outer face, is at least ``TEST_JIG_MIN_WALL``."""
    return [
        f"wall of {wall.thickness:.3f} mm between {wall.first} and {wall.second} (minimum {constants.TEST_JIG_MIN_WALL})"
        for wall in walls(plan)
        if wall.thickness < constants.TEST_JIG_MIN_WALL - constants.PCB_GEOMETRY_TOLERANCE
    ]


def walls(plan: models.SpacerPlan) -> list[models.Wall]:
    """Thickness of every wall that can be thin, thinnest first: between cavities whose plan shapes are close and whose
    z ranges are within the minimum wall of each other, between cavities and the outer faces, between a cavity closed at
    the top and the pocket floor, and between a cavity closed at the bottom and the underside.

    Intended overlaps are left out: a guide hole inside the counterbore of its pin, counterbores that share a pin, and
    reliefs that overlap or are joined by a bridge (they make one cavity)."""
    bridged = _bridged_reliefs(plan)
    found = [
        wall
        for first, second in itertools.combinations(features.of_plan(plan), 2)
        if (wall := _wall_between(first, second, bridged)) is not None
    ]
    found += _outer_face_walls(plan)
    found += _skin_walls(plan)
    return sorted(found, key=lambda wall: wall.thickness)


def smallest_wall(plan: models.SpacerPlan) -> models.Wall:
    """The thinnest wall of the plan."""
    return walls(plan)[0]


def check_hole_positions(plan: models.SpacerPlan) -> list[str]:
    """Every guide hole is at least ``TEST_JIG_MIN_WALL`` inside the pocket; every insert hole is at least
    ``TEST_JIG_INSERT_EDGE_MARGIN`` from the outer faces."""
    inner = _grow(plan.pocket, -constants.TEST_JIG_MIN_WALL)
    problems = [
        f"guide hole {pin.name} is within {constants.TEST_JIG_MIN_WALL} mm of the pocket edge"
        for pin in plan.pins
        if not _circle_inside(pin.position, spacer.GUIDE_HOLE_RADIUS, inner)
    ]
    problems += [
        f"insert hole {hole.name} is closer than {constants.TEST_JIG_INSERT_EDGE_MARGIN} mm to an outer face"
        for hole in plan.inserts
        if not _circle_inside(hole.center, spacer.INSERT_HOLE_RADIUS, _grow(plan.body, -constants.TEST_JIG_INSERT_EDGE_MARGIN))
    ]
    return problems


def check_compression() -> list[str]:
    """The pins are compressed by 0.3 to 0.8 of their stroke, and the pocket is shallower than the board under test."""
    problems: list[str] = []
    compression = geometry.pin_compression()
    low = constants.TEST_JIG_COMPRESSION_MIN_FRACTION * constants.POGO_STROKE
    high = constants.TEST_JIG_COMPRESSION_MAX_FRACTION * constants.POGO_STROKE
    if not low <= compression <= high:
        problems.append(f"pin compression {compression:.3f} mm is outside {low:.3f} to {high:.3f} mm")
    if constants.TEST_JIG_POCKET_DEPTH >= constants.DRIVER_BOARD_THICKNESS:
        problems.append(f"pocket depth {constants.TEST_JIG_POCKET_DEPTH} is not below the board thickness")
    return problems


def check_pin_fit() -> list[str]:
    """The pin's barrel and plunger fit the guide hole, its flange the counterbore, and its tail the PCB hole and comes
    through."""
    guide = constants.TEST_JIG_GUIDE_HOLE_DIAMETER
    problems = [
        f"pin {name} diameter {diameter} is not smaller than the guide hole {guide}"
        for name, diameter in (
            ("body", constants.POGO_BODY_DIAMETER),
            ("plunger", constants.POGO_PLUNGER_DIAMETER),
        )
        if diameter >= guide
    ]
    if constants.POGO_FLANGE_DIAMETER >= constants.TEST_JIG_COUNTERBORE_DIAMETER:
        problems.append(
            f"pin flange diameter {constants.POGO_FLANGE_DIAMETER} is not smaller than the counterbore "
            f"{constants.TEST_JIG_COUNTERBORE_DIAMETER}"
        )
    if constants.POGO_FLANGE_THICKNESS >= constants.TEST_JIG_COUNTERBORE_DEPTH:
        problems.append(
            f"pin flange thickness {constants.POGO_FLANGE_THICKNESS} is not smaller than the counterbore depth "
            f"{constants.TEST_JIG_COUNTERBORE_DEPTH}"
        )
    if constants.POGO_TAIL_DIAMETER >= constants.POGO_HOLE_DRILL:
        problems.append(f"pin tail diameter {constants.POGO_TAIL_DIAMETER} is not smaller than the hole drill {constants.POGO_HOLE_DRILL}")
    if constants.POGO_TAIL_LENGTH <= constants.TEST_JIG_PCB_THICKNESS:
        problems.append(f"pin tail length {constants.POGO_TAIL_LENGTH} does not come through the {constants.TEST_JIG_PCB_THICKNESS} mm board")
    return problems


def check_screws(plan: models.SpacerPlan) -> list[str]:
    """Every insert hole opens to one face only, is deeper than the reach of its screw, is at least as deep as the insert
    and leaves the minimum wall at its closed end."""
    problems: list[str] = []
    for hole in plan.inserts:
        z_start, z_end = spacer.insert_z_range(plan, hole)
        depth = z_end - z_start
        underside = hole.face == models.InsertFace.UNDERSIDE
        passed_through = constants.TEST_JIG_PCB_THICKNESS if underside else constants.DRIVER_BOARD_THICKNESS
        reach = constants.SCREW_LENGTH - passed_through
        skin = plan.floor_height - depth
        if z_start <= 0.0 and z_end >= plan.floor_height:
            problems.append(f"insert hole {hole.name} opens to both faces")
        if depth <= reach:
            problems.append(f"insert hole {hole.name} is not deeper than the screw's reach ({depth:.3f} mm, reach {reach:.3f} mm)")
        if depth < constants.INSERT_LENGTH:
            problems.append(f"insert hole {hole.name} is shallower than the insert ({depth:.3f} mm)")
        if skin < constants.TEST_JIG_MIN_WALL - constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"insert hole {hole.name} leaves {skin:.3f} mm at its closed end (minimum {constants.TEST_JIG_MIN_WALL})")
    return problems


def check_inside_board(plan: models.SpacerPlan) -> list[str]:
    """The spacer lies inside the jig PCB."""
    if geometry.board_outline().contains_rect(plan.body):
        return []
    return ["the spacer reaches beyond the jig PCB"]


def check_reliefs_in_pocket(plan: models.SpacerPlan) -> list[str]:
    """Every relief lies inside the pocket, so that none cuts into the rim."""
    return [
        f"relief {relief.name} reaches beyond the pocket"
        for relief in plan.reliefs
        if not plan.pocket.contains_rect(relief.area, -constants.PCB_GEOMETRY_TOLERANCE)
    ]


def check_mesh(mesh: trimesh.Trimesh, plan: models.SpacerPlan) -> list[str]:
    """The exported mesh is watertight and its bounds equal the planned size within ``TEST_JIG_MESH_TOLERANCE``."""
    problems: list[str] = []
    if not mesh.is_watertight:
        problems.append("the mesh is not watertight")
    expected = (
        (plan.body.x_span.start, plan.body.y_span.start, 0.0),
        (plan.body.x_span.end, plan.body.y_span.end, plan.height),
    )
    for label, actual_corner, expected_corner in zip(("lower", "upper"), mesh.bounds, expected, strict=True):
        for axis, actual, wanted in zip("xyz", actual_corner, expected_corner, strict=True):
            if abs(float(actual) - wanted) > constants.TEST_JIG_MESH_TOLERANCE:
                problems.append(f"{label} bound {axis} is {float(actual):.3f}, expected {wanted:.3f}")
    return problems


###### PRIVATE ######


def _grow(rect: base_models.Rect, margin: float) -> base_models.Rect:
    return base_models.Rect(
        x_span=base_models.Span(start=rect.x_span.start - margin, end=rect.x_span.end + margin),
        y_span=base_models.Span(start=rect.y_span.start - margin, end=rect.y_span.end + margin),
    )


def _circle_inside(center: base_models.BoardPoint, radius: float, rect: base_models.Rect) -> bool:
    return (
        rect.x_span.start <= center.x - radius
        and center.x + radius <= rect.x_span.end
        and rect.y_span.start <= center.y - radius
        and center.y + radius <= rect.y_span.end
    )


def _bridged_reliefs(plan: models.SpacerPlan) -> set[frozenset[str]]:
    """Pairs of relief feature names that a bridge relief of the plan joins."""
    names = {relief.name for relief in plan.reliefs}
    return {
        frozenset((f"relief {first}", f"relief {second}"))
        for first, second in itertools.combinations(sorted(names), 2)
        if f"{first}+{second}" in names or f"{second}+{first}" in names
    }


def _wall_between(first: features.Feature, second: features.Feature, bridged: set[frozenset[str]]) -> models.Wall | None:
    """The wall between two cavities, or None when they are far apart or overlap on purpose."""
    if frozenset((first.name, second.name)) in bridged or _is_intended_overlap(first, second):
        return None
    z_gap = max(first.z_start - second.z_end, second.z_start - first.z_end, 0.0)
    if z_gap >= constants.TEST_JIG_MIN_WALL:
        return None
    plan_gap = float(first.shape.distance(second.shape))
    thickness = max(plan_gap, z_gap) if plan_gap == 0.0 or z_gap == 0.0 else (plan_gap**2 + z_gap**2) ** 0.5
    return models.Wall(first=first.name, second=second.name, thickness=thickness)


def _is_intended_overlap(first: features.Feature, second: features.Feature) -> bool:
    kinds = {first.kind, second.kind}
    if kinds == {features.FeatureKind.GUIDE, features.FeatureKind.COUNTERBORE}:
        return set(first.members) <= set(second.members) or set(second.members) <= set(first.members)
    if kinds == {features.FeatureKind.COUNTERBORE}:
        return bool(set(first.members) & set(second.members))
    if kinds == {features.FeatureKind.RELIEF}:
        return bool(first.shape.intersects(second.shape))
    return False


def _outer_face_walls(plan: models.SpacerPlan) -> list[models.Wall]:
    """Wall between each cavity and the nearest outer face; the front face (lower y) is left out for the cavities that
    open through it."""
    found: list[models.Wall] = []
    for feature in features.of_plan(plan):
        min_x, min_y, max_x, max_y = feature.shape.bounds
        distances = [
            min_x - plan.body.x_span.start,
            plan.body.x_span.end - max_x,
            plan.body.y_span.end - max_y,
        ]
        if not feature.opens_front:
            distances.append(min_y - plan.body.y_span.start)
        found.append(models.Wall(first=feature.name, second=OUTER_FACE_NAME, thickness=float(min(distances))))
    return found


def _skin_walls(plan: models.SpacerPlan) -> list[models.Wall]:
    """Wall between each cavity that is closed at the top and the pocket floor, and between each cavity that is closed at
    the bottom and the underside."""
    found: list[models.Wall] = []
    for feature in features.of_plan(plan):
        if not feature.opens_top:
            found.append(models.Wall(first=feature.name, second=POCKET_FLOOR_NAME, thickness=plan.floor_height - feature.z_end))
        if not feature.opens_bottom:
            found.append(models.Wall(first=feature.name, second=UNDERSIDE_NAME, thickness=feature.z_start))
    return found
