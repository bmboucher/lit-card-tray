"""
Fit checks of the controller tray: its two printed pieces, the joint between them, its deck and card bin, its faces, and its
place in the chain of rows. The board in the compartment and the parts in the deck are checked in
``fit_controller_board``.

The controller tray is in its own row frame (Y = 0 on its centreline), the frame of the regular tray, so the meshes of the
two trays can be compared directly and a neighbouring row is a copy moved sideways.
"""

import pathlib

import manifold3d
import numpy
import numpy.typing as npt
import trimesh

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, controller_tray, floor, joints
from lit_card_tray.mechanical import (
    controller_parts,
    fit_assembly,
    fit_chain,
    fit_closed,
    fit_joint,
    fit_overhang,
    fit_plan,
    fit_print,
    fit_results,
    mesh_models,
    solids,
)
from lit_card_tray.mechanical import models as mech_models

KIND_CHAMBER_ROOF: str = "control chamber roof"
"""Kind of the bridge of the deck over the control chamber in the support analysis."""

_CUT_PROBE: float = 1.0
_STRIP_HALF_WIDTH: float = 10.0
_FLOOR_PROBE_Z: tuple[float, float] = (0.2, 1.8)
_WALL_PROBE_Z: tuple[float, float] = (0.5, 8.5)
_DECK_TOLERANCE: float = 1.0e-3
_HOLE_EDGE_MARGIN: float = 0.05
_SIDE_STEP: float = 0.5
_SIDE_RAY_OFFSET: float = 1.0
_STL_SUFFIX: str = ".stl"


def load(cad_dir: pathlib.Path, cache_dir: pathlib.Path, stl_dir: pathlib.Path) -> mesh_models.ControllerMeshes:
    """The assembly parts of the controller tray with its printed pieces reloaded from the STL files as written."""
    meshes = controller_parts.export_all(cad_dir, cache_dir)
    printed = {name: solids.load_stl(stl_dir / f"{name}{_STL_SUFFIX}") for name in controller_parts.printed_piece_names()}
    return mesh_models.ControllerMeshes(printed=printed, assembly=meshes.assembly)


def measure_printed(printed: dict[str, trimesh.Trimesh]) -> mech_models.Findings:
    """Per-piece checks (watertight, one solid, extents, build volume) and the support analysis."""
    result = mech_models.Findings()
    for piece in controller_tray.printed_pieces():
        mesh = printed[piece.name]
        name = f"controller tray {piece.piece.value} body"
        solid = solids.from_mesh(mesh)
        result += mech_models.Findings(checks=[*fit_print.piece_checks(piece, mesh), fit_print.build_volume_check(name, solid)])
        result += fit_overhang.analyse(name, mesh, piece.piece, print_design(piece.piece))
    notes = [_stats_note(name, printed[name]) for name in controller_parts.printed_piece_names()]
    return result + mech_models.Findings(notes=notes)


def print_design(piece: models.PieceId) -> mech_models.PrintDesign:
    """What the layout says one piece of the controller tray has on its downward faces and on the bed."""
    bridges = _back_bridges() if piece == models.PieceId.BACK else []
    hole_tops = compartment.driver_screw_holes() if piece == models.PieceId.BACK else []
    return mech_models.PrintDesign(bridges=bridges, standing_area=standing_area(piece), hole_tops=hole_tops)


def standing_area(piece: models.PieceId) -> float:
    """Plan area on which one piece stands: the rails less the wire gap, the feet of the lower lugs, the floor of the card
    bin and the two walls of the bin."""
    shapes = [fit_plan.box_plan(box) for box in controller_tray.rim_solids()]
    shapes += [fit_plan.box_plan(lug.block) for lug in compartment.lugs() if lug.block.z_span.start <= constants.BOX_FLOOR_Z]
    walls = (controller_tray.bin_floor_box(), controller_tray.chamber_wall_box(), controller_tray.front_wall_box())
    union = manifold3d.CrossSection.batch_boolean(shapes, manifold3d.OpType.Add) - fit_plan.box_plan(controller_tray.rail_gap())
    union = manifold3d.CrossSection.batch_boolean([union, *(fit_plan.box_plan(box) for box in walls)], manifold3d.OpType.Add)
    return float((union ^ fit_plan.piece_region(piece, constants.BOX_FLOOR_Z)).area())


def measure_tray(model: fit_assembly.Assembly, regular: fit_assembly.Assembly) -> mech_models.Findings:
    """The joint, the deck, the card bin, the two side faces and the back end against that of the regular tray."""
    checks = [
        *_joint_checks(model),
        *_deck_checks(model),
        *_bin_checks(model),
        *_side_face_checks(model),
        *_back_end_checks(model, regular),
    ]
    return mech_models.Findings(checks=checks, measurements=_bin_measurements(model))


def measure_chain(model: fit_assembly.Assembly, regular: fit_assembly.Assembly) -> mech_models.Findings:
    """The pin header of the controller board in the socket of the first row, at the row pitch and with the trays touching."""
    header_row = mesh_models.HeaderRow(body=tray_body(model), header=model.solid(controller_parts.PART_HEADER))
    socket_row = fit_chain.socket_row(regular)
    result = mech_models.Findings()
    for gap, label in ((constants.ROW_PITCH - constants.TRAY_WIDTH, "at the row pitch"), (0.0, "trays touching")):
        name = f"controller tray to the first row, {label}"
        result += fit_chain.mate(header_row, socket_row, gap, -1.0, name)
        everything = model.union([item.name for item in model.items if item.name != controller_parts.PART_HEADER])
        neighbour = solids.union([socket_row.body, socket_row.board, socket_row.socket])
        moved = solids.translated(neighbour, (0.0, -(constants.TRAY_WIDTH + gap), 0.0))
        overlap = solids.overlap_volume(everything, moved)
        result += mech_models.Findings(
            checks=[fit_results.zero_volume(f"{name}: the two trays and what is on them do not overlap (the pins apart)", overlap)]
        )
    return result


def tray_body(model: fit_assembly.Assembly) -> solids.Solid:
    """The two pieces of the controller tray."""
    return model.union([controller_parts.PART_BACK_BODY, controller_parts.PART_FRONT_BODY])


###### PRIVATE ######

#### Printing ####


def _back_bridges() -> list[mech_models.ExpectedBridge]:
    """The top of the wire window (on support), the tops of the solder reliefs and the roof of the control chamber."""
    window = compartment.wire_window()
    chamber = controller_tray.chamber_box()
    faces = [
        (fit_overhang.KIND_WINDOW, window.z_span.end, window),
        *((fit_overhang.KIND_RELIEF, relief.z_span.end, relief) for relief in compartment.solder_reliefs()),
        (KIND_CHAMBER_ROOF, chamber.z_span.end, chamber),
    ]
    return [
        mech_models.ExpectedBridge(
            kind=kind,
            height=height,
            x_start=box.x_span.start,
            x_end=box.x_span.end,
            y_start=box.y_span.start,
            y_end=box.y_span.end,
            supported=kind == fit_overhang.KIND_WINDOW,
            area=box.x_span.length * box.y_span.length if kind == fit_overhang.KIND_WINDOW else None,
        )
        for kind, height, box in faces
    ]


def _stats_note(name: str, mesh: trimesh.Trimesh) -> str:
    stats = fit_print.piece_stats(name, mesh)
    return (
        f"{name}: volume {stats.volume_cm3:.3f} cm^3, mass {stats.mass_g:.1f} g at {constants.PETG_DENSITY_G_PER_CM3} g/cm^3, "
        f"watertight={stats.watertight}"
    )


#### Joint ####


def _joint_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    back = model.solid(controller_parts.PART_BACK_BODY)
    front = model.solid(controller_parts.PART_FRONT_BODY)
    outer = floor.half_width()
    shoulder = joints.key_shoulder_width()
    gaps = [
        _cut_gap("floor of the bin", back, front, (-_STRIP_HALF_WIDTH, _STRIP_HALF_WIDTH), _FLOOR_PROBE_Z),
        _cut_gap("+Y side wall", back, front, (outer - shoulder, outer), _WALL_PROBE_Z),
        _cut_gap("-Y side wall", back, front, (-outer, -outer + shoulder), _WALL_PROBE_Z),
    ]
    keys = fit_joint.keys_engage(back, front)
    return [
        fit_results.all_equal("controller tray pieces: gap along X on the cut", gaps, constants.JOINT_GAP),
        keys.model_copy(update={"name": "controller tray pieces: the keys engage (sideways move of the front piece)"}),
        fit_results.equals(
            "controller tray pieces: smallest distance between them",
            solids.min_gap(back, front),
            joints.smallest_piece_distance(),
            fit_results.ROUND_TOLERANCE_MM,
        ),
    ]


def _cut_gap(
    label: str, back: solids.Solid, front: solids.Solid, y_range: solids.Range, z_range: solids.Range
) -> mech_models.Labelled:
    cut = joints.split_x()
    strip = solids.clip(solids.union([back, front]), x_range=(cut - _CUT_PROBE, cut + _CUT_PROBE), y_range=y_range, z_range=z_range)
    ordered = solids.pieces_by_x(strip)
    gap = solids.bounds(ordered[1]).low[0] - solids.bounds(ordered[0]).high[0] if len(ordered) == 2 else float("nan")
    return mech_models.Labelled(label=label, value=gap)


#### Deck ####


def _deck_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """Vertical rays over the back end: the deck is closed except at the holes, and every ray above the board ends on it."""
    body = tray_body(model)
    x_range = (constants.TRAY_START_X, controller_tray.chamber_wall_x_span().end)
    points = fit_closed.grid(x_range, (-floor.half_width(), floor.half_width()), fit_closed.DECK_STEP)
    closed = numpy.abs(fit_closed.highest_surface([body], points) - constants.WALL_TOP_Z) <= _DECK_TOLERANCE
    holes = [*controller_tray.button_holes(), controller_tray.sensor_seat()]
    inside, edge = _in_holes(points, holes)
    wrong = int(((closed == inside) & ~edge).sum())
    board = model.union([controller_parts.PART_BOARD, controller_parts.PART_COMPONENTS, controller_parts.PART_HEADER])
    over_board = fit_closed.highest_surface([board], points) > constants.BOX_FLOOR_Z
    seen = int((over_board & ~closed).sum())
    return [
        fit_results.check(
            f"controller tray: the deck is closed from above except at the {len(holes) - 1} button hole and the sensor seat",
            wrong == 0 and bool(inside.any()),
            f"{len(points)} vertical rays at {fit_closed.DECK_STEP} mm over the back end, {wrong} differ from the layout "
            f"(closed at Z {constants.WALL_TOP_Z:.1f} outside the holes, open inside them)",
        ),
        fit_results.check(
            "controller tray: the controller board cannot be seen from above",
            seen == 0 and bool(over_board.any()),
            f"{int(over_board.sum())} vertical rays pass the board or its parts, {seen} of them do not end on the deck first",
        ),
    ]


def _in_holes(
    points: npt.NDArray[numpy.float64], holes: list[models.Cylinder]
) -> tuple[npt.NDArray[numpy.bool_], npt.NDArray[numpy.bool_]]:
    """For each (X, Y) point, whether it lies inside one of the vertical holes, and whether it is too near an edge to say."""
    inside = numpy.zeros(len(points), dtype=numpy.bool_)
    edge = numpy.zeros(len(points), dtype=numpy.bool_)
    for hole in holes:
        distance = numpy.hypot(points[:, 0] - hole.x_span.start, points[:, 1] - hole.y_span.start)
        inside |= distance < hole.radius
        edge |= numpy.abs(distance - hole.radius) < _HOLE_EDGE_MARGIN
    return inside, edge


#### Card bin ####


def _bin_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The bin is one open room: every vertical ray over it ends on its floor."""
    space = controller_tray.bin_space()
    body = tray_body(model)
    points = fit_closed.grid(
        (space.x_span.start, space.x_span.end), (space.y_span.start, space.y_span.end), fit_closed.GRID_STEP
    )
    heights = fit_closed.highest_surface([body], points)
    wrong = int((numpy.abs(heights - space.z_span.start) > _DECK_TOLERANCE).sum())
    return [
        fit_results.check(
            "controller tray: the card bin is one open room with a closed floor",
            wrong == 0,
            f"{len(points)} vertical rays at {fit_closed.GRID_STEP:.0f} mm, {wrong} do not end on the floor at Z "
            f"{space.z_span.start:.1f}",
        )
    ]


def _bin_measurements(model: fit_assembly.Assembly) -> list[mech_models.Measurement]:
    space = controller_tray.bin_space()
    body = tray_body(model)
    start = (space.x_span.center, 0.0, space.z_span.center)

    def reach(direction: solids.Vector) -> float:
        return solids.distance_or_unbounded(solids.first_distance(body, start, direction))

    length = reach(solids.PLUS_X) + reach(solids.MINUS_X)
    width = reach(solids.PLUS_Y) + reach(solids.MINUS_Y)
    depth = constants.WALL_TOP_Z - (start[2] - reach(solids.MINUS_Z))
    return [
        fit_results.measurement("controller tray card bin: length along X", length, space.x_span.length),
        fit_results.measurement("controller tray card bin: width between the side walls", width, space.y_span.length),
        fit_results.measurement("controller tray card bin: depth from the wall tops to the floor", depth, space.z_span.length),
    ]


#### Faces and back end ####


def _side_face_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """No opening through the +Y side wall, and nothing of the tray or what is on it beyond its face."""
    body = tray_body(model)
    half = floor.half_width()
    cut_low = joints.split_x() - constants.WALL_TOP_Z * numpy.tan(numpy.radians(constants.LEAN_ANGLE))
    cut_high = joints.split_x() + constants.JOINT_KEY_DEPTH
    open_rays = 0
    count = 0
    for position_x in numpy.arange(constants.TRAY_START_X + _SIDE_STEP / 2, constants.TRAY_END_X, _SIDE_STEP):
        if cut_low - _SIDE_STEP <= position_x <= cut_high + _SIDE_STEP:
            continue
        for position_z in numpy.arange(constants.BOX_FLOOR_Z + _SIDE_STEP / 2, constants.WALL_TOP_Z, _SIDE_STEP):
            start = (float(position_x), half + _SIDE_RAY_OFFSET, float(position_z))
            distance = solids.distance_or_unbounded(solids.first_distance(body, start, solids.MINUS_Y))
            count += 1
            open_rays += int(abs(distance - _SIDE_RAY_OFFSET) > _DECK_TOLERANCE)
    farthest = max(solids.bounds(model.solid(item.name)).high[1] for item in model.items)
    return [
        fit_results.check(
            "controller tray: the +Y side wall has no opening",
            open_rays == 0,
            f"{count} rays along Y at {_SIDE_STEP} mm (the joint between the pieces left out), {open_rays} do not meet the face",
        ),
        fit_results.at_most("controller tray: nothing of the tray or what is on it beyond its +Y face", farthest, half),
    ]


def _back_end_checks(model: fit_assembly.Assembly, regular: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """Up to the front face of the compartment wall the two trays differ only by the connector notch the controller tray
    does not have on its +Y side."""
    end = compartment.compartment_wall_span().end
    span = (-solids.UNBOUNDED, end)
    mine = solids.clip(tray_body(model), x_range=span)
    theirs = solids.clip(regular.whole_body(), x_range=span)
    missing = solids.volume(solids.difference(theirs, mine))
    extra = solids.difference(mine, theirs)
    notch = compartment.connector_notches()[0]
    window = solids.block(
        (notch.x_span.start, notch.x_span.end),
        (notch.y_span.start - solids.CONTACT_PROBE, notch.y_span.end + solids.CONTACT_PROBE),
        (notch.z_span.start - solids.CONTACT_PROBE, notch.z_span.end + solids.CONTACT_PROBE),
    )
    return [
        fit_results.zero_volume("controller tray: back end lacks nothing that the regular tray has", missing),
        fit_results.zero_volume(
            "controller tray: back end has no plastic beyond the regular tray outside the +Y connector notch",
            solids.volume(solids.difference(extra, window)),
        ),
        fit_results.check(
            "controller tray: the +Y connector notch of the regular tray is filled",
            solids.volume(extra) > constants.INTERFERENCE_TOLERANCE_MM3,
            f"{solids.volume(extra):.3f} mm^3 of plastic where the regular tray has the notch (expected more than 0)",
        ),
    ]
