"""The eight link wires between J4 and LED board A and the openings they pass through."""

import math
import pathlib

from lit_card_tray import constants, models
from lit_card_tray.layout import frames, wiring
from lit_card_tray.mechanical import fit_assembly, fit_openings, fit_pcb, fit_results, parts, pcb_data, solids
from lit_card_tray.mechanical import models as mech_models

MIN_WIRE_CLEARANCE: float = 0.3
"""Smallest distance from a wire to the tray body, the box floor and the boards, measured on the drawn path."""

_REACH: float = 5.0
"""Distance around the wires within which other parts are looked for (the largest true distance is about one millimetre)."""

_TOUCH: float = 1.0e-3
"""Largest distance between a wire end and its pad that counts as touching."""

_PAD_MATCH_Y: float = 0.5
"""Largest difference of row Y between a mesh pad and the pad of the board file it is matched with."""

_LENGTH_TOLERANCE: float = 0.01
"""Largest relative difference between the length of a wire from its volume and from its centre line."""


def measure(assembly: fit_assembly.Assembly, pcb_dir: pathlib.Path) -> mech_models.Findings:
    """Openings and wires."""
    return fit_openings.measure(assembly) + _wires(assembly, pcb_dir)


###### PRIVATE ######


def _net_rows(pcb_dir: pathlib.Path) -> tuple[dict[str, float], dict[str, float]]:
    """Row Y of each net's J4 pad and of the back-end pad of LED board A, from the board files."""
    driver = {
        pad.net: frames.driver_board_to_row(models.BoardPoint(x=pad.center_x, y=pad.center_y)).row_y
        for pad in pcb_data.read_pads(pcb_data.DRIVER_BOARD, pcb_dir, (pcb_data.DRIVER_LINK_REFERENCE,))
    }
    led = {
        pad.net: fit_pcb.led_row_point(models.LedBoardId.A, pad.center_x, pad.center_y).y
        for pad in pcb_data.read_pads(pcb_data.LED_BOARD, pcb_dir, (pcb_data.LED_BACK_LINK_REFERENCE,))
    }
    return driver, led


def _nearest_piece(pieces: list[solids.Solid], row_y: float) -> solids.Solid | None:
    best = min(pieces, key=lambda piece: abs(solids.center(piece)[1] - row_y), default=None)
    if best is None or abs(solids.center(best)[1] - row_y) > _PAD_MATCH_Y:
        return None
    return best


def _wires(assembly: fit_assembly.Assembly, pcb_dir: pathlib.Path) -> mech_models.Findings:
    wires = assembly.pieces_of(parts.PART_DRIVER_WIRES)
    driver_rows, led_rows = _net_rows(pcb_dir)
    j4_pads = assembly.pieces_of(parts.PART_DRIVER_LINK_PADS)
    led_back = fit_openings.back_end_pads(assembly)
    differences: list[mech_models.Labelled] = []
    starts: list[mech_models.Labelled] = []
    ends: list[mech_models.Labelled] = []
    named: list[str] = []
    for net, row_y in sorted(driver_rows.items()):
        differences.append(mech_models.Labelled(label=net, value=abs(row_y - led_rows[net])))
        wire = _nearest_piece(wires, row_y)
        j4 = _nearest_piece(j4_pads, row_y)
        led = _nearest_piece(led_back, led_rows[net])
        if wire is None or j4 is None or led is None:
            named.append(net)
            continue
        starts.append(mech_models.Labelled(label=f"{net}: J4 pad", value=solids.min_gap(wire, j4)))
        ends.append(mech_models.Labelled(label=f"{net}: LED board A pad", value=solids.min_gap(wire, led)))
    checks = [
        fit_results.check("wires: eight wires", len(wires) == len(driver_rows), f"{len(wires)} wires, {len(driver_rows)} nets on J4"),
        fit_results.check("wires: every net has a wire, a J4 pad and an LED board A pad at its row Y", not named, f"missing for: {', '.join(named) or 'none'}"),
        fit_results.all_at_most("J4 pad and LED board A pad of the same net: difference of row Y", differences, fit_results.ROUND_TOLERANCE_MM),
        fit_results.all_at_most("wires: each touches the J4 pad of its net (distance)", starts, _TOUCH),
        fit_results.all_at_most("wires: each touches the LED board A pad of its net (distance)", ends, _TOUCH),
        *_wire_distances(assembly, wires),
    ]
    checks.append(_length_check(wires))
    return mech_models.Findings(checks=checks, measurements=_wire_lengths(wires))


def _wire_distances(assembly: fit_assembly.Assembly, wires: list[solids.Solid]) -> list[mech_models.CheckResult]:
    every = solids.union(wires)
    others = {
        "the tray body": assembly.whole_body(),
        "the box floor": assembly.solid(parts.PART_BOX_FLOOR),
    }
    checks = [
        fit_results.at_least(
            f"wires: smallest distance to {label} (measured on the drawn path)", solids.near_gap(every, solid, _REACH), MIN_WIRE_CLEARANCE
        )
        for label, solid in others.items()
    ]
    checks.append(
        fit_results.equals(
            "wires: distance to the driver board (the pad models lie between)",
            solids.near_gap(every, assembly.solid(parts.PART_DRIVER_BOARD), _REACH),
            constants.PAD_MODEL_THICKNESS,
            fit_results.ROUND_TOLERANCE_MM,
        )
    )
    board = assembly.board_solid(mech_models.PartKind.LED_BOARD, models.LedBoardId.A)
    checks.append(
        fit_results.equals(
            "wires: distance to LED board A (the pad models lie between)", solids.near_gap(every, board, _REACH), constants.PAD_MODEL_THICKNESS, fit_results.ROUND_TOLERANCE_MM
        )
    )
    ordered = sorted(wires, key=lambda piece: solids.center(piece)[1])
    between = [
        mech_models.Labelled(label=f"wires {index + 1} and {index + 2}", value=solids.min_gap(first, second))
        for index, (first, second) in enumerate(zip(ordered, ordered[1:], strict=False))
    ]
    pitch = constants.EDGE_PAD_PITCH - constants.DRIVER_WIRE_DIAMETER
    checks.append(fit_results.all_equal("wires: distance between neighbouring wires", between, pitch, fit_results.ROUND_TOLERANCE_MM))
    return checks


def _length_of(wire: solids.Solid) -> float:
    radius = constants.DRIVER_WIRE_DIAMETER / 2
    return solids.volume(wire) / (math.pi * radius * radius)


def _length_check(wires: list[solids.Solid]) -> mech_models.CheckResult:
    expected = wiring.wire_length(wiring.driver_wires()[0])
    items = [mech_models.Labelled(label=f"wire {index + 1}", value=_length_of(wire) / expected) for index, wire in enumerate(wires)]
    return fit_results.all_equal("wires: length from the mesh volume against the centre line of the layout (ratio)", items, 1.0, _LENGTH_TOLERANCE)


def _wire_lengths(wires: list[solids.Solid]) -> list[mech_models.Measurement]:
    shortest = min(wires, key=solids.volume)
    longest = max(wires, key=solids.volume)
    return [
        fit_results.measurement("wire length from the mesh volume (shortest wire; centre line of the layout is longer by the bends)", _length_of(shortest)),
        fit_results.measurement("wire length from the mesh volume (longest wire)", _length_of(longest)),
    ]
