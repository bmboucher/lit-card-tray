"""The numbers a builder wants to see: slot pitch, lean, divider thickness, hole depths and the size of the tray."""

import math

from lit_card_tray import constants
from lit_card_tray.layout import fasteners, profile
from lit_card_tray.mechanical import fit_assembly, fit_results, parts, solids
from lit_card_tray.mechanical import models as mech_models

_DIVIDER_PROBE_Z: float = 55.0
"""Row Z of the horizontal ray that crosses the dividers (below the wall top, inside the straight part of the faces)."""

_ROW_START_X: float = 24.0
"""Row X from which the ray along the row starts (inside the opening of slot 0 at the probe height)."""

_HITS_FOR_TWO_DIVIDERS: int = 4
"""Hits of a ray that crosses two dividers: an entry and an exit for each."""

_BISECTION_STEPS: int = 50
"""Halvings used to find the lean of a card from the size of its bounding box."""


def measure(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """Slot pitch, lean, divider thickness, hole depth and tray size, measured on the meshes."""
    body = assembly.whole_body()
    entries, exits = _divider_hits(body)
    lean = _measured_lean(assembly)
    measurements = [
        fit_results.measurement("slot pitch along the row (divider to divider at one height)", entries[1] - entries[0], constants.SLOT_PITCH),
        fit_results.measurement("lean of the cards, from the bounding box of card 0 (degrees)", math.degrees(lean), constants.LEAN_ANGLE),
        fit_results.measurement(
            "divider thickness (perpendicular to its faces)", (exits[0] - entries[0]) * math.cos(lean), profile.divider_thickness()
        ),
        fit_results.measurement(
            "slot thickness (perpendicular to the divider faces)", (entries[1] - exits[0]) * math.cos(lean), constants.SLOT_THICKNESS
        ),
        fit_results.measurement("LED insert hole depth", _hole_depth(body), constants.LED_INSERT_HOLE_DEPTH),
    ]
    tray = solids.bounds(assembly.whole_body())
    measurements += [
        fit_results.measurement("tray length", tray.size[0]),
        fit_results.measurement("tray width", tray.size[1], constants.TRAY_WIDTH),
        fit_results.measurement("tray height (rail feet to wall top)", tray.size[2]),
        fit_results.measurement("distance from the tray top to the lid underside", assembly.lid_underside() - tray.high[2]),
    ]
    return mech_models.Findings(measurements=measurements)


###### PRIVATE ######


def _divider_hits(body: solids.Solid) -> tuple[list[float], list[float]]:
    """Row X where a ray along the row at the probe height enters and leaves each of the first two dividers."""
    start = (_ROW_START_X, 0.0, _DIVIDER_PROBE_Z)
    positions = [_ROW_START_X + distance for distance in solids.ray_distances(body, start, solids.PLUS_X)]
    if len(positions) < _HITS_FOR_TWO_DIVIDERS:
        raise ValueError("fewer than two dividers found along the ray")
    return positions[0 : _HITS_FOR_TWO_DIVIDERS : 2], positions[1 : _HITS_FOR_TWO_DIVIDERS : 2]


def _measured_lean(assembly: fit_assembly.Assembly) -> float:
    """Lean in radians of a card from the bounding box of its stack: the box of a stack of thickness T and height H leaning
    by an angle is T cos + H sin along X and H cos + T sin along Z."""
    extent = assembly.part_bounds(parts.card_part_name(0))
    ratio = extent.size[0] / extent.size[2]
    stack = constants.CARD_THICKNESS * constants.PILE_CARD_COUNT
    low, high = 0.0, math.pi / 2
    for _ in range(_BISECTION_STEPS):
        middle = (low + high) / 2
        width = constants.CARD_HEIGHT * math.sin(middle) + stack * math.cos(middle)
        height = constants.CARD_HEIGHT * math.cos(middle) + stack * math.sin(middle)
        if width / height < ratio:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def _hole_depth(body: solids.Solid) -> float:
    hole = fasteners.led_board_fasteners()[0].hole
    start = (hole.x_span.start, hole.y_span.start, hole.z_span.start)
    distance = solids.first_distance(body, start, solids.PLUS_Z)
    if distance is None:
        raise ValueError("no end of the insert hole found")
    return distance
