"""
Checks on the four printed pieces as written to ``mechanical/stl/``: watertight, solids, extents, build volume, support,
mass.
"""

import pathlib

import trimesh

from lit_card_tray import constants, models
from lit_card_tray.layout import floor, joints
from lit_card_tray.mechanical import fit_overhang, fit_results, parts, solids
from lit_card_tray.mechanical import models as mech_models

_CM3_PER_MM3: float = 1.0e-3
_STL_SUFFIX: str = ".stl"


def load_stls(stl_dir: pathlib.Path) -> dict[str, trimesh.Trimesh]:
    """Reload the four STL files (the pieces as delivered) by piece name."""
    return {name: solids.load_stl(stl_dir / f"{name}{_STL_SUFFIX}") for name in parts.printed_piece_names()}


def measure(printed: dict[str, trimesh.Trimesh]) -> mech_models.Findings:
    """Per-piece checks (watertight, solids, extents, build volume), the support analysis and the body/pipe overlaps."""
    result = mech_models.Findings()
    for piece in joints.printed_pieces():
        mesh = printed[piece.name]
        result += mech_models.Findings(checks=piece_checks(piece, mesh))
    for piece, mesh in print_objects(printed).items():
        name = f"tray {piece.value} body with light pipes"
        result += fit_overhang.analyse(name, mesh_of(mesh), piece)
        result += mech_models.Findings(checks=[build_volume_check(name, mesh)])
    result += mech_models.Findings(interferences=[body_pipe_overlap(printed, piece) for piece in parts.pieces()])
    return result


def print_objects(printed: dict[str, trimesh.Trimesh]) -> dict[models.PieceId, solids.Solid]:
    """What is printed in one go: each body with its light pipes (print frame, the piece standing on its rails)."""
    objects: dict[models.PieceId, solids.Solid] = {}
    for piece in parts.pieces():
        body = printed[parts.tray_part_name(piece, mech_models.TraySelector.BODY)]
        pipes = printed[parts.tray_part_name(piece, mech_models.TraySelector.LIGHT_PIPES)]
        objects[piece] = solids.union([solids.from_mesh(body), solids.from_mesh(pipes)])
    return objects


def mesh_of(solid: solids.Solid) -> trimesh.Trimesh:
    """The triangle mesh of a solid."""
    return solids.to_mesh(solid)


def body_pipe_overlap(printed: dict[str, trimesh.Trimesh], piece: models.PieceId) -> mech_models.Interference:
    """Overlap of the body and the light pipes of one piece, which touch on sloped faces."""
    body = solids.from_mesh(printed[parts.tray_part_name(piece, mech_models.TraySelector.BODY)])
    pipes = solids.from_mesh(printed[parts.tray_part_name(piece, mech_models.TraySelector.LIGHT_PIPES)])
    return mech_models.Interference(
        first_label=f"printed tray {piece.value} body",
        second_label=f"printed tray {piece.value} light pipes",
        volume_mm3=solids.overlap_volume(body, pipes),
        tolerance_mm3=constants.TOUCHING_OVERLAP_TOLERANCE_MM3,
    )


def mesh_stats(printed: dict[str, trimesh.Trimesh]) -> list[mech_models.MeshStats]:
    """Volume and mass of each printed piece, and of everything printed."""
    stats = [piece_stats(name, printed[name]) for name in parts.printed_piece_names()]
    total = mech_models.MeshStats(
        name="all four pieces",
        watertight=all(item.watertight for item in stats),
        volume_cm3=sum(item.volume_cm3 for item in stats),
        mass_g=sum(item.mass_g for item in stats),
    )
    return [*stats, total]


def piece_checks(
    piece: models.PrintedPiece, mesh: trimesh.Trimesh, protrusion: float = 0.0
) -> list[mech_models.CheckResult]:
    """Whether one piece is watertight, holds the layout's number of solids and has the layout's extents; ``protrusion`` is how
    far the layout lets it reach beyond its +Y face."""
    solid = solids.from_mesh(mesh)
    actual = solids.bounds(solid)
    expected = _expected_bounds(piece, protrusion)
    tolerance = constants.EXPECTATION_TOLERANCE_MM
    matches = all(
        abs(actual.low[axis] - expected.low[axis]) <= tolerance and abs(actual.high[axis] - expected.high[axis]) <= tolerance
        for axis in range(3)
    )
    wanted = len(piece.slot_indices) if piece.kind == models.PieceKind.LIGHT_PIPES else 1
    count = len(solids.pieces(solid))
    return [
        fit_results.check(f"{piece.name} is watertight", bool(mesh.is_watertight), f"watertight={bool(mesh.is_watertight)}"),
        fit_results.check(
            f"{piece.name} is {'one solid per slot' if wanted > 1 else 'one solid'}",
            count == wanted,
            f"{count} solids (expected {wanted})",
        ),
        fit_results.check(
            f"{piece.name} bounding box equals the layout's extents",
            matches,
            f"min {_fmt(actual.low)} max {_fmt(actual.high)} (expected min {_fmt(expected.low)} max {_fmt(expected.high)})",
        ),
    ]


def build_volume_check(name: str, solid: solids.Solid) -> mech_models.CheckResult:
    """Whether one printed object fits the printer."""
    size = solids.bounds(solid).size
    limit = constants.PRINTER_BUILD_VOLUME
    return fit_results.check(
        f"{name} fits the build volume",
        all(extent <= bound for extent, bound in zip(size, limit, strict=True)),
        f"extent {_fmt(size)} (at most {_fmt(limit)})",
    )


def in_row_frame(piece: models.PrintedPiece, solid: solids.Solid) -> solids.Solid:
    """A printed piece turned and moved from its print frame back into the row frame."""
    turned = solid.rotate((180.0, 0.0, 0.0)) if piece.deck_down else solid
    return solids.translated(turned, (0.0, 0.0, piece.print_z_offset))


def piece_stats(name: str, mesh: trimesh.Trimesh) -> mech_models.MeshStats:
    """Volume and mass of one printed piece."""
    volume_cm3 = float(mesh.volume) * _CM3_PER_MM3
    return mech_models.MeshStats(
        name=name,
        watertight=bool(mesh.is_watertight),
        volume_cm3=volume_cm3,
        mass_g=volume_cm3 * constants.PETG_DENSITY_G_PER_CM3,
    )


###### PRIVATE ######


def _expected_bounds(piece: models.PrintedPiece, protrusion: float) -> mech_models.Bounds:
    half = floor.inner_half_width() if piece.kind == models.PieceKind.LIGHT_PIPES else floor.half_width()
    if piece.deck_down:
        return mech_models.Bounds(
            low=(piece.x_span.start, -(half + protrusion), piece.print_z_offset - piece.z_span.end),
            high=(piece.x_span.end, half, piece.print_z_offset - piece.z_span.start),
        )
    return mech_models.Bounds(
        low=(piece.x_span.start, -half, piece.z_span.start - piece.print_z_offset),
        high=(piece.x_span.end, half + protrusion, piece.z_span.end - piece.print_z_offset),
    )


def _fmt(values: tuple[float, float, float]) -> str:
    return f"({values[0]:.3f}, {values[1]:.3f}, {values[2]:.3f})"
