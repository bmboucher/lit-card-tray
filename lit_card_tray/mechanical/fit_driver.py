"""The driver board in its compartment: clearances, the lugs it rests on, its screws and the way it goes in."""

import math
import pathlib

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, fasteners, floor, frames
from lit_card_tray.mechanical import fit_assembly, fit_results, fit_screws, fit_sweeps, parts, pcb_data, solids
from lit_card_tray.mechanical import models as mech_models

MIN_CEILING_CLEARANCE: float = 1.0
"""Smallest distance from any part of the driver board assembly to the compartment ceiling."""

MIN_HEAD_TO_PARTS: float = 0.5
"""Smallest distance from a driver screw head to the parts on the component side."""

MIN_LUG_TO_BACK_PARTS: float = 0.25
"""Smallest distance from a lug to a part or pad on the back face of the driver board."""

_SIDE_WALL_PROBE_X: float = 0.1
"""How far in front of the lugs the side walls are cut out, so that the lugs do not count as wall."""

_LUG_AREA_TOLERANCE: float = 0.02
"""Largest relative difference between the measured contact area of a lug and its face in the layout."""

_WALL_PROBE_Y: tuple[float, float] = (15.0, 24.0)
"""Y range in which the compartment wall is probed (clear of the wire window and the lugs)."""

_WALL_PROBE_Z: tuple[float, float] = (14.0, 40.0)
"""Z range in which the compartment wall is probed."""


def measure(assembly: fit_assembly.Assembly, pcb_dir: pathlib.Path) -> mech_models.Findings:
    """Clearances, lugs, back-side parts, screws and the insertion path of the driver board."""
    return _clearances(assembly) + _lugs(assembly, pcb_dir) + _screws(assembly) + insertion_path(assembly)


def driver_assembly(assembly: fit_assembly.Assembly) -> solids.Solid:
    """The driver board with its parts on both faces (not the chain connectors, the screws and the inserts)."""
    return assembly.union([parts.PART_DRIVER_BOARD, parts.PART_DRIVER_COMPONENTS, parts.PART_DRIVER_LINK_PADS])


def chain_assembly(assembly: fit_assembly.Assembly) -> solids.Solid:
    """The chain connectors on the driver board with the room for their solder joints."""
    return assembly.union(
        [parts.PART_CHAIN_SOCKET, parts.PART_CHAIN_HEADER, parts.PART_CHAIN_JOINTS]
    )


def swept_volume(assembly: fit_assembly.Assembly) -> solids.Solid:
    """The volume the driver board with everything on it sweeps going straight out of the back of the tray.

    The outline of each group of parts seen along X is extruded from the tray's back plane to the front of that group:
    the board with its components, the link pads, and each of the socket, the pin header and the solder joints.
    """
    groups = [
        assembly.union([parts.PART_DRIVER_BOARD, parts.PART_DRIVER_COMPONENTS]),
        assembly.solid(parts.PART_DRIVER_LINK_PADS),
        assembly.solid(parts.PART_CHAIN_SOCKET),
        assembly.solid(parts.PART_CHAIN_HEADER),
        assembly.solid(parts.PART_CHAIN_JOINTS),
    ]
    return solids.union([extruded_to_back(group) for group in groups])


def screw_parts() -> mech_models.FastenerParts:
    """The parts that hold the screws of the driver board."""
    return mech_models.FastenerParts(
        board=parts.PART_DRIVER_BOARD, screws=parts.PART_DRIVER_SCREWS, inserts=parts.PART_DRIVER_INSERTS
    )


def insertion_path(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """The board with everything on it, the chain connectors included, goes in and comes out straight from the back of the tray."""
    return fit_sweeps.sweep_check(
        "driver board goes in straight from the back",
        swept_volume(assembly),
        {"the tray": assembly.whole_body()},
    )


def extruded_to_back(solid: solids.Solid) -> solids.Solid:
    """The outline of a solid seen along X, extruded from the tray's back plane to the front of the solid."""
    front = solids.bounds(solid).high[0]
    # A turn of 90 degrees about Y maps X to -Z, so the outline in the XY plane of the turned solid is the view along X.
    outline = solid.rotate((0.0, solids.QUARTER_TURN, 0.0)).project()
    prism = outline.extrude(front - constants.TRAY_START_X)
    return prism.translate((0.0, 0.0, -front)).rotate((0.0, -solids.QUARTER_TURN, 0.0))


###### PRIVATE ######


def _side_gaps(everything: solids.Solid, body: solids.Solid, back_face: float) -> list[mech_models.Labelled]:
    inner = constants.DRIVER_COMPARTMENT_HALF_WIDTH
    in_front = (-solids.UNBOUNDED, back_face - _SIDE_WALL_PROBE_X)
    walls = {
        "+Y wall": solids.clip(body, x_range=in_front, y_range=(inner, solids.UNBOUNDED)),
        "-Y wall": solids.clip(body, x_range=in_front, y_range=(-solids.UNBOUNDED, -inner)),
    }
    return [mech_models.Labelled(label=label, value=solids.min_gap(everything, wall)) for label, wall in walls.items()]


def _clearances(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    body = assembly.whole_body()
    everything = driver_assembly(assembly)
    board = assembly.solid(parts.PART_DRIVER_BOARD)
    extent = solids.bounds(everything)
    back_face = frames.driver_face_x(models.BoardSide.BACK)
    inner = constants.DRIVER_COMPARTMENT_HALF_WIDTH
    ceiling = solids.clip(
        body,
        x_range=(extent.low[0], back_face),
        y_range=(-inner + solids.CONTACT_PROBE, inner - solids.CONTACT_PROBE),
        z_range=(solids.bounds(board).high[2], solids.UNBOUNDED),
    )
    ceiling_gaps = [
        mech_models.Labelled(label=f"part {index}", value=solids.min_gap(piece, ceiling))
        for index, piece in enumerate(assembly.pieces_of(parts.PART_DRIVER_COMPONENTS))
    ]
    wall_face = solids.clip(body, x_range=(back_face, solids.UNBOUNDED), y_range=_WALL_PROBE_Y, z_range=_WALL_PROBE_Z)
    foot_blocks = solids.clip(
        body,
        x_range=(-solids.UNBOUNDED, back_face - solids.CONTACT_PROBE),
        y_range=(-inner + solids.CONTACT_PROBE, inner - solids.CONTACT_PROBE),
        z_range=(-solids.UNBOUNDED, solids.bounds(board).low[2]),
    )
    tray_back = solids.bounds(body).low[0]
    components = assembly.part_bounds(parts.PART_DRIVER_COMPONENTS)
    return mech_models.Findings(
        checks=[
            fit_results.all_equal(
                "driver board assembly to the side walls",
                _side_gaps(everything, body, back_face),
                inner - constants.DRIVER_BOARD_WIDTH / 2,
                fit_results.ROUND_TOLERANCE_MM,
            ),
            fit_results.equals(
                "driver board assembly to the foot blocks below",
                solids.min_gap(everything, foot_blocks),
                constants.FOOT_BLOCK_BOARD_CLEARANCE,
                fit_results.ROUND_TOLERANCE_MM,
            ),
            _wire_passage_check(assembly),
            fit_results.equals(
                "driver board top edge to the ceiling",
                solids.min_gap(board, ceiling),
                compartment.driver_board_ceiling_clearance(),
                fit_results.ROUND_TOLERANCE_MM,
            ),
            fit_results.smallest_at_least("driver parts to the ceiling (each part)", ceiling_gaps, MIN_CEILING_CLEARANCE),
            fit_results.at_least(
                "tallest driver part to the tray's back plane", components.low[0] - tray_back, constants.DRIVER_COMPONENT_MARGIN
            ),
            fit_results.at_least(
                "tallest driver part to the box wall",
                components.low[0] - assembly.part_bounds(parts.PART_BOX_WALL_DRIVER_END).high[0],
                constants.ROW_END_CLEARANCE,
            ),
            fit_results.equals(
                "driver board standoff: back face to the compartment wall",
                solids.min_gap(board, wall_face),
                compartment.compartment_wall_span().start - back_face,
                fit_results.ROUND_TOLERANCE_MM,
            ),
        ]
    )


def _wire_passage_check(assembly: fit_assembly.Assembly) -> mech_models.CheckResult:
    """Over the width of the wire notches (|Y| below ``WIRE_WINDOW_HALF_WIDTH``), from the tray's back end to the LED
    board compartment and below the floor underside, there is no tray material: the wires run through there from the
    driver board's window to the LED boards. A rail or a foot block reaching into the passage fails the line."""
    passage_half_width = constants.WIRE_WINDOW_HALF_WIDTH - solids.CONTACT_PROBE
    in_passage = solids.clip(
        assembly.rails(),
        x_range=(-solids.UNBOUNDED, floor.board_compartment_span().start),
        y_range=(-passage_half_width, passage_half_width),
    )
    leftover = 0.0 if solids.is_empty(in_passage) else solids.volume(in_passage)
    return fit_results.check(
        "wire passage open below the floor underside between the foot blocks, from the back end to the LED board compartment",
        leftover <= constants.INTERFERENCE_TOLERANCE_MM3,
        f"{leftover:.3f} mm^3 of the tray in the passage (at most {constants.INTERFERENCE_TOLERANCE_MM3:.3f})",
    )


def _lug_patch(assembly: fit_assembly.Assembly, lug: models.Lug) -> float:
    """Area of the back face of the board that rests on one lug, measured on the meshes."""
    window = (lug.block.y_span.start, lug.block.y_span.end), (lug.block.z_span.start, lug.block.z_span.end)
    board = solids.clip(assembly.solid(parts.PART_DRIVER_BOARD), y_range=window[0], z_range=window[1])
    body = solids.clip(assembly.whole_body(), y_range=window[0], z_range=window[1])
    return solids.contact_area(board, body, solids.CONTACT_PROBE, axis=0)


def _lug_face_area(lug: models.Lug) -> float:
    """Area of the face of a lug that the board rests on: the block where it meets the board, less the insert hole."""
    block = lug.block
    board = frames.driver_board_box()
    shared_y = min(block.y_span.end, board.y_span.end) - max(block.y_span.start, board.y_span.start)
    shared_z = min(block.z_span.end, board.z_span.end) - max(block.z_span.start, board.z_span.start)
    hole = constants.INSERT_HOLE_DIAMETER_HORIZONTAL / 2
    return shared_y * shared_z - math.pi * hole * hole


def _lugs(assembly: fit_assembly.Assembly, pcb_dir: pathlib.Path) -> mech_models.Findings:
    board = assembly.solid(parts.PART_DRIVER_BOARD)
    body = assembly.whole_body()
    patches: list[mech_models.Labelled] = []
    for index, lug in enumerate(compartment.lugs()):
        measured = _lug_patch(assembly, lug)
        patches.append(mech_models.Labelled(label=f"lug {index + 1}", value=measured / _lug_face_area(lug)))
    back_face = frames.driver_face_x(models.BoardSide.BACK)
    overlaps: list[mech_models.Labelled] = []
    gaps: list[mech_models.Labelled] = []
    for part in pcb_data.driver_back_parts(pcb_dir):
        box = solids.block(
            (back_face, back_face + part.height),
            _row_y_range(part),
            _row_z_range(part),
        )
        overlaps.append(mech_models.Labelled(label=part.name, value=solids.overlap_volume(box, body)))
        gaps.append(mech_models.Labelled(label=part.name, value=solids.min_gap(box, solids.clip(body, x_range=(back_face, solids.UNBOUNDED)))))
    pads = assembly.solid(parts.PART_DRIVER_LINK_PADS)
    return mech_models.Findings(
        checks=[
            fit_results.zero_volume("driver board on the lugs: overlap", solids.overlap_volume(board, body)),
            fit_results.at_most("driver board on the lugs: distance", solids.min_gap(board, body), fit_results.ROUND_TOLERANCE_MM),
            fit_results.check(
                "driver board on the lugs: each of the four lugs touches the back face over its whole face",
                len(patches) == len(compartment.lugs()) and all(abs(item.value - 1.0) <= _LUG_AREA_TOLERANCE for item in patches),
                "contact area against the layout's lug face: "
                + ", ".join(f"{item.label} {item.value:.3f}" for item in patches)
                + f" (expected 1.000 within {_LUG_AREA_TOLERANCE})",
            ),
            fit_results.all_equal("back-side parts of the placement file: overlap with the tray body (mm^3)", overlaps, 0.0, constants.INTERFERENCE_TOLERANCE_MM3),
            fit_results.smallest_at_least("back-side parts of the placement file: distance to the lugs and the wall", gaps, MIN_LUG_TO_BACK_PARTS),
            fit_results.zero_volume("J4 pad models: overlap with the tray body", solids.overlap_volume(pads, body)),
        ]
    )


def _row_y_range(part: mech_models.DriverComponent) -> solids.Range:
    ends = [
        frames.driver_board_to_row(models.BoardPoint(x=part.center_x + sign * part.size_x / 2, y=part.center_y)).row_y
        for sign in (-1.0, 1.0)
    ]
    return (min(ends), max(ends))


def _row_z_range(part: mech_models.DriverComponent) -> solids.Range:
    ends = [
        frames.driver_board_to_row(models.BoardPoint(x=part.center_x, y=part.center_y + sign * part.size_y / 2)).row_z
        for sign in (-1.0, 1.0)
    ]
    return (min(ends), max(ends))


def _screws(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    chosen = fasteners.driver_board_fasteners()
    names = screw_parts()
    result = fit_screws.measure(assembly, "driver board screws", chosen, names)
    heads = fit_screws.screw_heads(assembly, chosen, names)
    components = assembly.solid(parts.PART_DRIVER_COMPONENTS)
    gaps = [mech_models.Labelled(label=f"screw {index + 1}", value=solids.min_gap(head, components)) for index, head in enumerate(heads)]
    lowest = min((solids.bounds(head).low[0] for head in heads), default=0.0)
    checks = [
        fit_results.smallest_at_least("driver board screws: head to the parts on the component side", gaps, MIN_HEAD_TO_PARTS),
        fit_results.at_least(
            "driver board screws: head inside the tray's back plane", lowest - constants.TRAY_START_X, 0.0, f", {len(heads)} heads found"
        ),
    ]
    return result + mech_models.Findings(checks=checks)
