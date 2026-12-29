"""
Fit checks of the controller tray: its three printed pieces, the glued joint, its deck and card bin, its faces, and its
place in the chain of rows. The board in the compartment and the parts in the deck are checked in
``fit_controller_board``, the battery bay and the PowerBoost in ``fit_battery``, the screw joint, the seam and the grille
in ``fit_deck``.

The controller tray is in its own row frame (Y = 0 on its centreline), the frame of the regular tray, so the meshes of the
two trays can be compared directly and a neighbouring row is a copy moved sideways.
"""

import collections.abc
import pathlib

import manifold3d
import numpy
import numpy.typing as npt
import trimesh

from lit_card_tray import constants, models
from lit_card_tray.layout import (
    battery_bay,
    compartment,
    controller_joint,
    controller_tray,
    floor,
    grille,
    joints,
    powerboost,
)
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

KIND_BAY_ROOF: str = "battery bay roof"
"""Kind of the bridge of the flat top of the battery bay."""

KIND_PROGRAM_POCKET: str = "programming pocket top"
"""Kind of the roof of the pocket behind the solder joints of the programming header."""

KIND_HEAD_RECESS: str = "screw head recess top"
"""Kind of the ceiling of the recess for the head of a lower joint screw."""

_CUT_PROBE: float = 1.0
_STRIP_HALF_WIDTH: float = 10.0
_FLOOR_PROBE_Z: tuple[float, float] = (0.2, 1.8)
_WALL_PROBE_Z: tuple[float, float] = (0.5, 8.5)
_DECK_TOLERANCE: float = 1.0e-3
_HOLE_EDGE_MARGIN: float = 0.05
_SIDE_STEP: float = 0.5
_SIDE_RAY_OFFSET: float = 1.0
_STL_SUFFIX: str = ".stl"

_WALL_FACE_HEIGHTS: tuple[float, ...] = (3.0, 10.0, 20.0, 30.0, 40.0, 50.0, 55.0)
"""Heights at which the face of the slanted wall is probed from the card bin."""

_WALL_FACE_ROWS: tuple[float, ...] = (-28.0, -15.0, 0.0, 15.0, 28.0)
"""Rows (Y) along which the face of the slanted wall is probed."""

_WALL_PROBE_START_X: float = 60.0
"""X in the card bin from which those probes go toward the back end."""

_FLOOR_PROBE_HEIGHT: float = 0.001
"""Height above the floor at which the length of the flat floor is measured."""

_BORE_MARGIN: float = 0.02
"""How much the solids are grown that hold the allowed differences between the back end and that of the regular tray."""

_PRINT_FRAME_MATCH_MM3: float = 1.0
"""Largest volume by which a piece as written to its STL file may differ from the same piece of the assembly (the two are
separate exports). A mirrored or an upright back piece differs by hundreds of mm^3."""

def load(cad_dir: pathlib.Path, cache_dir: pathlib.Path, stl_dir: pathlib.Path) -> mesh_models.ControllerMeshes:
    """The assembly parts of the controller tray with its printed pieces reloaded from the STL files as written."""
    meshes = controller_parts.export_all(cad_dir, cache_dir)
    printed = {name: solids.load_stl(stl_dir / f"{name}{_STL_SUFFIX}") for name in controller_parts.printed_piece_names()}
    return mesh_models.ControllerMeshes(printed=printed, assembly=meshes.assembly)


def measure_printed(meshes: mesh_models.ControllerMeshes) -> mech_models.Findings:
    """Per-piece checks (watertight, one solid, extents, build volume, the STL against the assembly) and the support
    analysis."""
    result = mech_models.Findings()
    assembled = {item.spec.name: item.mesh for item in meshes.assembly}
    for piece in controller_tray.printed_pieces():
        identifier = models.ControllerPieceId(piece.piece.value)
        mesh = meshes.printed[piece.name]
        name = f"controller tray {identifier.value} body"
        solid = solids.from_mesh(mesh)
        protrusion = battery_bay.tongue_protrusion() if identifier == models.ControllerPieceId.MIDDLE else 0.0
        checks = [
            *fit_print.piece_checks(piece, mesh, protrusion),
            fit_print.build_volume_check(name, solid),
            _print_frame_check(name, piece, solid, solids.from_mesh(assembled[piece.name])),
        ]
        result += mech_models.Findings(checks=checks)
        result += fit_overhang.analyse(name, mesh, identifier, print_design(identifier))
    notes = [_stats_note(name, meshes.printed[name]) for name in controller_parts.printed_piece_names()]
    return result + mech_models.Findings(notes=notes)


def print_design(piece: models.ControllerPieceId) -> mech_models.PrintDesign:
    """What the layout says one piece of the controller tray has on its downward faces and on the bed, in its print
    frame."""
    if piece == models.ControllerPieceId.BACK:
        holes = [*compartment.driver_screw_holes(), *controller_joint.clearance_holes(), *powerboost.insert_holes()]
        return mech_models.PrintDesign(
            bridges=_back_bridges(),
            standing_area=standing_area(piece),
            hole_tops=[_turned_cylinder(hole) for hole in holes],
            standing_on="the top of the deck and of the back end",
        )
    bridges: list[mech_models.ExpectedBridge] = []
    hole_tops: list[models.Cylinder] = []
    if piece == models.ControllerPieceId.MIDDLE:
        bridges = [*_bay_roof_bridges(), *_head_recess_bridges()]
        hole_tops = controller_joint.insert_holes()
    return mech_models.PrintDesign(bridges=bridges, standing_area=standing_area(piece), hole_tops=hole_tops)


def standing_area(piece: models.ControllerPieceId) -> float:
    """Plan area on which one piece stands. The back piece lies on the top of its deck and of its back end. The middle and
    the front piece stand on the side rails, the floor of the card bin and the front wall, and the middle piece also on the
    floor under the battery bay (less the channel of the tongue, the finger scoop and the recesses of the lower joint
    screws) and on the tongue."""
    if piece == models.ControllerPieceId.BACK:
        return float(fit_plan.deck_top_region().area())
    return _card_part_standing_area(piece)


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
    """The three pieces of the controller tray."""
    return model.union(
        [controller_parts.PART_BACK_BODY, controller_parts.PART_MIDDLE_BODY, controller_parts.PART_FRONT_BODY]
    )


###### PRIVATE ######

#### Printing ####


def _print_frame_check(
    name: str, piece: models.PrintedPiece, printed: solids.Solid, assembled: solids.Solid
) -> mech_models.CheckResult:
    """The STL file is the piece of the assembly in its print frame: turned, not mirrored."""
    turned = fit_print.in_row_frame(piece, printed)
    differs = solids.volume(solids.difference(turned, assembled)) + solids.volume(solids.difference(assembled, turned))
    return fit_results.check(
        f"{name}: the STL, turned back into the row frame, is the piece of the assembly (volume that differs, mm^3)",
        differs <= _PRINT_FRAME_MATCH_MM3,
        f"{differs:.3f} (at most {_PRINT_FRAME_MATCH_MM3:g})",
    )


def _turned(box: models.Box) -> models.Box:
    """A box of the row frame in the print frame of the back piece: half a turn about X, the top of the deck on the bed."""
    top = constants.WALL_TOP_Z
    return models.Box(
        x_span=box.x_span,
        y_span=models.Span(start=-box.y_span.end, end=-box.y_span.start),
        z_span=models.Span(start=top - box.z_span.end, end=top - box.z_span.start),
    )


def _turned_cylinder(rod: models.Cylinder) -> models.Cylinder:
    """A cylinder of the row frame in the print frame of the back piece."""
    box = _turned(models.Box(x_span=rod.x_span, y_span=rod.y_span, z_span=rod.z_span))
    return models.Cylinder(axis=rod.axis, diameter=rod.diameter, x_span=box.x_span, y_span=box.y_span, z_span=box.z_span)


def _back_bridges() -> list[mech_models.ExpectedBridge]:
    """The faces of the two foot blocks (on support, which stands on the ceiling of the compartment), the ends of the two
    solder reliefs and the end of the programming header's pocket, in the print frame."""
    base = constants.WALL_TOP_Z - controller_tray.ceiling_z()
    half = constants.DRIVER_COMPARTMENT_HALF_WIDTH
    wall = compartment.compartment_wall_span().start
    faces: list[mech_models.ExpectedBridge] = []
    for block, region in zip(controller_tray.foot_blocks(), fit_plan.foot_block_faces(), strict=True):
        face = models.Box(
            x_span=models.Span(start=block.x_span.start, end=wall),
            y_span=models.Span(start=max(block.y_span.start, -half), end=min(block.y_span.end, half)),
            z_span=block.z_span,
        )
        turned = _turned(face)
        bridge = _bridge(fit_overhang.KIND_FOOT_BLOCK, turned.z_span.start, turned, float(region.area()))
        faces.append(bridge.model_copy(update={"support_base": base}))
    for relief in compartment.solder_reliefs():
        turned = _turned(relief)
        faces.append(_bridge(fit_overhang.KIND_RELIEF, turned.z_span.end, turned))
    pocket = _turned(controller_tray.program_header_relief())
    faces.append(_bridge(KIND_PROGRAM_POCKET, pocket.z_span.end, pocket))
    return faces


def _head_recess_bridges() -> list[mech_models.ExpectedBridge]:
    """The ceilings of the two recesses for the heads of the lower joint screws."""
    result: list[mech_models.ExpectedBridge] = []
    for recess in controller_joint.lower_head_recesses():
        height = models.Span(start=recess.z_span.end, end=recess.z_span.end)
        square = models.Box(
            x_span=models.Span(start=recess.x_span.start - recess.radius, end=recess.x_span.start + recess.radius),
            y_span=models.Span(start=recess.y_span.start - recess.radius, end=recess.y_span.start + recess.radius),
            z_span=height,
        )
        result.append(_bridge(KIND_HEAD_RECESS, height.end, square))
    return result


def _bay_roof_bridges() -> list[mech_models.ExpectedBridge]:
    """The two flat bay roofs: in the -Y wall behind the skin and in the +Y wall."""
    height = models.Span(start=battery_bay.bay_roof_z(), end=battery_bay.bay_roof_z())
    inner, half = floor.inner_half_width(), floor.half_width()
    spans = (models.Span(start=battery_bay.skin_y_span().end, end=-inner), models.Span(start=inner, end=half))
    return [
        _bridge(KIND_BAY_ROOF, height.end, models.Box(x_span=battery_bay.bay_roof_x_span(), y_span=span, z_span=height))
        for span in spans
    ]


def _bridge(kind: str, height: float, box: models.Box, area: float | None = None) -> mech_models.ExpectedBridge:
    """An expected horizontal face over the plan rectangle of ``box``; with an ``area`` it is printed on support."""
    return mech_models.ExpectedBridge(
        kind=kind,
        height=height,
        x_start=box.x_span.start,
        x_end=box.x_span.end,
        y_start=box.y_span.start,
        y_end=box.y_span.end,
        supported=area is not None,
        area=area,
    )


def _card_part_standing_area(piece: models.ControllerPieceId) -> float:
    half = floor.half_width()
    card_part = fit_plan.rectangle((controller_tray.card_part_start_x(), constants.TRAY_END_X), (-half, half))
    boxes = [*controller_tray.rim_solids(), controller_tray.bin_floor_box(), controller_tray.front_wall_box()]
    union = manifold3d.CrossSection.batch_boolean([fit_plan.box_plan(box) for box in boxes], manifold3d.OpType.Add)
    openings = [fit_plan.box_plan(box) for box in (battery_bay.channel_box(), battery_bay.finger_scoop())]
    openings += [
        manifold3d.CrossSection.circle(recess.radius, fit_plan.CIRCLE_SEGMENTS).translate((recess.x_span.start, recess.y_span.start))
        for recess in controller_joint.lower_head_recesses()
    ]
    union = (union ^ card_part) - manifold3d.CrossSection.batch_boolean(openings, manifold3d.OpType.Add)
    union = manifold3d.CrossSection.batch_boolean([union, fit_plan.box_plan(battery_bay.tongue_box())], manifold3d.OpType.Add)
    regular = models.PieceId.BACK if piece == models.ControllerPieceId.MIDDLE else models.PieceId.FRONT
    area = float((union ^ fit_plan.piece_region(regular, constants.BOX_FLOOR_Z, joints.controller_cut())).area())
    if piece != models.ControllerPieceId.MIDDLE:
        return area
    # The region of a piece ends at the faces of the tray; the tip of the tongue reaches past the +Y face.
    return area + battery_bay.tongue_x_span().length * battery_bay.tongue_protrusion()


def _stats_note(name: str, mesh: trimesh.Trimesh) -> str:
    stats = fit_print.piece_stats(name, mesh)
    return (
        f"{name}: volume {stats.volume_cm3:.3f} cm^3, mass {stats.mass_g:.1f} g at {constants.PETG_DENSITY_G_PER_CM3} g/cm^3, "
        f"watertight={stats.watertight}"
    )


#### Joint ####


def _joint_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    back = model.solid(controller_parts.PART_MIDDLE_BODY)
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
            joints.smallest_piece_distance(joints.controller_cut()),
            fit_results.ROUND_TOLERANCE_MM,
        ),
    ]


def _cut_gap(
    label: str, back: solids.Solid, front: solids.Solid, y_range: solids.Range, z_range: solids.Range
) -> mech_models.Labelled:
    cut = joints.controller_cut().x
    strip = solids.clip(solids.union([back, front]), x_range=(cut - _CUT_PROBE, cut + _CUT_PROBE), y_range=y_range, z_range=z_range)
    ordered = solids.pieces_by_x(strip)
    gap = solids.bounds(ordered[1]).low[0] - solids.bounds(ordered[0]).high[0] if len(ordered) == 2 else float("nan")
    return mech_models.Labelled(label=label, value=gap)


#### Deck ####


def _deck_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """Vertical rays over the back end: the deck with the head of the slanted wall is closed except at the holes, the
    slits and the programming opening (the seam between the two is checked in ``fit_deck``), and every ray above the board
    ends on it unless it goes down that opening."""
    body = tray_body(model)
    x_range = (constants.TRAY_START_X, controller_tray.slant_front_x(constants.WALL_TOP_Z))
    points = fit_closed.grid(x_range, (-floor.half_width(), floor.half_width()), fit_closed.DECK_STEP)
    closed = numpy.abs(fit_closed.highest_surface([body], points) - constants.WALL_TOP_Z) <= _DECK_TOLERANCE
    holes = [controller_tray.button_hole(), controller_tray.sensor_seat()]
    inside, edge = _in_holes(points, holes)
    slits = [_slit_top(slit) for slit in grille.slits()]
    in_slits, slit_edge = _in_rectangles(points, slits)
    in_usb, usb_edge = _in_obround(points, powerboost.usb_opening_caps())
    in_program, program_edge = _in_rectangles(points, [controller_tray.program_opening_box()])
    inside, edge = inside | in_slits | in_usb | in_program, edge | slit_edge | usb_edge | program_edge
    seam = (controller_tray.deck_top_front_x(), controller_tray.deck_top_front_x() + constants.CONTROLLER_LAP_GAP)
    edge |= (points[:, 0] > seam[0] - _HOLE_EDGE_MARGIN) & (points[:, 0] < seam[1] + _HOLE_EDGE_MARGIN)
    wrong = int(((closed == inside) & ~edge).sum())
    board = model.union([controller_parts.PART_BOARD, controller_parts.PART_COMPONENTS, controller_parts.PART_HEADER])
    over_board = fit_closed.highest_surface([board], points) > constants.BOX_FLOOR_Z
    seen = int((over_board & ~closed & ~in_program & ~program_edge).sum())
    return [
        fit_results.check(
            f"controller tray: the deck is closed from above except at the button hole, the sensor seat, the USB opening, "
            f"the programming opening and the {len(slits)} slits of the grille",
            wrong == 0 and bool(inside.any()),
            f"{len(points)} vertical rays at {fit_closed.DECK_STEP} mm over the back end, {wrong} differ from the layout "
            f"(closed at Z {constants.WALL_TOP_Z:.1f} outside the holes, open inside them; the seam left out)",
        ),
        fit_results.check(
            "controller tray: the controller board cannot be seen from above except down the programming opening",
            seen == 0 and bool(over_board.any()),
            f"{int(over_board.sum())} vertical rays pass the board or its parts, {seen} of them outside that opening do not "
            "end on the deck first",
        ),
    ]


def _slit_top(slit: models.Prism) -> models.Box:
    """The opening of a slit at the top of the deck."""
    top = controller_tray.deck_z_span().end
    across = [point.x for point in slit.profile if point.z == top]
    return models.Box(
        x_span=models.Span(start=min(across), end=max(across)),
        y_span=slit.y_span,
        z_span=controller_tray.deck_z_span(),
    )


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


def _in_rectangles(
    points: npt.NDArray[numpy.float64], boxes: list[models.Box]
) -> tuple[npt.NDArray[numpy.bool_], npt.NDArray[numpy.bool_]]:
    """For each (X, Y) point, whether it lies inside one of the rectangular openings, and whether it is too near an edge."""
    inside = numpy.zeros(len(points), dtype=numpy.bool_)
    edge = numpy.zeros(len(points), dtype=numpy.bool_)
    for box in boxes:
        along = numpy.minimum(points[:, 0] - box.x_span.start, box.x_span.end - points[:, 0])
        across = numpy.minimum(points[:, 1] - box.y_span.start, box.y_span.end - points[:, 1])
        depth = numpy.minimum(along, across)
        inside |= depth > 0.0
        edge |= numpy.abs(depth) < _HOLE_EDGE_MARGIN
    return inside, edge


def _in_obround(
    points: npt.NDArray[numpy.float64], caps: list[models.Cylinder]
) -> tuple[npt.NDArray[numpy.bool_], npt.NDArray[numpy.bool_]]:
    """For each (X, Y) point, whether it lies inside the obround that is the hull of the two round ends (which differ in Y),
    and whether it is too near its edge to say."""
    low, high = sorted(caps, key=lambda cap: cap.y_span.start)
    nearest_y = numpy.clip(points[:, 1], low.y_span.start, high.y_span.start)
    distance = numpy.hypot(points[:, 0] - low.x_span.start, points[:, 1] - nearest_y)
    return distance < low.radius, numpy.abs(distance - low.radius) < _HOLE_EDGE_MARGIN


#### Card bin ####


def _bin_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The bin is one open room: every vertical ray over its flat floor ends on it, and its back end is the face of the
    slanted wall along its line."""
    body = tray_body(model)
    floor_top = controller_tray.floor_top_z()
    x_range = (controller_tray.bin_x_span().start, controller_tray.bin_x_span().end)
    points = fit_closed.grid(x_range, (-floor.inner_half_width(), floor.inner_half_width()), fit_closed.GRID_STEP)
    heights = fit_closed.highest_surface([body], points)
    wrong = int((numpy.abs(heights - floor_top) > _DECK_TOLERANCE).sum())
    faces = [
        mech_models.Expected(
            label=f"Y {row_y:g} Z {height:g}",
            measured=_WALL_PROBE_START_X
            - solids.distance_or_unbounded(solids.first_distance(body, (_WALL_PROBE_START_X, row_y, height), solids.MINUS_X)),
            expected=controller_tray.slant_front_x(height),
        )
        for height in _WALL_FACE_HEIGHTS
        for row_y in _WALL_FACE_ROWS
    ]
    return [
        fit_results.check(
            "controller tray: the card bin is one open room with a closed floor",
            wrong == 0,
            f"{len(points)} vertical rays at {fit_closed.GRID_STEP:.0f} mm, {wrong} do not end on the floor at Z {floor_top:.1f}",
        ),
        fit_results.all_match("controller tray: X of the face of the slanted wall on which the cards lean", faces),
    ]


def _bin_measurements(model: fit_assembly.Assembly) -> list[mech_models.Measurement]:
    body = tray_body(model)
    floor_top = controller_tray.floor_top_z()
    x_span = controller_tray.bin_x_span()
    depth_space = constants.WALL_TOP_Z - floor_top
    start = (x_span.center, 0.0, floor_top + _FLOOR_PROBE_HEIGHT)
    middle = (x_span.center, 0.0, floor_top + depth_space / 2)

    def reach(point: solids.Vector, direction: solids.Vector) -> float:
        return solids.distance_or_unbounded(solids.first_distance(body, point, direction))

    length = reach(start, solids.PLUS_X) + reach(start, solids.MINUS_X)
    width = reach(middle, solids.PLUS_Y) + reach(middle, solids.MINUS_Y)
    depth = constants.WALL_TOP_Z - (middle[2] - reach(middle, solids.MINUS_Z))
    return [
        fit_results.measurement("controller tray card bin: length of the flat floor along X", length, x_span.length),
        fit_results.measurement("controller tray card bin: width between the side walls", width, 2 * floor.inner_half_width()),
        fit_results.measurement("controller tray card bin: depth from the wall tops to the floor", depth, depth_space),
    ]


#### Faces and back end ####


def _side_face_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The openings through the +Y side wall are the battery bay, the lead notch, the inlet slots and the tongue's channel
    with its finger scoop; the -Y face is closed in front of the panel; and nothing of the tray or what is on it but the
    battery's lead and the tip of the tongue reaches beyond the +Y face."""
    body = tray_body(model)
    half = floor.half_width()
    plus = _side_rays(body, half, solids.MINUS_Y, _side_opening)
    minus = _side_rays(body, -half, solids.PLUS_Y, _skin_side_opening)
    apart = [controller_parts.PART_BATTERY_LEAD, controller_parts.PART_MIDDLE_BODY]
    others = [solids.bounds(model.solid(item.name)).high[1] for item in model.items if item.name not in apart]
    tongue = battery_bay.tongue_box()
    lip = solids.block(
        (tongue.x_span.start - solids.CONTACT_PROBE, tongue.x_span.end + solids.CONTACT_PROBE),
        (half, tongue.y_span.end + solids.CONTACT_PROBE),
        (-solids.CONTACT_PROBE, constants.CONTROLLER_LIP_TOP_Z + solids.CONTACT_PROBE),
    )
    middle = model.solid(controller_parts.PART_MIDDLE_BODY)
    others.append(solids.bounds(solids.difference(middle, lip)).high[1])
    spare = constants.BOX_INNER_WIDTH - constants.ROW_COUNT * constants.TRAY_WIDTH
    lead = model.solid(controller_parts.PART_BATTERY_LEAD)
    return [
        fit_results.check(
            "controller tray: the only openings in the +Y side wall are the battery bay, the lead notch, the inlet slots and "
            "the channel of the tongue",
            plus[1] == 0,
            f"{plus[0]} rays along Y at {_SIDE_STEP} mm (the seams, the joints and the tongue left out), {plus[1]} differ "
            "from the layout",
        ),
        fit_results.check(
            "controller tray: the -Y face in front of the panel is closed (the skin over the battery bay)",
            minus[1] == 0,
            f"{minus[0]} rays along Y at {_SIDE_STEP} mm (the seams and joints left out), {minus[1]} pass the face",
        ),
        fit_results.at_most(
            "controller tray: nothing of the tray or what is on it, the lead and the tip of the tongue apart, beyond its +Y face",
            max(others),
            half,
        ),
        fit_results.at_most(
            "controller tray: the tip of the tongue beyond the +Y face, within the spare width of the seven trays in the box",
            solids.bounds(middle).high[1] - half,
            spare,
        ),
        fit_results.at_most(
            "controller tray: the battery's lead beyond the +Y face, within the spare width of the seven trays in the box",
            solids.bounds(lead).high[1] - half,
            spare,
        ),
    ]


def _side_rays(
    body: solids.Solid,
    face: float,
    direction: solids.Vector,
    expected: collections.abc.Callable[[float, float], bool | None],
) -> tuple[int, int]:
    """Rays along Y at every point of a grid over one side face: how many were classified, and how many of those see
    something else than ``expected`` (open or closed)."""
    cut = joints.controller_cut()
    cut_low = cut.x - constants.WALL_TOP_Z * numpy.tan(numpy.radians(cut.lean))
    cut_high = cut.x + constants.JOINT_KEY_DEPTH
    count = 0
    wrong = 0
    for position_x in numpy.arange(constants.TRAY_START_X + _SIDE_STEP / 2, constants.TRAY_END_X, _SIDE_STEP):
        if cut_low - _SIDE_STEP <= position_x <= cut_high + _SIDE_STEP:
            continue
        for position_z in numpy.arange(constants.BOX_FLOOR_Z + _SIDE_STEP / 2, constants.WALL_TOP_Z, _SIDE_STEP):
            opening = expected(float(position_x), float(position_z))
            if opening is None or _on_seam(float(position_x), float(position_z)):
                continue
            start = (float(position_x), face - direction[1] * _SIDE_RAY_OFFSET, float(position_z))
            distance = solids.distance_or_unbounded(solids.first_distance(body, start, direction))
            met = abs(distance - _SIDE_RAY_OFFSET) <= _DECK_TOLERANCE
            count += 1
            wrong += int(met == opening)
    return count, wrong


def _on_seam(position_x: float, position_z: float) -> bool:
    """Whether a point of a side face lies on a seam between the back and the middle piece."""
    margin = _HOLE_EDGE_MARGIN
    panel, start = controller_tray.panel_x(), controller_tray.card_part_start_x()
    under = controller_tray.deck_z_span().start
    if panel - margin < position_x < start + margin:
        return True
    if panel < position_x < controller_tray.deck_front_x() + constants.CONTROLLER_LAP_GAP + margin:
        if controller_tray.deck_seat_z() - margin < position_z < under + margin:
            return True
    bevel = (controller_tray.deck_top_front_x(), controller_tray.deck_front_x() + constants.CONTROLLER_LAP_GAP)
    return bevel[0] - margin < position_x < bevel[1] + margin and position_z > under - margin


def _skin_side_opening(position_x: float, position_z: float) -> bool | None:
    """The -Y face is closed in front of the panel; behind it lies the back end, compared with the regular tray instead."""
    return False if position_x > controller_tray.panel_x() else None


def _side_opening(position_x: float, position_z: float) -> bool | None:
    """Whether the +Y side wall is open at a point of its face; None where the point is too near an edge to say, or on the
    tongue."""
    tongue = battery_bay.tongue_x_span()
    near_tongue = tongue.start - _HOLE_EDGE_MARGIN < position_x < tongue.end + _HOLE_EDGE_MARGIN
    if near_tongue and position_z < constants.CONTROLLER_LIP_TOP_Z + _HOLE_EDGE_MARGIN:
        return None
    channel, scoop = battery_bay.channel_box(), battery_bay.finger_scoop()
    openings = [
        battery_bay.bay_profile(),
        battery_bay.lead_notch().profile,
        *(slot.profile for slot in controller_tray.inlet_slots()),
        _rectangle_outline(channel.x_span, models.Span(start=-1.0, end=channel.z_span.end)),
        _rectangle_outline(scoop.x_span, models.Span(start=-1.0, end=scoop.z_span.end)),
    ]
    depth = max(_depth_inside(outline, position_x, position_z) for outline in openings)
    if abs(depth) < _HOLE_EDGE_MARGIN:
        return None
    return depth > 0.0


def _rectangle_outline(x_span: models.Span, z_span: models.Span) -> list[models.ProfilePoint]:
    return [
        models.ProfilePoint(x=x, z=z)
        for x, z in (
            (x_span.start, z_span.start),
            (x_span.end, z_span.start),
            (x_span.end, z_span.end),
            (x_span.start, z_span.end),
        )
    ]


def _depth_inside(outline: list[models.ProfilePoint], position_x: float, position_z: float) -> float:
    """Distance of a point from the outline of a convex (X, Z) opening: positive inside it, negative outside."""
    points = numpy.array([(point.x, point.z) for point in outline])
    edges = numpy.roll(points, -1, axis=0) - points
    offsets = numpy.array([position_x, position_z]) - points
    crosses = (edges[:, 0] * offsets[:, 1] - edges[:, 1] * offsets[:, 0]) / numpy.hypot(edges[:, 0], edges[:, 1])
    area = float((points[:, 0] * numpy.roll(points[:, 1], -1) - numpy.roll(points[:, 0], -1) * points[:, 1]).sum())
    return float((crosses * numpy.sign(area)).min())


def _back_end_checks(model: fit_assembly.Assembly, regular: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """Up to the front face of the compartment wall the two trays differ only where the back piece is made to be printed
    deck down (its flat ceiling, the 45 degree faces of its lugs and of its one connector notch), by the missing +Y notch,
    by the holes of the joint screws and by the programming opening and pocket."""
    end = compartment.compartment_wall_span().end
    span = (-solids.UNBOUNDED, end)
    mine = solids.clip(tray_body(model), x_range=span)
    theirs = solids.clip(regular.whole_body(), x_range=span)
    missing = solids.volume(solids.difference(solids.difference(theirs, mine), _may_be_missing(end)))
    extra = solids.difference(mine, theirs)
    plus_window = _notch_window(compartment.connector_notches()[0])
    filled = solids.volume(solids.intersection(extra, plus_window))
    return [
        fit_results.zero_volume(
            "controller tray: back end lacks nothing that the regular tray has, the flat ceiling, the faces of its lugs, its "
            "sloped notch bottom, the joint screw holes, the programming opening and the programming pocket apart",
            missing,
        ),
        fit_results.zero_volume(
            "controller tray: back end has no plastic beyond the regular tray outside the connector notches, the 45 degree "
            "faces on its lugs and the lower ceiling",
            solids.volume(solids.difference(extra, _may_be_extra())),
        ),
        fit_results.check(
            "controller tray: the +Y connector notch of the regular tray is filled",
            filled > constants.INTERFERENCE_TOLERANCE_MM3,
            f"{filled:.3f} mm^3 of plastic where the regular tray has the notch (expected more than 0)",
        ),
    ]


def _may_be_missing(end: float) -> solids.Solid:
    """Where the regular back end may have plastic that the controller tray's has not."""
    bores = [
        solids.cylinder(0, (rod.x_span.start - _BORE_MARGIN, end), (rod.y_span.start, rod.z_span.start), rod.diameter + _BORE_MARGIN)
        for rod in controller_joint.clearance_holes()
    ]
    program = [
        solids.block(
            (box.x_span.start - _BORE_MARGIN, box.x_span.end + _BORE_MARGIN),
            (box.y_span.start - _BORE_MARGIN, box.y_span.end + _BORE_MARGIN),
            (box.z_span.start - _BORE_MARGIN, box.z_span.end + _BORE_MARGIN),
        )
        for box in (controller_tray.program_opening_box(), controller_tray.program_header_relief())
    ]
    lower_ceiling = solids.difference(
        _void(controller_tray.compartment_profile(), _BORE_MARGIN),
        _void(compartment.driver_compartment_profile(), -_BORE_MARGIN),
    )
    notch = controller_tray.connector_notch()
    sloped_notch = solids.profile_prism(
        _corners(controller_tray.connector_notch_profile()), (notch.y_span.start, notch.y_span.end), _BORE_MARGIN
    )
    return solids.union([*bores, *program, *_gussets(compartment.lugs()), lower_ceiling, sloped_notch])


def _may_be_extra() -> solids.Solid:
    """Where the controller tray's back end may have plastic that the regular one has not."""
    filled_ceiling = solids.difference(
        _void(compartment.driver_compartment_profile(), _BORE_MARGIN),
        _void(controller_tray.compartment_profile(), -_BORE_MARGIN),
    )
    notches = [_notch_window(notch) for notch in compartment.connector_notches()]
    return solids.union([*notches, *_gussets(controller_tray.lugs()), filled_ceiling])


def _corners(profile: list[models.ProfilePoint]) -> list[tuple[float, float]]:
    return [(point.x, point.z) for point in profile]


def _void(profile: list[models.ProfilePoint], grow: float) -> solids.Solid:
    """A compartment with the given section, grown (or shrunk, when negative) by ``grow`` all round."""
    half = constants.DRIVER_COMPARTMENT_HALF_WIDTH + grow
    return solids.profile_prism(_corners(profile), (-half, half), grow)


def _gussets(lugs: list[models.Lug]) -> list[solids.Solid]:
    return [
        solids.profile_prism(_corners(lug.gusset), (lug.block.y_span.start, lug.block.y_span.end), _BORE_MARGIN)
        for lug in lugs
        if lug.gusset
    ]


def _notch_window(notch: models.Box) -> solids.Solid:
    return solids.block(
        (notch.x_span.start, notch.x_span.end),
        (notch.y_span.start - solids.CONTACT_PROBE, notch.y_span.end + solids.CONTACT_PROBE),
        (notch.z_span.start - solids.CONTACT_PROBE, notch.z_span.end + solids.CONTACT_PROBE),
    )
