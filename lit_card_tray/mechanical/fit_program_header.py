"""
Fit checks of the programming header (J3) of the controller board: the board files against the layout, the opening through
the top of the back piece, the connector pushed through it onto the header, the way the header goes in with the board and
the pocket behind its solder joints. The limits are those of ``check_program_header``.
"""

import pathlib

from lit_card_tray import constants, models
from lit_card_tray.layout import (
    check_program_header,
    check_support,
    compartment,
    controller_joint,
    controller_tray,
    grille,
    powerboost,
)
from lit_card_tray.mechanical import (
    controller_parts,
    fit_assembly,
    fit_controller,
    fit_driver,
    fit_overhang,
    fit_results,
    pcb_data,
    solids,
)
from lit_card_tray.mechanical import models as mech_models

_FAB_TOLERANCE: float = 0.1
"""Largest difference between an edge of J3's fabrication outline and of the layout's header (the outline's line width)."""

_MIN_POCKET_TO_NEIGHBOUR: float = 0.5
"""Least distance from the pocket to the bosses, their insert holes, the tenons and the wire window."""

_WALL_PROBE_Z: tuple[float, ...] = (52.0, 55.5)
"""Heights above the compartment ceiling at which the walls of the opening are probed."""

_PROBE_LEAD: float = 0.5
"""How far in front of the compartment face of the panel the rays into the pocket start."""


def measure(model: fit_assembly.Assembly, pcb_dir: pathlib.Path) -> mech_models.Findings:
    """The programming header, the opening above it, the connector in it and the pocket behind it."""
    body = fit_controller.tray_body(model)
    opening = _measured_opening(body)
    checks = [
        *_board_file_checks(pcb_dir),
        *_opening_checks(body, opening),
        *_connector_checks(model, body),
        *_header_checks(model, body),
        *_pocket_checks(body, pcb_dir),
    ]
    return mech_models.Findings(checks=checks, measurements=_measurements(model, body, opening))


###### PRIVATE ######

#### Board files ####


def _board_file_checks(pcb_dir: pathlib.Path) -> list[mech_models.CheckResult]:
    """The holes of J3 and its fabrication outline are where the layout has the header."""
    reference = pcb_data.CONTROLLER_PROGRAM_HEADER_REFERENCE
    holes = sorted(
        (hole for hole in pcb_data.read_plated_holes(pcb_data.CONTROLLER_BOARD, pcb_dir) if hole.reference == reference),
        key=lambda hole: hole.center_x,
    )
    offsets: list[mech_models.Expected] = []
    for number, (hole, point) in enumerate(zip(holes, controller_tray.program_header_points(), strict=False), start=1):
        position = _board_point(point.row_y, point.row_z)
        offsets.append(mech_models.Expected(label=f"pin {number} x", measured=hole.center_x, expected=position.x))
        offsets.append(mech_models.Expected(label=f"pin {number} y", measured=hole.center_y, expected=position.y))
    placement = pcb_data.load_placement(pcb_data.CONTROLLER_BOARD, pcb_dir)
    part = next(item for item in placement.parts if item.reference == reference)
    if part.fabrication is None or part.body_height is None:
        raise ValueError(f"{reference} of the controller board has no fabrication outline or body height")
    header = controller_tray.program_header_body()
    tip = controller_tray.program_header_pins()[0].z_span.end
    left = _board_point(header.y_span.end, header.z_span.start)
    right = _board_point(header.y_span.start, tip)
    outline = [
        mech_models.Expected(label=label, measured=measured, expected=expected)
        for label, measured, expected in (
            ("left edge", part.fabrication.min_x, left.x),
            ("right edge", part.fabrication.max_x, right.x),
            ("pin tips", part.fabrication.max_y, right.y),
            ("body height", part.body_height, header.x_span.length),
        )
    ]
    return [
        fit_results.check(
            f"programming header: {reference} has one hole for each of its {constants.UPDI_HEADER_PIN_COUNT} pins",
            len(holes) == constants.UPDI_HEADER_PIN_COUNT,
            f"{len(holes)} holes",
        ),
        fit_results.all_match(f"programming header: holes of {reference} of the board file are the layout's", offsets),
        fit_results.all_match(
            f"programming header: placed outline and height of {reference} are the layout's", outline, _FAB_TOLERANCE
        ),
    ]


def _board_point(row_y: float, row_z: float) -> models.BoardPoint:
    return models.BoardPoint(x=constants.DRIVER_BOARD_WIDTH / 2 - row_y, y=row_z - constants.DRIVER_BOARD_BOTTOM_Z)


#### The opening ####


def _reach(solid: solids.Solid, start: solids.Vector, direction: solids.Vector) -> float:
    return solids.distance_or_unbounded(solids.first_distance(solid, start, direction))


def _measured_opening(body: solids.Solid) -> models.Box:
    """The opening as rays from its axis find its walls on the mesh (the worst of the probed heights); Z as laid out."""
    layout = controller_tray.program_opening_box()
    center_x, center_y = layout.x_span.center, layout.y_span.center
    starts = [(center_x, center_y, height) for height in _WALL_PROBE_Z]
    return models.Box(
        x_span=models.Span(
            start=center_x - min(_reach(body, start, solids.MINUS_X) for start in starts),
            end=center_x + min(_reach(body, start, solids.PLUS_X) for start in starts),
        ),
        y_span=models.Span(
            start=center_y - min(_reach(body, start, solids.MINUS_Y) for start in starts),
            end=center_y + min(_reach(body, start, solids.PLUS_Y) for start in starts),
        ),
        z_span=layout.z_span,
    )


def _neighbours() -> dict[str, list[models.Box]]:
    """The other openings and recesses of the deck and the back piece that the opening must keep a land to."""
    under, top = controller_tray.deck_z_span().start, controller_tray.deck_z_span().end
    slits = [
        models.Box(
            x_span=models.Span(start=min(point.x for point in slit.profile), end=max(point.x for point in slit.profile)),
            y_span=slit.y_span,
            z_span=models.Span(start=under, end=top),
        )
        for slit in grille.slits()
    ]
    joint = [*controller_joint.counterbores(), *controller_joint.clearance_holes()]
    deck = (controller_tray.button_hole(), controller_tray.sensor_seat(), controller_tray.sensor_lead_hole())
    return {
        "joint screw counterbores and holes": [check_support.cylinder_box(rod) for rod in joint],
        "button hole and sensor seat": [check_support.cylinder_box(hole) for hole in deck],
        "USB opening": powerboost.deck_openings(),
        "slits of the grille": slits,
    }


def _lands(opening: models.Box) -> list[mech_models.Labelled]:
    """The plastic left round the opening: to the back end, to the panel and to each group of other openings."""
    panel = compartment.compartment_wall_span().start
    lands = [
        mech_models.Labelled(label="tray's back end", value=opening.x_span.start - constants.TRAY_START_X),
        mech_models.Labelled(label="compartment face of the panel", value=panel - opening.x_span.end),
    ]
    lands += [
        mech_models.Labelled(label=name, value=min(check_support.box_gap(opening, box) for box in boxes))
        for name, boxes in _neighbours().items()
    ]
    return lands


def _opening_checks(body: solids.Solid, opening: models.Box) -> list[mech_models.CheckResult]:
    layout = controller_tray.program_opening_box()
    walls = [
        mech_models.Expected(label=label, measured=measured, expected=expected)
        for label, measured, expected in (
            ("-X wall", opening.x_span.start, layout.x_span.start),
            ("+X wall", opening.x_span.end, layout.x_span.end),
            ("-Y wall", opening.y_span.start, layout.y_span.start),
            ("+Y wall", opening.y_span.end, layout.y_span.end),
        )
    ]
    column = solids.block(
        (layout.x_span.start + solids.CONTACT_PROBE, layout.x_span.end - solids.CONTACT_PROBE),
        (layout.y_span.start + solids.CONTACT_PROBE, layout.y_span.end - solids.CONTACT_PROBE),
        (layout.z_span.start, constants.WALL_TOP_Z + solids.CONTACT_PROBE),
    )
    return [
        fit_results.all_match("programming opening: its walls on the mesh are the layout's", walls, fit_results.ROUND_TOLERANCE_MM),
        fit_results.zero_volume(
            "programming opening: clear with vertical walls from the compartment ceiling through the top",
            solids.overlap_volume(column, body),
        ),
        fit_results.smallest_at_least(
            "programming opening: plastic left to the back end, the panel and every other opening",
            _lands(opening),
            check_program_header.MIN_LAND,
        ),
        fit_results.at_most(
            "programming opening: the compartment ceiling behind it starts as a bridge of the opening's width (print)",
            opening.y_span.length,
            fit_overhang.MAX_BRIDGE_SPAN,
        ),
    ]


#### The connector and the header ####


def _header_pieces(model: fit_assembly.Assembly) -> tuple[solids.Solid, list[solids.Solid]]:
    """The programming header among the controller board's parts, and the other parts."""
    boxes = [controller_tray.program_header_body(), *controller_tray.program_header_pins()]
    envelope = solids.union([solids.block(_range(box.x_span), _range(box.y_span), _range(box.z_span)) for box in boxes])
    header: list[solids.Solid] = []
    others: list[solids.Solid] = []
    for piece in model.pieces_of(controller_parts.PART_COMPONENTS):
        (header if solids.overlap_volume(piece, envelope) > 0.0 else others).append(piece)
    return solids.union(header), others


def _range(span: models.Span) -> solids.Range:
    return (span.start, span.end)


def _connector_checks(model: fit_assembly.Assembly, body: solids.Solid) -> list[mech_models.CheckResult]:
    socket = model.solid(controller_parts.PART_PROGRAM_SOCKET)
    header, others = _header_pieces(model)
    apart = (controller_parts.PART_PROGRAM_SOCKET, controller_parts.PART_BOARD)
    overlap = sum(
        solids.overlap_volume(socket, model.solid(item.name)) for item in model.items if item.name not in apart
    )
    extent, header_extent = solids.bounds(socket), solids.bounds(header)
    component_face = solids.bounds(model.solid(controller_parts.PART_BOARD)).low[0]
    seated = controller_tray.program_header_body().z_span.end
    nearest = [
        mech_models.Labelled(label=f"part {index}", value=solids.min_gap(socket, piece))
        for index, piece in enumerate(others)
    ]
    return [
        fit_results.at_least(
            "programming connector: clearance to the tray all round, seated on the header",
            solids.min_gap(socket, body),
            constants.CONTROLLER_PROGRAM_SOCKET_CLEARANCE,
        ),
        fit_results.zero_volume("programming connector: overlaps nothing, the board it lies on apart", overlap),
        fit_results.at_least(
            "programming connector: gap from its housing to the component face of the board",
            component_face - extent.high[0],
            0.0,
        ),
        fit_results.smallest_at_least(
            "programming connector: distance to the other parts of the board",
            nearest,
            constants.CONTROLLER_PROGRAM_SOCKET_CLEARANCE,
        ),
        fit_results.equals(
            "programming connector: its lower end is on the header body", extent.low[2], seated, fit_results.ROUND_TOLERANCE_MM
        ),
        fit_results.at_least(
            "programming connector: height above the top of the deck when seated",
            extent.high[2] - constants.WALL_TOP_Z,
            check_program_header.MIN_ABOVE_DECK,
        ),
        fit_results.at_least(
            "programming connector: length of the header pins inside it",
            min(header_extent.high[2], extent.high[2]) - extent.low[2],
            check_program_header.MIN_PIN_ENGAGEMENT,
        ),
    ]


def _header_checks(model: fit_assembly.Assembly, body: solids.Solid) -> list[mech_models.CheckResult]:
    header, _ = _header_pieces(model)
    return [
        fit_results.at_least(
            "programming header: pin tips below the top of the deck",
            constants.WALL_TOP_Z - solids.bounds(header).high[2],
            check_program_header.MIN_TIPS_BELOW_DECK,
        ),
        fit_results.at_least(
            "programming header: distance to the tray while the board slides in from the back end (body and pins)",
            solids.min_gap(_swept_header(header), body),
            check_program_header.MIN_INSERTION_MARGIN,
        ),
    ]


def _swept_header(header: solids.Solid) -> solids.Solid:
    """The header swept out of the back, its body and its pins each from their own front face."""
    split = controller_tray.program_header_body().z_span.end
    parts_of_header = (
        solids.clip(header, z_range=(-solids.UNBOUNDED, split)),
        solids.clip(header, z_range=(split, solids.UNBOUNDED)),
    )
    return solids.union([fit_driver.extruded_to_back(part) for part in parts_of_header])


#### The pocket ####


def _measured_pocket(body: solids.Solid) -> tuple[models.Box, list[mech_models.Labelled]]:
    """The pocket as rays inside it find its faces, and the panel left behind it at each pin."""
    layout = controller_tray.program_header_relief()
    points = controller_tray.program_header_points()
    start_x = layout.x_span.start - _PROBE_LEAD
    remaining: list[mech_models.Labelled] = []
    floors: list[float] = []
    for number, point in enumerate(points, start=1):
        hits = solids.ray_distances(body, (start_x, point.row_y, point.row_z), solids.PLUS_X)
        floors.append(start_x + hits[0])
        remaining.append(mech_models.Labelled(label=f"pin {number}", value=hits[1] - hits[0]))
    middle = (layout.x_span.center, layout.y_span.center, layout.z_span.center)
    box = models.Box(
        x_span=models.Span(start=layout.x_span.start, end=min(floors)),
        y_span=models.Span(
            start=middle[1] - _reach(body, middle, solids.MINUS_Y), end=middle[1] + _reach(body, middle, solids.PLUS_Y)
        ),
        z_span=models.Span(
            start=middle[2] - _reach(body, middle, solids.MINUS_Z), end=middle[2] + _reach(body, middle, solids.PLUS_Z)
        ),
    )
    return box, remaining


def _pocket_neighbours() -> list[mech_models.Labelled]:
    pocket = controller_tray.program_header_relief()
    bosses: list[models.Box] = []
    for boss in powerboost.bosses():
        bosses.append(boss.block)
        bosses.append(
            models.Box(
                x_span=models.Span(start=min(point.x for point in boss.gusset), end=max(point.x for point in boss.gusset)),
                y_span=boss.block.y_span,
                z_span=models.Span(start=min(point.z for point in boss.gusset), end=max(point.z for point in boss.gusset)),
            )
        )
    groups = {
        "PowerBoost bosses": bosses,
        "their insert holes": [check_support.cylinder_box(hole) for hole in powerboost.insert_holes()],
        "tenons": [tenon.block for tenon in controller_tray.tenons()],
        "wire window": [compartment.wire_window()],
    }
    return [
        mech_models.Labelled(label=name, value=min(check_support.box_gap(pocket, box) for box in boxes))
        for name, boxes in groups.items()
    ]


def _pocket_checks(body: solids.Solid, pcb_dir: pathlib.Path) -> list[mech_models.CheckResult]:
    pocket, remaining = _measured_pocket(body)
    reference = pcb_data.CONTROLLER_PROGRAM_HEADER_REFERENCE
    end_margins: list[mech_models.Labelled] = []
    side_margins: list[mech_models.Labelled] = []
    for hole in pcb_data.read_plated_holes(pcb_data.CONTROLLER_BOARD, pcb_dir):
        if hole.reference != reference:
            continue
        row_y = constants.DRIVER_BOARD_WIDTH / 2 - hole.center_x
        row_z = constants.DRIVER_BOARD_BOTTOM_Z + hole.center_y
        label = f"hole at board x {hole.center_x:g}"
        end_margins.append(mech_models.Labelled(label=label, value=min(row_y - pocket.y_span.start, pocket.y_span.end - row_y)))
        side_margins.append(mech_models.Labelled(label=label, value=min(row_z - pocket.z_span.start, pocket.z_span.end - row_z)))
    return [
        fit_results.equals(
            "programming pocket: depth of its floor behind the compartment face",
            pocket.x_span.length,
            constants.CONTROLLER_PROGRAM_RELIEF_DEPTH,
            fit_results.ROUND_TOLERANCE_MM,
        ),
        fit_results.smallest_at_least(
            "programming pocket: panel left behind it", remaining, check_program_header.MIN_PANEL_BEHIND_POCKET
        ),
        fit_results.smallest_at_least(
            f"programming pocket: reach past the axis of each hole of {reference} along the row",
            end_margins,
            constants.CHAIN_RELIEF_END_MARGIN,
        ),
        fit_results.smallest_at_least(
            f"programming pocket: reach above and below the axis of each hole of {reference}",
            side_margins,
            constants.CHAIN_RELIEF_HALF_WIDTH,
        ),
        fit_results.smallest_at_least(
            "programming pocket: distance to the bosses, their insert holes, the tenons and the wire window",
            _pocket_neighbours(),
            _MIN_POCKET_TO_NEIGHBOUR,
        ),
    ]


#### Measurements ####


def _measurements(model: fit_assembly.Assembly, body: solids.Solid, opening: models.Box) -> list[mech_models.Measurement]:
    socket = solids.bounds(model.solid(controller_parts.PART_PROGRAM_SOCKET))
    layout = controller_tray.program_opening_box()
    behind = (layout.x_span.start - solids.CONTACT_PROBE, layout.y_span.center, constants.WALL_TOP_Z + solids.CONTACT_PROBE)
    above_ceiling = solids.ray_distances(body, behind, solids.MINUS_Z)
    return [
        fit_results.measurement("programming opening: width along X", opening.x_span.length, layout.x_span.length),
        fit_results.measurement("programming opening: length along Y", opening.y_span.length, layout.y_span.length),
        fit_results.measurement(
            "programming opening: back wall thickness from the ceiling to the top",
            above_ceiling[1] - above_ceiling[0],
        ),
        fit_results.measurement("programming connector: top above the box floor", socket.high[2] - constants.BOX_FLOOR_Z),
    ]
