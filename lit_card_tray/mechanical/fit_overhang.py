"""Printability: which downward faces of a printed piece need support and which are bridges the design contains.

The faces come from ``fit_patches``. Some surfaces are printed on support by design: on the regular tray the underside of
the floor and the top of the wire window (a bridge longer than ``MAX_BRIDGE_SPAN``), on the back piece of the controller
tray, which lies deck down, the faces of the two foot blocks. Every other horizontal patch must be one of the faces the
layout contains, found by its plan rectangle and height, and the number of patches of each kind must be the layout's.
Sloped patches must be the tops of the round horizontal holes.
"""

import collections

import trimesh

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, floor, joints, profile
from lit_card_tray.mechanical import fit_patches, fit_plan, fit_results, solids
from lit_card_tray.mechanical import models as mech_models

MAX_BRIDGE_SPAN: float = 12.0
"""Longest unsupported horizontal span that is accepted."""

KIND_FLOOR: str = "floor underside"
KIND_WINDOW: str = "wire window top"
KIND_RELIEF: str = "solder relief top"
KIND_CAVITY: str = "cavity ceiling"
KIND_INSERT: str = "insert hole end"
KIND_ROOF: str = "hollow roof"
KIND_FOOT_BLOCK: str = "foot block face"
"""The face of a foot block of the controller tray's back piece that looks into the compartment, printed on support."""

_MATCH_HEIGHT: float = 0.02
"""Largest difference between the height of a patch and of the face of the layout it is matched with."""

_MATCH_PLAN: float = 0.1
"""Largest difference between an edge of the plan rectangle of a patch and of the face of the layout (the holes are
polygons, so the rectangle round a hole is that much smaller)."""

_HEIGHT_DECIMALS: int = 2
"""Heights of bridges are grouped to this many decimals (hundredths of a millimetre)."""


def patches(mesh: trimesh.Trimesh, bed_z: float = 0.0) -> list[mech_models.BridgePatch]:
    """Connected groups of the downward faces of ``mesh`` steeper than a 45 degree overhang, off the bed."""
    return fit_patches.patches(mesh, bed_z)


def expected_bridges(piece: models.PieceId) -> list[mech_models.ExpectedBridge]:
    """The horizontal downward faces of one body piece that the layout contains, with their plan rectangles (print-frame
    heights are row-frame Z)."""
    window = compartment.wire_window()
    floor_x_start, floor_y_start, floor_x_end, floor_y_end = fit_plan.floor_bounds(piece)
    entries = [
        mech_models.ExpectedBridge(
            kind=KIND_FLOOR,
            height=constants.BODY_BOTTOM_Z,
            x_start=floor_x_start,
            x_end=floor_x_end,
            y_start=floor_y_start,
            y_end=floor_y_end,
            supported=True,
            area=fit_plan.floor_area(piece),
        )
    ]
    if piece == models.PieceId.BACK:
        entries += _back_end_faces(window)
    for cavity in floor.cavities():
        if joints.body_piece_at_underside(cavity.x_span.center) == piece:
            entries += _cavity_roofs(cavity)
    for hole in floor.led_insert_holes():
        if joints.body_piece_at_underside(hole.x_span.start) == piece:
            entries.append(
                _rectangle(
                    KIND_INSERT,
                    hole.z_span.end,
                    models.Span(start=hole.x_span.start - hole.radius, end=hole.x_span.start + hole.radius),
                    models.Span(start=hole.y_span.start - hole.radius, end=hole.y_span.start + hole.radius),
                )
            )
    return entries


def driver_hole_tops(piece: models.PieceId) -> list[models.Cylinder]:
    """The round horizontal driver screw holes of one body piece, whose tops are sloped overhangs."""
    return [hole for hole in compartment.driver_screw_holes() if joints.body_piece_at_underside(hole.x_span.end) == piece]


def regular_design(piece: models.PieceId) -> mech_models.PrintDesign:
    """What the layout says one body piece of the regular tray has on its downward faces and on the bed."""
    return mech_models.PrintDesign(
        bridges=expected_bridges(piece), standing_area=fit_plan.standing_area(piece), hole_tops=driver_hole_tops(piece)
    )


def analyse(
    name: str,
    mesh: trimesh.Trimesh,
    piece: models.PieceId | models.ControllerPieceId | None = None,
    design: mech_models.PrintDesign | None = None,
) -> mech_models.Findings:
    """The checks and findings on the support a printed object needs (print frame, bed at Z = 0).

    For a body piece (``piece`` given) each face that the design prints on support must be found once at its place with
    the layout's area, and the area standing on the bed is compared with the layout's. Every other horizontal patch must be an expected face (by plan rectangle and height), the number of
    faces of each kind must be the layout's, and none may float. ``design`` gives the faces of a piece that is not one of
    the regular tray; without it they are those of the regular piece ``piece``.
    """
    if design is None and isinstance(piece, models.PieceId):
        design = regular_design(piece)
    found = patches(mesh)
    horizontal = [patch for patch in found if patch.horizontal]
    sloped = [patch for patch in found if not patch.horizontal]
    expected = design.bridges if design is not None else []
    matches = _match(horizontal, expected)
    supported = [patch for patch, item in matches.matched if item.supported]
    others = [patch for patch in found if patch not in supported]
    widest = max((patch.span for patch in others), default=0.0)
    checks = [
        fit_results.at_most(f"{name}: widest unsupported span", widest, MAX_BRIDGE_SPAN, f", {len(others)} patches"),
        _contained(name, matches, expected),
        _floating(name, horizontal),
        _sloped_check(name, sloped, design.hole_tops if design is not None else []),
    ]
    passed = all(check.passed for check in checks)
    notes = [f"{name}: bridges at print Z {height:.2f}: {text}" for height, text in _group_by_height(horizontal, supported)]
    if sloped:
        notes.append(
            f"{name}: {len(sloped)} sloped overhang patches between 45 degrees and horizontal, widest span "
            f"{max(patch.span for patch in sloped):.2f}"
        )
    if piece is not None and design is not None:
        checks += _supported_checks(name, mesh, piece, design, matches)
        notes += _support_notes(name, matches, passed)
    return mech_models.Findings(checks=checks, notes=notes)


###### PRIVATE ######


def _cavity_roofs(cavity: models.Rect) -> list[mech_models.ExpectedBridge]:
    """The two strips of a cavity roof that the opening under its divider sheet leaves, behind it and in front of it."""
    station = round((cavity.x_span.center - constants.FIRST_SLOT_CENTER_X) / constants.SLOT_PITCH)
    top = profile.cavity_top_z()
    behind = models.Span(start=cavity.x_span.start, end=profile.plane_x(station, 0.0, top))
    in_front = models.Span(start=profile.plane_x(station, profile.ledge_edge_v(), top), end=cavity.x_span.end)
    return [_rectangle(KIND_CAVITY, top, strip, cavity.y_span) for strip in (behind, in_front)]


def _rectangle(kind: str, height: float, x_span: models.Span, y_span: models.Span) -> mech_models.ExpectedBridge:
    return mech_models.ExpectedBridge(
        kind=kind, height=height, x_start=x_span.start, x_end=x_span.end, y_start=y_span.start, y_end=y_span.end
    )


def _back_end_faces(window: models.Box) -> list[mech_models.ExpectedBridge]:
    """The top of the wire window (on support), the tops of the solder reliefs and the roof of the hollow."""
    roof_start = compartment.compartment_wall_span().end
    half = floor.inner_half_width()
    entries = [
        mech_models.ExpectedBridge(
            kind=KIND_WINDOW,
            height=window.z_span.end,
            x_start=window.x_span.start,
            x_end=window.x_span.end,
            y_start=window.y_span.start,
            y_end=window.y_span.end,
            supported=True,
            area=window.x_span.length * window.y_span.length,
        )
    ]
    entries += [_rectangle(KIND_RELIEF, relief.z_span.end, relief.x_span, relief.y_span) for relief in compartment.solder_reliefs()]
    entries.append(
        _rectangle(
            KIND_ROOF,
            compartment.hollow_roof_z(),
            models.Span(start=roof_start, end=roof_start + compartment.hollow_roof_length()),
            models.Span(start=-half, end=half),
        )
    )
    return entries


def _fits(patch: mech_models.BridgePatch, item: mech_models.ExpectedBridge) -> bool:
    return (
        abs(patch.height - item.height) <= _MATCH_HEIGHT
        and abs(patch.x_start - item.x_start) <= _MATCH_PLAN
        and abs(patch.x_end - item.x_end) <= _MATCH_PLAN
        and abs(patch.y_start - item.y_start) <= _MATCH_PLAN
        and abs(patch.y_end - item.y_end) <= _MATCH_PLAN
    )


def _match(horizontal: list[mech_models.BridgePatch], expected: list[mech_models.ExpectedBridge]) -> mech_models.BridgeMatches:
    """Each patch takes the first unused face of the layout it fits; the rest are unexpected, and unused faces are missing."""
    result = mech_models.BridgeMatches()
    unused = list(expected)
    for patch in horizontal:
        item = next((each for each in unused if _fits(patch, each)), None)
        if item is None:
            result.unexpected.append(patch)
        else:
            unused.remove(item)
            result.matched.append((patch, item))
    result.missing = unused
    return result


def _place(kind: str, height: float, x_start: float, y_start: float) -> str:
    return f"{kind} at Z {height:.2f}, X {x_start:.2f}, Y {y_start:.2f}"


def _contained(name: str, matches: mech_models.BridgeMatches, expected: list[mech_models.ExpectedBridge]) -> mech_models.CheckResult:
    """Every horizontal patch is a face of the layout (plan rectangle and height) and each kind has the layout's number."""
    wanted = collections.Counter(item.kind for item in expected)
    got = collections.Counter(item.kind for _, item in matches.matched)
    counts = ", ".join(f"{kind} {got[kind]} of {wanted[kind]}" for kind in wanted) or "none expected"
    unexpected = [_place("unexpected patch", patch.height, patch.x_start, patch.y_start) + f" ({patch.width:.2f} x {patch.length:.2f})" for patch in matches.unexpected]
    missing = [_place(f"missing {item.kind}", item.height, item.x_start, item.y_start) for item in matches.missing]
    return fit_results.check(
        f"{name}: every horizontal bridge is one the design contains (matched by plan rectangle and height; the number of each kind is the layout's)",
        not unexpected and not missing,
        f"{counts}; unexpected: {'; '.join(unexpected) or 'none'}; missing: {'; '.join(missing) or 'none'}",
    )


def _floating(name: str, horizontal: list[mech_models.BridgePatch]) -> mech_models.CheckResult:
    floating = [patch for patch in horizontal if not patch.anchored]
    return fit_results.check(
        f"{name}: every horizontal patch is anchored (at least one boundary edge has material below it)",
        not floating,
        f"{len(horizontal)} patches, floating: "
        + ("; ".join(_place("patch", patch.height, patch.x_start, patch.y_start) for patch in floating) or "none"),
    )


def _supported_checks(
    name: str,
    mesh: trimesh.Trimesh,
    piece: models.PieceId | models.ControllerPieceId,
    design: mech_models.PrintDesign,
    matches: mech_models.BridgeMatches,
) -> list[mech_models.CheckResult]:
    """Each face printed on support is found once, with the layout's area; the area on the bed is the layout's."""
    checks: list[mech_models.CheckResult] = []
    for item in design.bridges:
        if not item.supported or item.area is None:
            continue
        found = [patch for patch, each in matches.matched if each == item]
        area = sum(patch.area for patch in found)
        checks.append(
            fit_results.check(
                f"{name}: the {item.kind} is one connected patch at its place", len(found) == 1, f"{len(found)} patches matched"
            )
        )
        checks.append(
            fit_results.equals(
                f"{name}: area of the {item.kind} printed on support (mm^2)", area, item.area, fit_plan.AREA_TOLERANCE
            )
        )
        base = "the bed" if item.support_base == 0.0 else f"the face the support stands on, at print Z {item.support_base:g}"
        checks.append(
            fit_results.zero_volume(
                f"{name}: the space under the {item.kind} is open down to {base} (volume of the piece in the column under it, mm^3)",
                solids.overlap_volume(solids.from_mesh(mesh), _column(piece, item)),
                constants.TOUCHING_OVERLAP_TOLERANCE_MM3,
                " (limit for faces that touch the column's walls)",
            )
        )
    checks.append(
        fit_results.equals(
            f"{name}: area standing on the bed, {design.standing_on} (mm^2)",
            fit_patches.bed_area(mesh),
            design.standing_area,
            fit_plan.AREA_TOLERANCE,
        )
    )
    return checks


def _column(piece: models.PieceId | models.ControllerPieceId, item: mech_models.ExpectedBridge) -> solids.Solid:
    """The space straight below a face printed on support, from what the support stands on to ``CONTACT_PROBE`` under the
    face."""
    height = item.height - solids.CONTACT_PROBE
    if item.kind == KIND_FOOT_BLOCK:
        region = fit_plan.rectangle((item.x_start, item.x_end), (item.y_start, item.y_end)) - fit_plan.lug_footprints()
        base = item.support_base + solids.CONTACT_PROBE
        return region.extrude(height - base).translate((0.0, 0.0, base))
    if item.kind == KIND_FLOOR and isinstance(piece, models.PieceId):
        return fit_plan.floor_region(piece).extrude(height)
    return solids.block((item.x_start, item.x_end), (item.y_start, item.y_end), (0.0, height))


def _support_notes(name: str, matches: mech_models.BridgeMatches, passed: bool) -> list[str]:
    """What is printed on support, and whether anything else needs it."""
    notes: list[str] = []
    for patch, item in matches.matched:
        if item.supported:
            notes.append(f"{name}: needs support for the {item.kind} at print Z {patch.height:.2f}: {patch.area:.1f} mm^2")
        if item.kind == KIND_WINDOW:
            notes.append(
                f"{name}: the top of the wire window is a bridge {patch.span:.1f} long and {patch.width:.1f} wide, longer than the "
                f"{MAX_BRIDGE_SPAN:.1f} accepted for an unsupported bridge, so it is counted as printed on support; the space "
                "under it is open down to the bed (checked); a printer that is trusted to bridge it may leave it unsupported"
            )
    if passed:
        notes.append(f"{name}: nothing else needs support")
    return notes


def _group_by_height(
    bridges: list[mech_models.BridgePatch], supported: list[mech_models.BridgePatch]
) -> list[tuple[float, str]]:
    by_height: dict[float, list[mech_models.BridgePatch]] = collections.defaultdict(list)
    for patch in bridges:
        if patch not in supported:
            by_height[round(patch.height, _HEIGHT_DECIMALS)].append(patch)
    lines: list[tuple[float, str]] = []
    for height in sorted(by_height):
        group = by_height[height]
        widest = max(group, key=lambda item: item.span)
        lines.append(
            (height, f"{len(group)} patches, largest span {widest.span:.3f} ({widest.width:.3f} wide, {widest.length:.3f} long)")
        )
    return lines


def _sloped_check(name: str, sloped: list[mech_models.BridgePatch], holes: list[models.Cylinder]) -> mech_models.CheckResult:
    """The sloped patches are the tops of the round horizontal holes of the piece, one each."""
    unused = list(holes)
    stray: list[mech_models.BridgePatch] = []
    for patch in sloped:
        hole = next((each for each in unused if _on_hole(patch, each)), None)
        if hole is None:
            stray.append(patch)
        else:
            unused.remove(hole)
    return fit_results.check(
        f"{name}: sloped overhangs are only the tops of the round horizontal holes (one each)",
        not stray and not unused,
        f"{len(sloped)} sloped patches for {len(holes)} holes, elsewhere: "
        + ("; ".join(_place("patch", patch.height, patch.x_start, patch.y_start) for patch in stray) or "none")
        + f"; holes without one: {len(unused)}",
    )


def _on_hole(patch: mech_models.BridgePatch, hole: models.Cylinder) -> bool:
    return (
        hole.x_span.start - _MATCH_PLAN <= patch.x_start
        and patch.x_end <= hole.x_span.end + _MATCH_PLAN
        and abs(hole.y_span.start - (patch.y_start + patch.y_end) / 2) <= hole.radius
        and abs(patch.height - (hole.z_span.start + hole.radius)) <= hole.radius
    )
