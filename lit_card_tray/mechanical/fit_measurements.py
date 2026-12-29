"""The numbers a builder wants to see: slot pitch, lean, sheet thickness, the gap over the LEDs, hole depths and the size of the
tray."""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import fasteners, profile
from lit_card_tray.mechanical import fit_assembly, fit_results, parts, solids
from lit_card_tray.mechanical import models as mech_models

_SHEET_PROBE_Z: float = 40.0
"""Row Z of the horizontal rays that cross the sheets and the grooves (below the bevels of the sheets)."""

_ROW_START_OFFSET: float = 0.5
"""How far in front of the back face of slot 0 the ray along the row starts."""

_HITS_FOR_TWO_SHEETS: int = 4
"""Hits of a ray that crosses two sheets: an entry and an exit for each."""

_BISECTION_STEPS: int = 50
"""Halvings used to find the lean of a card from the size of its bounding box."""


def measure(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """Slot pitch, lean, sheet thickness, gap over the LEDs, groove, hole depth and tray size, measured on the meshes."""
    body = assembly.whole_body()
    entries, exits = _sheet_hits(assembly)
    lean = _measured_lean(assembly)
    measurements = [
        fit_results.measurement("slot pitch along the row (sheet to sheet at one height)", entries[1] - entries[0], constants.SLOT_PITCH),
        fit_results.measurement("lean of the cards, from the bounding box of card 0 (degrees)", math.degrees(lean), constants.LEAN_ANGLE),
        fit_results.measurement(
            "sheet thickness (perpendicular to its faces)", (exits[0] - entries[0]) * math.cos(lean), constants.DIVIDER_SHEET_THICKNESS
        ),
        fit_results.measurement(
            "slot thickness (perpendicular to the sheet faces)", (entries[1] - exits[0]) * math.cos(lean), profile.slot_thickness()
        ),
        fit_results.measurement(
            "bottom edge of a sheet above the top of its LED, at the middle of the LED", _led_to_sheet(assembly), constants.LED_TO_DIVIDER_GAP
        ),
        fit_results.measurement(
            "side wall left behind a groove", _wall_behind_groove(body), constants.SIDE_WALL_THICKNESS - constants.DIVIDER_GROOVE_DEPTH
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


def _sheet_hits(assembly: fit_assembly.Assembly) -> tuple[list[float], list[float]]:
    """Row X where a ray along the row at the probe height enters and leaves each of the first two sheets."""
    start_x = profile.back_face_x(0, _SHEET_PROBE_Z) + _ROW_START_OFFSET
    distances = solids.ray_distances(assembly.sheets(), (start_x, 0.0, _SHEET_PROBE_Z), solids.PLUS_X)
    positions = [start_x + distance for distance in distances]
    if len(positions) < _HITS_FOR_TWO_SHEETS:
        raise ValueError("fewer than two sheets found along the ray")
    return positions[0 : _HITS_FOR_TWO_SHEETS : 2], positions[1 : _HITS_FOR_TWO_SHEETS : 2]


def _led_to_sheet(assembly: fit_assembly.Assembly) -> float:
    """Vertical distance from the top of the first LED of board A, at its middle, up to the sheet over it."""
    led = assembly.pieces_of(assembly.board_name(mech_models.PartKind.LED, models.LedBoardId.A))[0]
    middle = solids.center(led)
    distance = solids.first_distance(assembly.sheets(), (middle[0], middle[1], solids.bounds(led).high[2]), solids.PLUS_Z)
    if distance is None:
        raise ValueError("no sheet over the first LED")
    return distance


def _wall_behind_groove(body: solids.Solid) -> float:
    """Thickness of the +Y side wall behind the groove of slot 0."""
    start = (profile.plane_x(0, constants.DIVIDER_GROOVE_WIDTH / 2, _SHEET_PROBE_Z), 0.0, _SHEET_PROBE_Z)
    distance = solids.first_distance(body, start, (0.0, 1.0, 0.0))
    if distance is None:
        raise ValueError("no side wall behind the groove of slot 0")
    return constants.TRAY_WIDTH / 2 - distance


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
