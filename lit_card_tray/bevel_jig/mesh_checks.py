# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (manifold3d and trimesh ship incomplete type information; this file only calls them)
"""Checks of the exported meshes: each part on its own, and the assembled jig at every setting."""

import itertools

import numpy
import trimesh

from lit_card_tray import constants
from lit_card_tray.bevel_jig import angle_checks, assembly, checks, hole_checks, label_checks, models, reference, scad
from lit_card_tray.mechanical import solids

_BELOW_PAPER: float = -0.001
"""Height below which a solid counts as being under the paper; the feet rest at z = 0."""

_FIRST_LAYERS_Z: float = 0.1
"""Height above the bed at which the printed base is sectioned to see that its cross bar lies on the bed."""


def check_all(
    plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh], shapes: reference.Shapes
) -> list[models.CheckResult]:
    """Every check of the meshes; ``shapes`` are the references of the texts."""
    return [
        check_parts(plan, meshes),
        check_assembly(plan, meshes),
        check_print_orientation(plan, meshes),
        hole_checks.check_cheek_holes(plan, meshes),
        hole_checks.check_screws_and_inserts(plan, meshes),
        label_checks.check_labels(plan, meshes, shapes),
        angle_checks.check_angle_labels(plan, meshes, shapes),
    ]


def expected_bounds(plan: models.JigPlan, part: models.Part) -> models.Box:
    """Bounding box of a part in its print frame; not for the words, whose size depends on the font."""
    base, spring = plan.base, plan.spring
    if part == models.Part.BASE:
        half = base.outer_width / 2
        rear, front = base.strip.horizontal
        return models.Box(low=(rear, -half, 0.0), high=(front, half, base.top_z))
    if part == models.Part.SPRING_BAR:
        half = spring.outer_width / 2
        left, right = spring.span_u
        return models.Box(low=(left, -half, 0.0), high=(right, half, spring.height))
    if part == models.Part.CARRIER:
        offset = scad.print_offset(plan)
        us = [u for u, _ in plan.carrier_profile]
        half = plan.carrier_width / 2
        return models.Box(low=(min(us), -half, 0.0), high=(max(us), half, offset + plan.ledge.vertical[1]))
    if part.is_text:
        raise ValueError(f"{part.value} has no planned bounds")
    bar = plan.stop_bar(models.Grit.COARSE if part == models.Part.STOP_BAR_COARSE else models.Grit.FINE)
    return models.Box(low=(bar.back_u, -bar.length / 2, 0.0), high=(bar.front_u, bar.length / 2, bar.height))


def check_parts(plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]) -> models.CheckResult:
    """Each STL is closed; each part is one solid with the planned bounding box (the words: see their own check)."""
    problems: list[str] = []
    sizes: list[str] = []
    for part, mesh in meshes.items():
        if not mesh.is_watertight:
            problems.append(f"{part.value} is not closed")
            continue
        extent = " x ".join(f"{float(size):.2f}" for size in mesh.extents)
        sizes.append(f"{part.value} {extent}")
        if part.is_text:
            continue
        count = len(solids.pieces(solids.from_mesh(mesh)))
        if count != 1:
            problems.append(f"{part.value} has {count} separate solids")
        expected = expected_bounds(plan, part)
        for actual_corner, wanted_corner in zip(mesh.bounds, (expected.low, expected.high), strict=True):
            for axis, actual, wanted in zip("xyz", actual_corner, wanted_corner, strict=True):
                if abs(float(actual) - wanted) > constants.BEVEL_JIG_MESH_TOLERANCE:
                    problems.append(f"{part.value}: bound {axis} is {float(actual):.3f}, expected {wanted:.3f}")
    missing = [part.value for part in models.Part if part not in meshes]
    problems += [f"{name} was not exported" for name in missing]
    return models.CheckResult(name="12 printed parts", problems=problems, detail="; ".join(sizes))


def spring_overlap(plan: models.JigPlan) -> float:
    """Volume that the unloaded bump of the spring bar and a sheet of nominal thickness share: the designed deflection
    of the spring, which the rigid meshes cannot show."""
    depth = max(plan.sheet_thickness - plan.spring.bump_top_v, 0.0)
    return depth * (plan.spring.bump_width + depth) * plan.spring.bump_length


def check_assembly(plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]) -> models.CheckResult:
    """At every setting and with either stop bar, nothing overlaps (apart from the bump's designed deflection into the
    sheet) and only the part of the blank that is to be sanded away is below the paper."""
    problems: list[str] = []
    worst = 0.0
    removed: list[float] = []
    for angle, grit in itertools.product(plan.angles, models.Grit):
        where = f"{angle:g} degrees, {grit.value} bar"
        parts = assembly.assembled(plan, meshes, grit, angle)
        sheet = assembly.sheet_solid(plan, grit, angle)
        worst = max(worst, _overlaps(plan, parts, sheet, where, problems))
        for part, solid in parts.items():
            under = solids.volume(solids.clip(solid, z_range=(-solids.UNBOUNDED, _BELOW_PAPER)))
            if under > constants.TOUCHING_OVERLAP_TOLERANCE_MM3:
                problems.append(f"{where}: {part.value} has {under:.3f} mm3 below the paper")
        lowest = solids.bounds(parts[models.Part.BASE]).low[2]
        if abs(lowest) > -_BELOW_PAPER:
            problems.append(f"{where}: the feet are at z {lowest:.3f}, not on the paper")
        under_sheet = solids.volume(solids.clip(sheet, z_range=(-solids.UNBOUNDED, 0.0)))
        removed.append(under_sheet)
        if under_sheet <= 0.0:
            problems.append(f"{where}: no part of the blank is below the paper")
    detail = (
        f"{len(plan.angles) * len(models.Grit)} assemblies; largest overlap beyond the spring's deflection "
        f"{worst:.4f} mm3 (limit {constants.TOUCHING_OVERLAP_TOLERANCE_MM3:g}), deflection volume "
        f"{spring_overlap(plan):.2f} mm3; blank below the paper {min(removed):.0f} to {max(removed):.0f} mm3, "
        "no printed part below it"
    )
    return models.CheckResult(name="13 assembly", problems=problems, detail=detail)


def check_print_orientation(plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]) -> models.CheckResult:
    """How each part is printed; the overhang of the base's outline, and that its cross bar lies on the bed. Only the
    base's outline is computed; the bridges are listed, not measured."""
    steepest = checks.base_overhang(plan)
    limit = constants.BEVEL_JIG_OVERHANG_LIMIT
    ring = (constants.BEVEL_JIG_COUNTERBORE_DIAMETER - constants.BEVEL_JIG_CLEARANCE_HOLE_DIAMETER) / 2
    first_layers = solids.from_mesh(meshes[models.Part.BASE]).slice(_FIRST_LAYERS_Z).to_polygons()
    loops = len([loop for loop in first_layers if len(numpy.asarray(loop)) > 2])

    problems: list[str] = []
    if steepest > limit + checks.TOLERANCE:
        problems.append(f"the base's outline overhangs {steepest:.1f} degrees")
    if loops != 1:
        problems.append(f"the first layers of the base are {loops} outlines: the cross bar is not on the bed")
    detail = (
        "base upside down (flat tops and cross bar on the bed, one connected outline there), carrier on its back, stop "
        "bars on their backs with the raised words on top, spring bar on its outer face. Computed: steepest overhang "
        f"of the base's cheek outline {steepest:.1f} degrees from vertical (limit {limit:g}). Not computed, printed "
        "as bridges: the holes and counterbores through the base's cheeks, the carrier's side insert holes, and the "
        f"spring bar's two screw seats (a ring {ring:g} wide over a {constants.BEVEL_JIG_COUNTERBORE_DIAMETER:g} "
        "counterbore)"
    )
    return models.CheckResult(name="14 print orientation", problems=problems, detail=detail)


###### PRIVATE ######


def _overlaps(
    plan: models.JigPlan, parts: dict[models.Part, solids.Solid], sheet: solids.Solid, where: str, problems: list[str]
) -> float:
    """Record every pair that overlaps by more than expected; return the largest excess."""
    named = [(part.value, solid) for part, solid in parts.items()] + [("sheet", sheet)]
    worst = 0.0
    for (first_name, first), (second_name, second) in itertools.combinations(named, 2):
        spring_pair = (first_name, second_name) == (models.Part.SPRING_BAR.value, "sheet")
        expected = spring_overlap(plan) if spring_pair else 0.0
        excess = abs(solids.overlap_volume(first, second) - expected)
        worst = max(worst, excess)
        if excess > constants.TOUCHING_OVERLAP_TOLERANCE_MM3:
            problems.append(
                f"{where}: {first_name} and {second_name} overlap by {excess:.4f} mm3 more or less than planned"
            )
    return worst
