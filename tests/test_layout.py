"""Reference-value and invariant tests for the derived tray, board and assembly layout."""

import ast
import math
import pathlib
import re
import typing

import numpy
import pytest

from lit_card_tray import constants, models
from lit_card_tray.layout import board as board_layout
from lit_card_tray.layout import cards, checks, compartment, driver, fasteners, floor, frames, joints, profile, rim, wiring

_TOLERANCE: float = 1e-3
_TOP_INDEX: int = 3
_DIVIDER_SAMPLE: int = 5
_X_DECIMALS: int = 3
_PAD_DECIMALS: int = 2
_SCREWS_PER_BOARD: int = 3
_ROW_SLOT_COUNT: int = 24
_DIVIDER_COUNT: int = 25
_RIB_COUNT: int = 25
_EXPECTED_LEAN: tuple[float, float, float] = (0.577350, 0.866025, 0.5)
_EXPECTED_SLOT_FLOOR_LENGTH: float = 6.928203
_EXPECTED_FOOT: float = 3.071797
_EXPECTED_DIVIDER_THICKNESS: float = 2.660254
_EXPECTED_TOP_SHIFT: float = 26.558112
_EXPECTED_RAMP: tuple[float, float, float] = (5.196152, 3.0, 13.0)
_EXPECTED_LIGHT_PIPE_AREA: float = 17.320508
_EXPECTED_TILE_LEDGE: float = 1.464102
_EXPECTED_SEAT_Z: float = 10.0
_EXPECTED_RIB_TOP_Z: float = 9.0
_EXPECTED_BODY_BOTTOM_Z: float = 5.6
_EXPECTED_CENTERS: tuple[tuple[int, float], ...] = ((0, 51.0), (1, 61.0), (11, 161.0), (12, 171.0), (23, 281.0))
_EXPECTED_FLOOR_STARTS: tuple[tuple[int, float], ...] = ((0, 47.535898), (12, 167.535898), (23, 277.535898), (24, 287.535898))
_EXPECTED_CELL_BOUNDS: tuple[float, float] = (46.0, 286.0)
_EXPECTED_DECK_START: float = 257.905988
_EXPECTED_BACK_BLOCK: tuple[tuple[float, float], ...] = (
    (0.3, 5.6),
    (47.535898, 5.6),
    (47.535898, 10.0),
    (20.977786, 56.0),
    (0.3, 56.0),
)
_EXPECTED_FRONT_BLOCK: tuple[tuple[float, float], ...] = (
    (284.464102, 10.0),
    (288.7, 10.0),
    (288.7, 56.0),
    (257.905988, 56.0),
)
_EXPECTED_DIVIDER_5: tuple[tuple[float, float], ...] = (
    (94.464102, 10.0),
    (97.535898, 10.0),
    (70.977786, 56.0),
    (67.905988, 56.0),
)
_EXPECTED_HOLLOW: tuple[tuple[float, float], ...] = (
    (11.55, 5.6),
    (43.5, 5.6),
    (43.5, 11.669873),
    (19.060688, 54.0),
    (11.55, 54.0),
)
_EXPECTED_COMPARTMENT: tuple[tuple[float, float], ...] = ((0.3, 5.6), (9.95, 5.6), (9.95, 44.95), (0.3, 54.6))
_EXPECTED_HOLLOW_ROOF: tuple[float, float] = (2.0, 7.510688)
_EXPECTED_CEILING_AT_BACK: float = 54.6
_EXPECTED_WALL_SPAN: tuple[float, float] = (9.95, 11.55)
_EXPECTED_SIDE_WALL_AT_COMPARTMENT: float = 1.935
_EXPECTED_RIB_SAMPLES: tuple[tuple[int, float, float], ...] = ((0, 43.5, 49.0), (1, 53.0, 59.0), (12, 163.0, 169.0))
_EXPECTED_LAST_RIB: tuple[float, float] = (283.0, 288.7)
_EXPECTED_CAVITY_0: tuple[float, float] = (49.0, 53.0)
_EXPECTED_CAVITY_HALF_WIDTH: float = 29.2
_EXPECTED_FLOOR_ZONE: tuple[float, float] = (43.5, 288.7)
_EXPECTED_BOARD_COMPARTMENT: tuple[float, float] = (45.1, 286.9)
_EXPECTED_SCREW_X: tuple[float, ...] = (56.0, 106.0, 156.0, 176.0, 226.0, 276.0)
_EXPECTED_SCREW_Y: float = 20.0
_EXPECTED_INSERT_HOLE: tuple[float, float, float] = (2.8, 5.6, 8.8)
_EXPECTED_BOARD_SPANS: tuple[tuple[float, float], tuple[float, float]] = ((46.1, 165.9), (166.1, 285.9))
_EXPECTED_BOARD_HALF_WIDTH: float = 29.75
_EXPECTED_BOARD_Z: tuple[float, float] = (4.0, 5.6)
_EXPECTED_SEAM_X: float = 166.0
_EXPECTED_LED_SITES: tuple[float, float] = (4.9, 114.9)
_EXPECTED_BOARD_HOLES: tuple[float, ...] = (9.9, 59.9, 109.9)
_EXPECTED_BACK_PAD_X: tuple[float, float] = (0.3, 2.3)
_EXPECTED_FRONT_PAD_X: tuple[float, float] = (117.5, 119.5)
_EXPECTED_BACK_PADS: tuple[tuple[str, float], ...] = (
    ("L0", 8.89),
    ("P0", 6.35),
    ("L1", 3.81),
    ("P1", 1.27),
    ("L2", -1.27),
    ("P2", -3.81),
    ("L3", -6.35),
    ("P3", -8.89),
)
_EXPECTED_FRONT_PADS: tuple[tuple[str, float], ...] = (("P0", 8.89), ("P1", 3.81), ("P2", -1.27), ("P3", -6.35))
_EXPECTED_SEAM_PAD_GAP: float = 0.8
_EXPECTED_SEAM_LINK_X: tuple[float, float] = (164.5, 167.5)
_EXPECTED_BACK_KEEPOUT_RADII: tuple[float, float] = (1.6, 2.5)
_EXPECTED_DRIVER_FACES: tuple[float, float] = (6.85, 8.45)
_EXPECTED_DRIVER_PART_X: float = 0.825
_EXPECTED_DRIVER_ROW_Z: tuple[float, float] = (5.1, 45.1)
_EXPECTED_DRIVER_HOLES_BOARD: tuple[tuple[float, float], ...] = ((3.5, 3.5), (58.9, 3.5), (3.5, 36.5), (58.9, 36.5))
_EXPECTED_DRIVER_HOLES_ROW: tuple[tuple[float, float], ...] = ((27.7, 8.6), (-27.7, 8.6), (27.7, 41.6), (-27.7, 41.6))
_EXPECTED_DRIVER_BACK_KEEPOUT_RADII: tuple[float, float] = (2.5, 1.8)
_EXPECTED_J4_BOARD_X: tuple[float, ...] = (22.31, 24.85, 27.39, 29.93, 32.47, 35.01, 37.55, 40.09)
_EXPECTED_J4_Z: tuple[float, float] = (5.8, 7.5)
_EXPECTED_LUG_Y: tuple[float, float] = (24.5, 31.7)
_EXPECTED_LUG_Z: tuple[tuple[float, float], tuple[float, float]] = ((0.0, 11.8), (38.4, 44.8))
_EXPECTED_GUSSET: tuple[tuple[float, float], ...] = ((9.95, 36.9), (9.95, 38.4), (8.45, 38.4))
_EXPECTED_SCREW_HOLE_X: tuple[float, float] = (8.45, 11.55)
_EXPECTED_WINDOW: tuple[tuple[float, float], float, tuple[float, float]] = ((9.95, 11.55), 10.5, (5.6, 10.0))
_EXPECTED_NOTCH_COUNT: int = 2
_EXPECTED_NOTCH_X: tuple[float, float] = (0.3, 7.15)
_EXPECTED_NOTCH_Y: tuple[float, float] = (31.7, 33.635)
_EXPECTED_NOTCH_Z: tuple[float, float] = (19.8, 43.25)
_EXPECTED_NOTCH_PROFILE: tuple[tuple[float, float], ...] = ((0.3, 19.8), (7.15, 19.8), (7.15, 36.4), (0.3, 43.25))
_EXPECTED_RELIEFS: tuple[tuple[float, float], ...] = ((23.45, 26.45), (-29.05, -26.05))
_EXPECTED_RELIEF_X: tuple[float, float] = (9.95, 11.55)
_EXPECTED_RELIEF_Z: tuple[float, float] = (20.25, 35.95)
_EXPECTED_CHAIN_PIN_ROW_Z: tuple[float, ...] = (34.45, 31.91, 29.37, 26.83, 24.29, 21.75)
_EXPECTED_CHAIN_PIN_BOARD_Y: tuple[float, ...] = (29.35, 26.81, 24.27, 21.73, 19.19, 16.65)
_EXPECTED_CHAIN_PIN_NETS: tuple[str, ...] = ("GND", "VBUS", "SDA", "SCL", "VBUS", "GND")
_EXPECTED_CHAIN_ROW_Y: tuple[float, float] = (24.95, -27.55)
_EXPECTED_CHAIN_BOARD_X: tuple[float, float] = (6.25, 58.75)
_EXPECTED_CHAIN_BODY_X: tuple[float, float] = (4.31, 6.85)
_EXPECTED_CHAIN_BODY_Z: tuple[float, float] = (20.48, 35.72)
_EXPECTED_SOCKET_BODY_Y: tuple[float, float] = (26.47, 34.98)
_EXPECTED_HEADER_BODY_Y: tuple[float, float] = (-31.59, -29.05)
_EXPECTED_HEADER_PIN_Y: tuple[float, float] = (-37.59, -31.59)
_EXPECTED_HEADER_PIN_X: tuple[float, float] = (5.26, 5.9)
_EXPECTED_JOINT_X: tuple[float, float] = (8.45, 10.45)
_EXPECTED_JOINT_DIAMETER: float = 2.0
_EXPECTED_FACE_RECESS: tuple[float, float] = (-1.345, 2.045)
_EXPECTED_PIN_PROTRUSION: float = 3.955
_EXPECTED_FACE_GAP_AT_ROW_PITCH: float = 1.001429
_EXPECTED_ENGAGEMENT_AT_ROW_PITCH: float = 4.998571
_EXPECTED_FACE_GAP_AT_ZERO_GAP: float = 0.7
_EXPECTED_ENGAGEMENT_AT_ZERO_GAP: float = 5.3
_EXPECTED_HEADER_SUPPORT: float = 2.15
_EXPECTED_CHAIN_PIN_COUNT: int = 6
_FACE_GAP_TOLERANCE: float = 1e-5
_EXPECTED_SIDE_RAIL_Y: tuple[float, float] = (30.235, 33.635)
_EXPECTED_RAILS: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = (
    (286.9, 288.7),
    (43.5, 45.1),
    (9.95, 11.55),
)
_EXPECTED_GAP_Z: tuple[float, float] = (0.0, 5.6)
_EXPECTED_PIECES: tuple[tuple[str, float, float, float, float, float], ...] = (
    ("tray_back_body", 0.3, 164.964102, 0.0, 56.0, 0.0),
    ("tray_front_body", 137.905988, 288.7, 0.0, 56.0, 0.0),
    ("tray_back_light_pipes", 47.535898, 164.364102, 9.0, 13.0, 0.0),
    ("tray_front_light_pipes", 167.535898, 284.464102, 9.0, 13.0, 0.0),
)
_EXPECTED_SPLIT_X: float = 164.464102
_EXPECTED_BACK_CUT_AT_SEAT_POINTS: tuple[tuple[float, float], ...] = (
    (164.364102, -33.635),
    (164.364102, -33.035),
    (164.964102, -32.435),
    (164.964102, -31.435),
    (164.364102, -30.835),
    (164.364102, -30.235),
    (164.364102, 30.235),
    (164.364102, 30.835),
    (164.964102, 31.435),
    (164.964102, 32.435),
    (164.364102, 33.035),
    (164.364102, 33.635),
)
_EXPECTED_KEY_SHOULDER: float = 0.6
_EXPECTED_FRONT_CUT_AT_TOP: tuple[float, float] = (137.905988, -33.635)
_EXPECTED_SMALLEST_PIECE_DISTANCE: float = 0.065465
_EXPECTED_BACK_CARD_TOP: tuple[float, float] = (2.0359, 88.8083)
_EXPECTED_PILE: tuple[float, float] = (90.3083, 3.2917)
_EXPECTED_UPRIGHT: tuple[float, float, float] = (23.4490, 93.6338, -0.0338)
_UPRIGHT_TOLERANCE: float = 1e-4
_EDGE_CONTACT_TOLERANCE: float = 1e-6
_EXACT_TOLERANCE: float = 1e-9
_EXPECTED_UPRIGHT_RUNS: tuple[float, float] = (0.0342, 0.2980)
_EXPECTED_UPRIGHT_FRONT_FOOT: tuple[float, float] = (0.2581, 0.1490)
_SMALL_LEAN_ANGLE: float = 5.0
_EXPECTED_FLATTEST: tuple[float, float] = (36.445, -1.3263)
_EXPECTED_VISIBLE_LENGTHS: tuple[tuple[float, float], ...] = ((0.0, 14.8038), (30.0, 8.2679))
_VISIBLE_STACK_COUNT: int = 10
_STACK_SLOT: int = 3
_STACK_CARD_COUNT: int = 4
_RAMP_CARD_INDICES: tuple[int, ...] = (0, 1, 19)
_RAMP_CARD_SLOT: int = 2
_LIGHT_PIPE_SLOT: int = 5
_LIGHT_PIPE_POINT_COUNT: int = 5
_EXPECTED_LED_SCREW_Z: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = (
    (5.6, 8.6),
    (4.0, 8.0),
    (2.4, 4.0),
)
_EXPECTED_DRIVER_SCREW_X: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = (
    (8.45, 11.45),
    (6.85, 10.85),
    (5.25, 6.85),
)
_EXPECTED_FASTENER_COUNTS: tuple[int, int] = (12, 4)
_EXPECTED_SEAT_DIAMETERS: tuple[float, float, float] = (2.8, 2.0, 4.0)
_EXPECTED_HORIZONTAL_HOLE_DIAMETER: float = 2.9
_ADDRESS_LINE_COUNT: int = 4
_MAPPED_POINT: tuple[float, float] = (12.5, -3.0)
_EXPECTED_MAPPED: tuple[tuple[float, float], tuple[float, float]] = ((58.6, -3.0), (178.6, -3.0))


def _close(actual: float, expected: float) -> bool:
    return math.isclose(actual, expected, abs_tol=_TOLERANCE)


def _pairs(points: list[models.ProfilePoint]) -> list[tuple[float, float]]:
    return [(point.x, point.z) for point in points]


type _Nested = float | typing.Sequence[_Nested]


def _flat(values: _Nested) -> list[float]:
    if isinstance(values, (int, float)):
        return [float(values)]
    return [number for item in values for number in _flat(item)]


def _span(span: models.Span) -> tuple[float, float]:
    return (span.start, span.end)


def _constants_after_edit(edits: dict[str, object]) -> dict[str, object]:
    """Every constant of ``constants.py`` as it would be after editing the named ones to the given values.

    The module source is evaluated again with those assignments replaced, so each constant that is defined from an
    edited one (``CARD_SEAT_Z``, ``LED_BOARD_LENGTH``, ...) gets the value that its own expression gives.
    """
    tree = ast.parse(pathlib.Path(constants.__file__).read_text(encoding="utf-8"))
    edited: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id in edits:
            node.value = ast.parse(repr(edits[node.target.id]), mode="eval").body
            edited.add(node.target.id)
    assert edited == set(edits), f"not assigned in constants.py: {set(edits) - edited}"
    namespace: dict[str, object] = {}
    exec(compile(tree, constants.__file__, "exec"), namespace)
    return {name: value for name, value in namespace.items() if name.isupper()}


def _problems_after_edit(monkeypatch: pytest.MonkeyPatch, name: str, value: object) -> list[str]:
    """The problems ``checks.all_problems`` reports after the constant ``name`` is edited to ``value`` in ``constants.py``."""
    for constant_name, new_value in _constants_after_edit({name: value}).items():
        if new_value != getattr(constants, constant_name):
            monkeypatch.setattr(constants, constant_name, new_value)
    return checks.all_problems()


# ---------------------------------------------------------------- slots, dividers, outlines


def test_lean_trigonometry() -> None:
    """tan, cos and sin of the 30 degree lean."""
    assert (profile.lean_tan(), profile.lean_cos(), profile.lean_sin()) == pytest.approx(_EXPECTED_LEAN, abs=_TOLERANCE)


def test_slot_grid_and_derived_lengths() -> None:
    """Slot centres, floor starts, floor length, divider thickness, top shift, seat and cavity top heights."""
    slots = profile.slots()
    assert len(slots) == _ROW_SLOT_COUNT
    for index, centre in _EXPECTED_CENTERS:
        assert _close(slots[index].center_x, centre)
    for index, start in _EXPECTED_FLOOR_STARTS:
        assert _close(profile.slot_floor_start_x(index), start)
    assert _close(profile.slot_floor_length(), _EXPECTED_SLOT_FLOOR_LENGTH)
    assert _close(profile.divider_foot_length(), _EXPECTED_FOOT)
    assert _close(profile.divider_thickness(), _EXPECTED_DIVIDER_THICKNESS)
    assert _close(profile.divider_top_shift(), _EXPECTED_TOP_SHIFT)
    assert _close(constants.CARD_SEAT_Z, _EXPECTED_SEAT_Z)
    assert _close(profile.rib_top_z(), _EXPECTED_RIB_TOP_Z)
    assert _close(constants.BODY_BOTTOM_Z, _EXPECTED_BODY_BOTTOM_Z)
    assert _close(floor.tile_ledge(), _EXPECTED_TILE_LEDGE)


def test_cells() -> None:
    """24 cells of 10 from X = 46 to X = 286, each centred on its slot."""
    cells = floor.cells()
    assert len(cells) == _ROW_SLOT_COUNT
    assert _close(cells[0].start, _EXPECTED_CELL_BOUNDS[0]) and _close(cells[-1].end, _EXPECTED_CELL_BOUNDS[1])
    for slot, cell in zip(profile.slots(), cells, strict=True):
        assert _close(slot.center_x, cell.center)
        assert _close(cell.length, constants.SLOT_PITCH)


def test_dividers_tile_the_row() -> None:
    """25 dividers; D_k's foot ends where slot k's floor begins and D_(k+1)'s begins where it ends."""
    dividers = profile.dividers()
    assert len(dividers) == _DIVIDER_COUNT
    for slot in profile.slots():
        assert _close(dividers[slot.index].foot.end, slot.floor.start)
        assert _close(dividers[slot.index + 1].foot.start, slot.floor.end)
    assert all(_close(divider.foot.length, _EXPECTED_FOOT) for divider in dividers)


def test_divider_faces_lean() -> None:
    """The front face of D_k leans back by tan * (Z - 8) and the rear face is 3.07 behind it."""
    assert _close(profile.divider_front_x(0, constants.WALL_TOP_Z), _EXPECTED_BACK_BLOCK[_TOP_INDEX][0])
    assert _close(profile.divider_back_x(constants.SPLIT_DIVIDER_INDEX, _EXPECTED_SEAT_Z), _EXPECTED_SPLIT_X)
    assert _close(profile.divider_back_x(constants.SPLIT_DIVIDER_INDEX, _EXPECTED_SEAT_Z - 1.0), _EXPECTED_SPLIT_X)
    assert _close(profile.divider_back_x(0, _EXPECTED_HOLLOW[_TOP_INDEX][1]), _EXPECTED_HOLLOW[_TOP_INDEX][0])
    assert _flat(_pairs(profile.divider_profile(_DIVIDER_SAMPLE))) == pytest.approx(_flat(_EXPECTED_DIVIDER_5), abs=_TOLERANCE)


def test_back_block_and_front_block() -> None:
    """The outlines of the back block and of the front block, and the deck."""
    assert _flat(_pairs(profile.back_block_profile())) == pytest.approx(_flat(_EXPECTED_BACK_BLOCK), abs=_TOLERANCE)
    assert _flat(_pairs(profile.front_block_profile())) == pytest.approx(_flat(_EXPECTED_FRONT_BLOCK), abs=_TOLERANCE)
    deck = profile.front_block_deck_span()
    assert _close(deck.start, _EXPECTED_DECK_START) and _close(deck.end, constants.TRAY_END_X)


def test_seat_ramp_and_light_pipe() -> None:
    """The ramp is perpendicular to the dividers, 6 long, and ends on the rear face of the next divider."""
    assert (profile.ramp_run(), profile.ramp_rise(), profile.ramp_front_z()) == pytest.approx(_EXPECTED_RAMP, abs=_TOLERANCE)
    section = profile.light_pipe_profile(_LIGHT_PIPE_SLOT)
    assert len(section) == _LIGHT_PIPE_POINT_COUNT
    assert _close(profile.light_pipe_section_area(), _EXPECTED_LIGHT_PIPE_AREA)
    top = section[_LIGHT_PIPE_POINT_COUNT - 2]
    assert _close(top.x, profile.divider_back_x(_LIGHT_PIPE_SLOT + 1, top.z))
    assert _close(section[0].z, _EXPECTED_RIB_TOP_Z) and _close(section[-1].z, _EXPECTED_SEAT_Z)


def test_hollow_and_compartment_outlines() -> None:
    """The hollow under the first divider and the driver compartment, with the wall and the roof between."""
    assert _flat(_pairs(compartment.hollow_profile())) == pytest.approx(_flat(_EXPECTED_HOLLOW), abs=_TOLERANCE)
    assert _flat(_pairs(compartment.driver_compartment_profile())) == pytest.approx(_flat(_EXPECTED_COMPARTMENT), abs=_TOLERANCE)
    assert _close(compartment.hollow_roof_thickness(), _EXPECTED_HOLLOW_ROOF[0])
    assert _close(compartment.hollow_roof_length(), _EXPECTED_HOLLOW_ROOF[1])
    assert _close(compartment.ceiling_z(constants.TRAY_START_X), _EXPECTED_CEILING_AT_BACK)
    assert _span(compartment.compartment_wall_span()) == pytest.approx(_EXPECTED_WALL_SPAN, abs=_TOLERANCE)
    assert _close(compartment.side_wall_thickness_at_compartment(), _EXPECTED_SIDE_WALL_AT_COMPARTMENT)


# ---------------------------------------------------------------- floor zone, rim, compartment features


def test_floor_zone_ribs_and_cavities() -> None:
    """The floor zone, the 25 ribs, the 24 cavities and the 24 tiles."""
    assert _span(floor.floor_zone_span()) == pytest.approx(_EXPECTED_FLOOR_ZONE, abs=_TOLERANCE)
    assert _span(floor.board_compartment_span()) == pytest.approx(_EXPECTED_BOARD_COMPARTMENT, abs=_TOLERANCE)
    ribs = floor.ribs()
    assert len(ribs) == _RIB_COUNT
    for index, start, end in _EXPECTED_RIB_SAMPLES:
        assert _span(ribs[index]) == pytest.approx((start, end), abs=_TOLERANCE)
    assert _span(ribs[-1]) == pytest.approx(_EXPECTED_LAST_RIB, abs=_TOLERANCE)
    cavities = floor.cavities()
    tiles = floor.tiles()
    assert len(cavities) == len(tiles) == _ROW_SLOT_COUNT
    assert _span(cavities[0].x_span) == pytest.approx(_EXPECTED_CAVITY_0, abs=_TOLERANCE)
    for slot, cavity, tile in zip(profile.slots(), cavities, tiles, strict=True):
        assert _close(cavity.x_span.center, slot.center_x)
        assert _close(cavity.x_span.length, constants.LED_CAVITY_LENGTH)
        assert _close(cavity.y_span.end, _EXPECTED_CAVITY_HALF_WIDTH)
        assert tile.x_span == slot.floor
        assert _close(tile.y_span.length, constants.POCKET_WIDTH)
    zone = floor.cavity_z_span()
    assert (zone.start, zone.end) == pytest.approx((_EXPECTED_BODY_BOTTOM_Z, _EXPECTED_RIB_TOP_Z), abs=_TOLERANCE)


def test_led_insert_holes() -> None:
    """Twelve vertical holes of 2.8, 3.2 deep, in the ribs at the cell boundaries, Y = +-20."""
    holes = floor.led_insert_holes()
    assert len(holes) == 2 * len(_EXPECTED_SCREW_X)
    assert sorted({round(hole.x_span.start, _X_DECIMALS) for hole in holes}) == sorted(_EXPECTED_SCREW_X)
    assert {abs(hole.y_span.start) for hole in holes} == {_EXPECTED_SCREW_Y}
    for hole in holes:
        assert hole.axis == models.Axis.VERTICAL
        assert (hole.diameter, hole.z_span.start, hole.z_span.end) == pytest.approx(_EXPECTED_INSERT_HOLE, abs=_TOLERANCE)


def test_lugs_screw_holes_window_and_notches() -> None:
    """The four lugs with their gussets, the four horizontal holes and the window."""
    lugs = compartment.lugs()
    assert len(lugs) == len(_EXPECTED_DRIVER_HOLES_ROW)
    for index, lug in enumerate(lugs):
        upper = index >= len(lugs) // 2
        sign = 1.0 if _EXPECTED_DRIVER_HOLES_ROW[index][0] > 0 else -1.0
        assert _span(lug.block.x_span) == pytest.approx(_EXPECTED_DRIVER_FACES[1:] + (_EXPECTED_WALL_SPAN[0],), abs=_TOLERANCE)
        assert _span(lug.block.z_span) == pytest.approx(_EXPECTED_LUG_Z[int(upper)], abs=_TOLERANCE)
        assert sorted(abs(value) for value in _span(lug.block.y_span)) == pytest.approx(_EXPECTED_LUG_Y, abs=_TOLERANCE)
        assert lug.block.y_span.center * sign > 0
        assert bool(lug.gusset) == upper
    assert _flat(_pairs(lugs[-1].gusset)) == pytest.approx(_flat(_EXPECTED_GUSSET), abs=_TOLERANCE)
    for hole, (hole_y, hole_z) in zip(compartment.driver_screw_holes(), _EXPECTED_DRIVER_HOLES_ROW, strict=True):
        assert hole.axis == models.Axis.ALONG_ROW
        assert _span(hole.x_span) == pytest.approx(_EXPECTED_SCREW_HOLE_X, abs=_TOLERANCE)
        assert (hole.y_span.start, hole.z_span.start, hole.diameter) == pytest.approx((hole_y, hole_z, _EXPECTED_HORIZONTAL_HOLE_DIAMETER), abs=_TOLERANCE)
    window = compartment.wire_window()
    assert _span(window.x_span) == pytest.approx(_EXPECTED_WINDOW[0], abs=_TOLERANCE)
    assert _close(window.y_span.end, _EXPECTED_WINDOW[1]) and _close(window.y_span.start, -_EXPECTED_WINDOW[1])
    assert _span(window.z_span) == pytest.approx(_EXPECTED_WINDOW[2], abs=_TOLERANCE)


_RAISED_RUN_HEIGHT: float = 3.9
_PATCH_OFFSET: float = 10.0
_PATCH_LENGTH: float = 6.0
_WIDE_FOOT_BLOCK_INNER_Y: float = 8.0
"""Inner face of the patched foot blocks of the wire test: inside the |Y| 8.89 of the outermost wires."""
_EXPECTED_RAIL_COUNT: int = 9
"""Two side rails, two rails beside the driver compartment, the front, board and wall rails and two foot blocks; nothing
else (no rail across the back end)."""

_EXPECTED_COMPARTMENT_SIDE_RAIL: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = (
    (0.3, 9.95),
    (31.7, 33.635),
    (0.0, 5.6),
)
_EXPECTED_FOOT_BLOCK: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = (
    (0.3, 43.5),
    (10.5, 33.635),
    (0.0, 4.6),
)
_EXPECTED_SIDE_RAIL_X: tuple[float, float] = (9.95, 288.7)


def _assert_mirrored_boxes(
    pair: list[models.Box], expected: tuple[tuple[float, float], tuple[float, float], tuple[float, float]]
) -> None:
    """The +Y box has the expected X, Y and Z spans and the -Y box is its mirror image."""
    assert len(pair) == 2
    assert _span(pair[0].x_span) == pytest.approx(expected[0], abs=_TOLERANCE)
    assert _span(pair[0].y_span) == pytest.approx(expected[1], abs=_TOLERANCE)
    assert _span(pair[0].z_span) == pytest.approx(expected[2], abs=_TOLERANCE)
    assert _span(pair[1].x_span) == pytest.approx(expected[0], abs=_TOLERANCE)
    assert _span(pair[1].y_span) == pytest.approx((-expected[1][1], -expected[1][0]), abs=_TOLERANCE)
    assert _span(pair[1].z_span) == pytest.approx(expected[2], abs=_TOLERANCE)


def test_rim_blocks() -> None:
    """The nine boxes of the tray's foot and the full-height gaps of the board rail and the wall rail."""
    side = rim.side_rails()
    assert _span(side[0].y_span) == pytest.approx(_EXPECTED_SIDE_RAIL_Y, abs=_TOLERANCE)
    assert _span(side[0].x_span) == pytest.approx(_EXPECTED_SIDE_RAIL_X, abs=_TOLERANCE)
    assert _span(side[1].y_span) == pytest.approx((-_EXPECTED_SIDE_RAIL_Y[1], -_EXPECTED_SIDE_RAIL_Y[0]), abs=_TOLERANCE)
    _assert_mirrored_boxes(rim.compartment_side_rails(), _EXPECTED_COMPARTMENT_SIDE_RAIL)
    _assert_mirrored_boxes(rim.foot_blocks(), _EXPECTED_FOOT_BLOCK)
    rails = (rim.front_rail(), rim.board_rail(), rim.wall_rail())
    for rail, expected in zip(rails, _EXPECTED_RAILS, strict=True):
        assert _span(rail.x_span) == pytest.approx(expected, abs=_TOLERANCE)
        assert _close(rail.y_span.end, floor.inner_half_width())
    for gap in rim.rail_gaps():
        assert _span(gap.z_span) == pytest.approx(_EXPECTED_GAP_Z, abs=_TOLERANCE)
        assert _close(gap.y_span.end, constants.WIRE_WINDOW_HALF_WIDTH)
    assert _flat([_span(gap.x_span) for gap in rim.rail_gaps()]) == pytest.approx(_flat(list(_EXPECTED_RAILS[1:])), abs=_TOLERANCE)
    assert len(rim.rim_solids()) == _EXPECTED_RAIL_COUNT
    assert not hasattr(rim, "back_rail")
    compartment_box = rim.board_compartment_box()
    assert _span(compartment_box.x_span) == pytest.approx(_EXPECTED_BOARD_COMPARTMENT, abs=_TOLERANCE)
    assert _span(compartment_box.z_span) == pytest.approx((0.0, _EXPECTED_BODY_BOTTOM_Z), abs=_TOLERANCE)


def test_connector_notches_and_solder_reliefs() -> None:
    """Two notches through the side walls (mirror images) and two reliefs through the compartment wall."""
    assert _flat(_pairs(compartment.connector_notch_profile())) == pytest.approx(_flat(_EXPECTED_NOTCH_PROFILE), abs=_TOLERANCE)
    notches = compartment.connector_notches()
    assert len(notches) == _EXPECTED_NOTCH_COUNT
    assert _span(notches[0].x_span) == pytest.approx(_EXPECTED_NOTCH_X, abs=_TOLERANCE)
    assert _span(notches[0].y_span) == pytest.approx(_EXPECTED_NOTCH_Y, abs=_TOLERANCE)
    assert _span(notches[0].z_span) == pytest.approx(_EXPECTED_NOTCH_Z, abs=_TOLERANCE)
    assert _span(notches[1].y_span) == pytest.approx((-_EXPECTED_NOTCH_Y[1], -_EXPECTED_NOTCH_Y[0]), abs=_TOLERANCE)
    assert _span(notches[1].z_span) == pytest.approx(_EXPECTED_NOTCH_Z, abs=_TOLERANCE)
    reliefs = compartment.solder_reliefs()
    assert len(reliefs) == len(_EXPECTED_RELIEFS)
    for relief, expected_y in zip(reliefs, _EXPECTED_RELIEFS, strict=True):
        assert _span(relief.x_span) == pytest.approx(_EXPECTED_RELIEF_X, abs=_TOLERANCE)
        assert _span(relief.y_span) == pytest.approx(expected_y, abs=_TOLERANCE)
        assert _span(relief.z_span) == pytest.approx(_EXPECTED_RELIEF_Z, abs=_TOLERANCE)


def test_chain_pins_and_bodies() -> None:
    """Six holes per connector, pin 1 at the top, on the same board y and nets; bodies, pins and joint rods in the row frame."""
    for kind, column, row_y in zip(
        (models.ChainConnectorKind.SOCKET, models.ChainConnectorKind.HEADER), _EXPECTED_CHAIN_BOARD_X, _EXPECTED_CHAIN_ROW_Y, strict=True
    ):
        pins = driver.chain_pins(kind)
        assert [pin.number for pin in pins] == list(range(1, _EXPECTED_CHAIN_PIN_COUNT + 1))
        assert tuple(pin.net for pin in pins) == _EXPECTED_CHAIN_PIN_NETS
        assert tuple(pin.center.y for pin in pins) == pytest.approx(_EXPECTED_CHAIN_PIN_BOARD_Y, abs=_TOLERANCE)
        assert tuple(pin.row_z for pin in pins) == pytest.approx(_EXPECTED_CHAIN_PIN_ROW_Z, abs=_TOLERANCE)
        assert all(_close(pin.center.x, column) and _close(pin.row_y, row_y) for pin in pins)
        joints_ = driver.chain_joints(kind)
        assert len(joints_) == _EXPECTED_CHAIN_PIN_COUNT
        for joint, pin in zip(joints_, pins, strict=True):
            assert joint.axis == models.Axis.ALONG_ROW
            assert _span(joint.x_span) == pytest.approx(_EXPECTED_JOINT_X, abs=_TOLERANCE)
            assert (joint.y_span.start, joint.z_span.start, joint.diameter) == pytest.approx(
                (row_y, pin.row_z, _EXPECTED_JOINT_DIAMETER), abs=_TOLERANCE
            )
    socket = driver.chain_body(models.ChainConnectorKind.SOCKET)
    header = driver.chain_body(models.ChainConnectorKind.HEADER)
    assert _span(socket.y_span) == pytest.approx(_EXPECTED_SOCKET_BODY_Y, abs=_TOLERANCE)
    assert _span(header.y_span) == pytest.approx(_EXPECTED_HEADER_BODY_Y, abs=_TOLERANCE)
    for body in (socket, header):
        assert _span(body.x_span) == pytest.approx(_EXPECTED_CHAIN_BODY_X, abs=_TOLERANCE)
        assert _span(body.z_span) == pytest.approx(_EXPECTED_CHAIN_BODY_Z, abs=_TOLERANCE)
    header_pins = driver.chain_header_pins()
    assert len(header_pins) == _EXPECTED_CHAIN_PIN_COUNT
    for pin_box, expected_z in zip(header_pins, _EXPECTED_CHAIN_PIN_ROW_Z, strict=True):
        assert _span(pin_box.y_span) == pytest.approx(_EXPECTED_HEADER_PIN_Y, abs=_TOLERANCE)
        assert _span(pin_box.x_span) == pytest.approx(_EXPECTED_HEADER_PIN_X, abs=_TOLERANCE)
        assert _close(pin_box.z_span.center, expected_z)


def test_chain_connectors_mate_between_rows() -> None:
    """Faces, recesses, protrusion, support and the engagement of the header pins in the next row's socket."""
    socket = models.ChainConnectorKind.SOCKET
    header = models.ChainConnectorKind.HEADER
    assert _close(driver.chain_mating_face_y(socket), _EXPECTED_SOCKET_BODY_Y[1])
    assert _close(driver.chain_mating_face_y(header), _EXPECTED_HEADER_BODY_Y[0])
    assert _close(driver.chain_face_recess(socket), _EXPECTED_FACE_RECESS[0])
    assert _close(driver.chain_socket_protrusion(), -_EXPECTED_FACE_RECESS[0])
    assert _close(driver.chain_face_recess(header), _EXPECTED_FACE_RECESS[1])
    assert _close(driver.chain_pin_protrusion(), _EXPECTED_PIN_PROTRUSION)
    assert _close(driver.chain_header_body_support(), _EXPECTED_HEADER_SUPPORT)
    row_gap = constants.ROW_PITCH - constants.TRAY_WIDTH
    assert driver.chain_face_gap(row_gap) == pytest.approx(_EXPECTED_FACE_GAP_AT_ROW_PITCH, abs=_FACE_GAP_TOLERANCE)
    assert driver.chain_engagement(row_gap) == pytest.approx(_EXPECTED_ENGAGEMENT_AT_ROW_PITCH, abs=_FACE_GAP_TOLERANCE)
    assert driver.chain_face_gap(0.0) == pytest.approx(_EXPECTED_FACE_GAP_AT_ZERO_GAP, abs=_TOLERANCE)
    assert driver.chain_engagement(0.0) == pytest.approx(_EXPECTED_ENGAGEMENT_AT_ZERO_GAP, abs=_TOLERANCE)


# ---------------------------------------------------------------- printed pieces


def test_printed_pieces() -> None:
    """The four pieces, their extents, their Z extents (the bodies stand on their rails) and their print offsets (all 0)."""
    pieces = joints.printed_pieces()
    assert [piece.name for piece in pieces] == [name for name, *_ in _EXPECTED_PIECES]
    for piece, (name, start, end, z_start, z_end, offset) in zip(pieces, _EXPECTED_PIECES, strict=True):
        assert (piece.x_span.start, piece.x_span.end) == pytest.approx((start, end), abs=_TOLERANCE), name
        assert (piece.z_span.start, piece.z_span.end) == pytest.approx((z_start, z_end), abs=_TOLERANCE), name
        assert _close(piece.print_z_offset, offset)
        assert _close(piece.print_height, z_end - offset)
    bodies = [piece for piece in pieces if piece.kind == models.PieceKind.BODY]
    assert bodies[0].slot_indices == list(range(constants.SPLIT_DIVIDER_INDEX))
    assert bodies[1].slot_indices == list(range(constants.SPLIT_DIVIDER_INDEX, _ROW_SLOT_COUNT))
    assert len(pieces) == len(_EXPECTED_PIECES)


def test_split_boundary() -> None:
    """The cut of the body follows the rear face of D_12, has keys 0.6 deep between 0.6 shoulders and a gap of 0.1."""
    assert _close(joints.split_x(), _EXPECTED_SPLIT_X)
    assert _close(joints.key_shoulder_width(), _EXPECTED_KEY_SHOULDER)
    back = joints.split_boundary(models.PieceId.BACK, constants.CARD_SEAT_Z)
    front = joints.split_boundary(models.PieceId.FRONT, constants.CARD_SEAT_Z)
    top = joints.split_boundary(models.PieceId.FRONT, constants.WALL_TOP_Z)
    assert _flat([(point.x, point.y) for point in back]) == pytest.approx(_flat(_EXPECTED_BACK_CUT_AT_SEAT_POINTS), abs=_TOLERANCE)
    assert len(front) == len(back)
    assert (top[0].x, top[0].y) == pytest.approx(_EXPECTED_FRONT_CUT_AT_TOP, abs=_TOLERANCE)
    for front_point, back_point in zip(front, back, strict=True):
        assert _close(front_point.x - back_point.x, constants.JOINT_GAP)
    assert joints.smallest_piece_distance() == pytest.approx(_EXPECTED_SMALLEST_PIECE_DISTANCE, abs=_TOLERANCE)
    assert joints.body_piece_at_underside(joints.split_x() - constants.JOINT_GAP) == models.PieceId.BACK
    assert joints.body_piece_at_underside(joints.split_x()) == models.PieceId.FRONT


# ---------------------------------------------------------------- boards


def test_led_board_placement() -> None:
    """Both boards are translations: A at X 46.1 to 165.9, B at 166.1 to 285.9, |Y| <= 29.75, Z 4.0 to 5.6."""
    for board, expected in zip((models.LedBoardId.A, models.LedBoardId.B), _EXPECTED_BOARD_SPANS, strict=True):
        assert _span(frames.led_board_x_span(board)) == pytest.approx(expected, abs=_TOLERANCE)
        box = frames.led_board_box(board)
        assert _close(box.y_span.end, _EXPECTED_BOARD_HALF_WIDTH)
        assert _span(box.z_span) == pytest.approx(_EXPECTED_BOARD_Z, abs=_TOLERANCE)
    assert _close(frames.seam_x(), _EXPECTED_SEAM_X)
    mapped_a = frames.board_to_row(models.LedBoardId.A, models.BoardPoint(x=_MAPPED_POINT[0], y=_MAPPED_POINT[1]))
    mapped_b = frames.board_to_row(models.LedBoardId.B, models.BoardPoint(x=_MAPPED_POINT[0], y=_MAPPED_POINT[1]))
    assert (mapped_a.x, mapped_a.y) == pytest.approx(_EXPECTED_MAPPED[0], abs=_TOLERANCE)
    assert (mapped_b.x, mapped_b.y) == pytest.approx(_EXPECTED_MAPPED[1], abs=_TOLERANCE)
    for board in (models.LedBoardId.A, models.LedBoardId.B):
        back = frames.row_to_board(board, frames.board_to_row(board, models.BoardPoint(x=_MAPPED_POINT[0], y=_MAPPED_POINT[1])))
        assert (back.x, back.y) == pytest.approx(_MAPPED_POINT, abs=_TOLERANCE)


def test_row_slot_index_is_not_reversed() -> None:
    """Row slots count 0..11 on board A and 12..23 on board B, in order."""
    indices = [
        frames.row_slot_index(board, slot_index)
        for board in (models.LedBoardId.A, models.LedBoardId.B)
        for slot_index in range(constants.SLOTS_PER_BOARD)
    ]
    assert indices == list(range(_ROW_SLOT_COUNT))


def test_led_sites_land_on_row_slots() -> None:
    """The LED rows are at x = 4.9 + 10 i on both boards and land on the slot centres in the row frame."""
    centres = [slot.center_x for slot in profile.slots()]
    assert _close(board_layout.led_site_x(0), _EXPECTED_LED_SITES[0])
    assert _close(board_layout.led_site_x(constants.SLOTS_PER_BOARD - 1), _EXPECTED_LED_SITES[1])
    for board in (models.LedBoardId.A, models.LedBoardId.B):
        sites = board_layout.led_sites_in_row(board)
        assert len(sites) == constants.SLOTS_PER_BOARD * constants.LEDS_PER_SLOT
        for site in sites:
            assert _close(site.led_center.x, centres[site.row_slot_index])
            assert _close(site.resistor_center.x, centres[site.row_slot_index])
    region = board_layout.led_board_cavity_region()
    assert _close(region.y_span.end, _EXPECTED_CAVITY_HALF_WIDTH)
    for site in board_layout.led_sites():
        assert _close(site.resistor_center.y - site.led_center.y, constants.RESISTOR_OFFSET_Y)


def test_led_board_mount_holes() -> None:
    """Six holes of 2.6 at x = 9.9, 59.9, 109.9 and y = +-20, with the keep-out radii of the two layers."""
    holes = board_layout.mount_holes()
    assert len(holes) == 2 * len(_EXPECTED_BOARD_HOLES)
    assert sorted({round(hole.center.x, _X_DECIMALS) for hole in holes}) == sorted(_EXPECTED_BOARD_HOLES)
    assert all(_close(abs(hole.center.y), _EXPECTED_SCREW_Y) for hole in holes)
    for hole in holes:
        assert _close(hole.diameter, constants.MOUNT_HOLE_DIAMETER)
        assert (hole.keepout_radius(models.BoardSide.FRONT), hole.keepout_radius(models.BoardSide.BACK)) == pytest.approx(
            _EXPECTED_BACK_KEEPOUT_RADII, abs=_TOLERANCE
        )
    row_x = sorted({round(frames.board_to_row(models.LedBoardId.A, hole.center).x, _X_DECIMALS) for hole in holes})
    assert row_x == list(_EXPECTED_SCREW_X[:_SCREWS_PER_BOARD])


def test_led_board_pads() -> None:
    """Eight back-end pads and four front-end pads, all on the back layer; nets, Y and X extents as specified."""
    pads = board_layout.edge_pads()
    back = [pad for pad in pads if pad.edge == models.PadEdge.BACK]
    front = [pad for pad in pads if pad.edge == models.PadEdge.FRONT]
    assert [(pad.net, round(pad.y, 2)) for pad in back] == list(_EXPECTED_BACK_PADS)
    assert [(pad.net, round(pad.y, 2)) for pad in front] == list(_EXPECTED_FRONT_PADS)
    assert all(pad.side == models.BoardSide.BACK for pad in pads)
    assert _span(back[0].x_span) == pytest.approx(_EXPECTED_BACK_PAD_X, abs=_TOLERANCE)
    assert _span(front[0].x_span) == pytest.approx(_EXPECTED_FRONT_PAD_X, abs=_TOLERANCE)
    assert _span(board_layout.edge_pad_x_span(models.PadEdge.FRONT)) == pytest.approx(_EXPECTED_FRONT_PAD_X, abs=_TOLERANCE)
    assert _close(board_layout.seam_pad_gap(), _EXPECTED_SEAM_PAD_GAP)


def test_seam_links() -> None:
    """Four links of 3.0 across X = 166 at the front-end pad positions, on the back of the boards."""
    links = board_layout.seam_links()
    assert len(links) == len(_EXPECTED_FRONT_PADS)
    assert [round(link_y, _PAD_DECIMALS) for link_y in board_layout.seam_link_ys()] == [pad_y for _, pad_y in _EXPECTED_FRONT_PADS]
    for link in links:
        assert _span(link.x_span) == pytest.approx(_EXPECTED_SEAM_LINK_X, abs=_TOLERANCE)
        assert link.z_span.end < constants.LED_BOARD_BOTTOM_Z


def test_driver_board_placement() -> None:
    """Faces at X 6.85 and 8.45, the tallest part at 0.825, Z 5.1 to 45.1, row Y = 31.2 - x and Z = 5.1 + y."""
    assert (frames.driver_face_x(models.BoardSide.FRONT), frames.driver_face_x(models.BoardSide.BACK)) == pytest.approx(
        _EXPECTED_DRIVER_FACES, abs=_TOLERANCE
    )
    box = frames.driver_board_box()
    assert _span(box.z_span) == pytest.approx(_EXPECTED_DRIVER_ROW_Z, abs=_TOLERANCE)
    assert _close(frames.driver_part_envelope_box().x_span.start, _EXPECTED_DRIVER_PART_X)
    holes = driver.mount_holes()
    assert _flat([(hole.center.x, hole.center.y) for hole in holes]) == pytest.approx(_flat(_EXPECTED_DRIVER_HOLES_BOARD), abs=_TOLERANCE)
    assert _flat([(pos.row_y, pos.row_z) for pos in driver.mount_hole_row_positions()]) == pytest.approx(
        _flat(_EXPECTED_DRIVER_HOLES_ROW), abs=_TOLERANCE
    )
    assert (holes[0].keepout_radius(models.BoardSide.FRONT), holes[0].keepout_radius(models.BoardSide.BACK)) == pytest.approx(
        _EXPECTED_DRIVER_BACK_KEEPOUT_RADII, abs=_TOLERANCE
    )
    for hole in holes:
        position = frames.driver_board_to_row(hole.center)
        back = frames.row_to_driver_board(position)
        assert _close(back.x, hole.center.x) and _close(back.y, hole.center.y)


def test_driver_j4_pads() -> None:
    """J4 reads L0, P0, L1, P1, L2, P2, L3, P3 by increasing board x, at the same row Y as the LED board A pads."""
    pads = driver.link_pads()
    assert [pad.net for pad in pads] == [name for name, _ in _EXPECTED_BACK_PADS]
    assert [pad.board_x for pad in pads] == pytest.approx(_EXPECTED_J4_BOARD_X, abs=_TOLERANCE)
    assert [pad.row_y for pad in pads] == pytest.approx([pad_y for _, pad_y in _EXPECTED_BACK_PADS], abs=_TOLERANCE)
    assert _span(pads[0].row_z_span) == pytest.approx(_EXPECTED_J4_Z, abs=_TOLERANCE)
    assert all(pads[index].board_x < pads[index + 1].board_x for index in range(len(pads) - 1))


_EXPECTED_WIRE_X: tuple[float, ...] = (8.5, 13.05, 17.05, 48.4)
_EXPECTED_WIRE_Z: tuple[float, ...] = (6.65, 6.65, 3.55, 3.55)
_EXPECTED_WIRE_DIAMETER: float = 0.8
_EXPECTED_WIRE_SLOPE_X: float = 4.0


def test_driver_wires() -> None:
    """Eight wires, one per J4 pad: the first starts on the pad model, leaves the window, slopes and runs at 1.55."""
    wires = wiring.driver_wires()
    assert [wire.net for wire in wires] == [pad.net for pad in driver.link_pads()]
    assert [wire.row_y for wire in wires] == pytest.approx([pad.row_y for pad in driver.link_pads()], abs=_TOLERANCE)
    first = wires[0]
    assert first.diameter == pytest.approx(_EXPECTED_WIRE_DIAMETER, abs=_TOLERANCE)
    assert [point.x for point in first.points] == pytest.approx(_EXPECTED_WIRE_X, abs=_TOLERANCE)
    assert [point.z for point in first.points] == pytest.approx(_EXPECTED_WIRE_Z, abs=_TOLERANCE)
    assert wiring.run_height() == pytest.approx(_EXPECTED_WIRE_Z[-1], abs=_TOLERANCE)
    expected_length = (
        (_EXPECTED_WIRE_X[1] - _EXPECTED_WIRE_X[0])
        + math.hypot(_EXPECTED_WIRE_SLOPE_X, _EXPECTED_WIRE_Z[1] - _EXPECTED_WIRE_Z[2])
        + (_EXPECTED_WIRE_X[-1] - _EXPECTED_WIRE_X[-2])
    )
    assert wiring.wire_length(first) == pytest.approx(expected_length, abs=_TOLERANCE)
    slope_middle = (_EXPECTED_WIRE_X[1] + _EXPECTED_WIRE_X[2]) / 2
    assert wiring.z_at(first, slope_middle) == pytest.approx((_EXPECTED_WIRE_Z[1] + _EXPECTED_WIRE_Z[2]) / 2, abs=_TOLERANCE)


def test_fasteners() -> None:
    """Twelve vertical and four horizontal M2 fasteners: screw, insert, hole and head dimensions."""
    all_fasteners = fasteners.fasteners()
    led = [item for item in all_fasteners if item.purpose == models.FastenerPurpose.LED_BOARD]
    drive = [item for item in all_fasteners if item.purpose == models.FastenerPurpose.DRIVER_BOARD]
    assert (len(led), len(drive)) == _EXPECTED_FASTENER_COUNTS
    for item in led:
        assert item.board is not None
        assert (item.insert.z_span.start, item.insert.z_span.end) == pytest.approx(_EXPECTED_LED_SCREW_Z[0], abs=_TOLERANCE)
        assert (item.shaft.z_span.start, item.shaft.z_span.end) == pytest.approx(_EXPECTED_LED_SCREW_Z[1], abs=_TOLERANCE)
        assert (item.head.z_span.start, item.head.z_span.end) == pytest.approx(_EXPECTED_LED_SCREW_Z[2], abs=_TOLERANCE)
        assert (item.insert.diameter, item.shaft.diameter, item.head.diameter) == pytest.approx(_EXPECTED_SEAT_DIAMETERS)
    for item in drive:
        assert item.board is None
        assert _span(item.insert.x_span) == pytest.approx(_EXPECTED_DRIVER_SCREW_X[0], abs=_TOLERANCE)
        assert _span(item.shaft.x_span) == pytest.approx(_EXPECTED_DRIVER_SCREW_X[1], abs=_TOLERANCE)
        assert _span(item.head.x_span) == pytest.approx(_EXPECTED_DRIVER_SCREW_X[2], abs=_TOLERANCE)
        assert item.hole.axis == models.Axis.ALONG_ROW and item.shaft.axis_span.length == pytest.approx(constants.SCREW_LENGTH)


def test_each_insert_hole_has_the_diameter_of_its_print_orientation() -> None:
    """In both trays, a hole along Z is printed vertical and a hole along X horizontal (no piece is printed turned out of
    those axes), and the installed insert has the diameter of its hole."""
    diameters = {
        models.Axis.VERTICAL: constants.INSERT_HOLE_DIAMETER_VERTICAL,
        models.Axis.ALONG_ROW: constants.INSERT_HOLE_DIAMETER_HORIZONTAL,
    }
    all_fasteners = [*fasteners.fasteners(), *fasteners.powerboost_fasteners(), *fasteners.controller_joint_fasteners()]
    assert {item.hole.axis for item in all_fasteners} == set(diameters)
    for item in all_fasteners:
        assert item.hole.diameter == diameters[item.hole.axis], item.purpose
        assert (item.insert.axis, item.insert.diameter) == (item.hole.axis, item.hole.diameter), item.purpose


# ---------------------------------------------------------------- cards


def test_card_reference_values() -> None:
    """Back card of slot 0, the pile of 10, the most upright and the flattest single card."""
    back = cards.card_placement(0, 0)
    assert (back.top_x, back.top_z) == pytest.approx(_EXPECTED_BACK_CARD_TOP, abs=_TOLERANCE)
    assert _close(cards.back_card_wall_clearance(), _EXPECTED_BACK_CARD_TOP[0])
    count = constants.PILE_CARD_COUNT
    assert (cards.stack_top_z(count), cards.stack_lid_clearance(count)) == pytest.approx(_EXPECTED_PILE, abs=_TOLERANCE)
    assert (cards.most_upright_lean(), cards.most_upright_card_top_z(), cards.most_upright_lid_clearance()) == pytest.approx(
        _EXPECTED_UPRIGHT, abs=_UPRIGHT_TOLERANCE
    )
    assert (cards.flattest_lean(), cards.flattest_card_top_x()) == pytest.approx(_EXPECTED_FLATTEST, abs=_TOLERANCE)
    assert cards.flattest_card_top_x() < 0
    assert cards.back_card_wall_clearance() > 0


def test_most_upright_card_touches_its_three_supports() -> None:
    """Placed by plain geometry from the lean alone, the card's back foot edge is on the divider behind, its front foot
    edge on the seat ramp and its front face on the top rear edge of the next divider."""
    lean = math.radians(cards.most_upright_lean())
    slope = math.radians(constants.LEAN_ANGLE)
    corner = numpy.array([profile.slot_floor_start_x(0), constants.CARD_SEAT_Z])
    up_divider = numpy.array([-math.sin(slope), math.cos(slope)])
    up_ramp = numpy.array([math.cos(slope), math.sin(slope)])
    card_normal = numpy.array([math.cos(lean), math.sin(lean)])
    # Back foot edge R = P + a * up_divider, front foot edge Q = P + b * up_ramp, and Q - R = thickness * card_normal.
    run_on_divider, run_on_ramp = numpy.linalg.solve(  # columns (-up_divider, up_ramp) give the unknowns (a, b)
        numpy.column_stack([-up_divider, up_ramp]), constants.CARD_THICKNESS * card_normal
    ).tolist()
    assert (run_on_divider, run_on_ramp) == pytest.approx(_EXPECTED_UPRIGHT_RUNS, abs=_UPRIGHT_TOLERANCE)
    front_foot = corner + run_on_ramp * up_ramp
    assert tuple((front_foot - corner).tolist()) == pytest.approx(_EXPECTED_UPRIGHT_FRONT_FOOT, abs=_UPRIGHT_TOLERANCE)
    edge = numpy.array([profile.divider_back_x(1, constants.WALL_TOP_Z), constants.WALL_TOP_Z])
    face_direction = numpy.array([-math.sin(lean), math.cos(lean)])
    offset = edge - front_foot
    assert abs(offset[0] * face_direction[1] - offset[1] * face_direction[0]) < _EDGE_CONTACT_TOLERANCE
    top_z = front_foot[1] + constants.CARD_HEIGHT * math.cos(lean)
    assert cards.most_upright_card_top_z() == pytest.approx(top_z, abs=_EXACT_TOLERANCE)


def test_a_small_lean_is_reported_not_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    """With a lean of 5 degrees nothing stops a card from standing upright: the lean is 0, no exception is raised and the
    layout has no pass/fail line for the lid clearance of the most upright card (only piles of ten cards have a limit)."""
    problems = _problems_after_edit(monkeypatch, "LEAN_ANGLE", _SMALL_LEAN_ANGLE)
    assert cards.most_upright_lean() == 0.0
    assert not any("most upright card" in problem for problem in problems), problems


def test_card_stack_on_the_ramp() -> None:
    """Card i has its back-bottom corner on the ramp, i card thicknesses from the back corner, at the slot lean."""
    for card_index in _RAMP_CARD_INDICES:
        card = cards.card_placement(_RAMP_CARD_SLOT, card_index)
        distance = card_index * constants.CARD_THICKNESS
        assert _close(card.back_bottom.x, profile.slots()[_RAMP_CARD_SLOT].floor.start + distance * profile.lean_cos())
        assert _close(card.back_bottom.z, constants.CARD_SEAT_Z + distance * profile.lean_sin())
    stack = cards.card_stack(_STACK_SLOT, _STACK_CARD_COUNT)
    assert len(stack) == _STACK_CARD_COUNT
    assert all(_close(card.lean, constants.LEAN_ANGLE) for card in stack)


def test_visible_length_of_the_front_card() -> None:
    """How much of the front card shows above a stack of 10 cards, from above and from 30 degrees in front."""
    for angle, expected in _EXPECTED_VISIBLE_LENGTHS:
        assert _close(cards.visible_length(_VISIBLE_STACK_COUNT, angle), expected)


def test_charlieplex_groups_are_distinct_ordered_pairs() -> None:
    """The 12 groups cover each ordered pair of L0..L3 once."""
    groups = board_layout.charlieplex_groups()
    pairs = {(group.anode_line, group.cathode_line) for group in groups}
    lines = {f"{constants.LINE_NET_PREFIX}{line}" for line in range(_ADDRESS_LINE_COUNT)}
    assert len(groups) == len(pairs) == constants.SLOTS_PER_BOARD
    assert {name for pair in pairs for name in pair} == lines


# ---------------------------------------------------------------- validation


def test_validate_passes() -> None:
    """The aggregate validator accepts the specified constants."""
    assert checks.all_problems() == []
    checks.validate()


# Each row is an edit of one constant in constants.py; the constants defined from it (CARD_SEAT_Z, LED_BOARD_LENGTH, ...)
# change with it, as they would in the file.
_BAD_CONSTANTS: tuple[tuple[str, object, str], ...] = (
    ("LED_CAVITY_LENGTH", 5.5, "tile ledge"),
    ("LED_CAVITY_HEIGHT", 2.5, "top below the light tile"),
    ("SLOT_PITCH", 8.0, "divider thickness"),
    ("INSERT_HOLE_DIAMETER_VERTICAL", 4.5, "wall between the insert hole"),
    ("INSERT_HOLE_DIAMETER_VERTICAL", 3.0, "(INSERT_HOLE_DIAMETER_VERTICAL) is 3.0000, which is not below"),
    ("INSERT_HOLE_DIAMETER_HORIZONTAL", 3.0, "(INSERT_HOLE_DIAMETER_HORIZONTAL) is 3.0000, which is not below"),
    ("INSERT_HOLE_DIAMETER_VERTICAL", 2.6, "pilot end of the insert (INSERT_HOLE_DIAMETER_VERTICAL) is 2.6000"),
    ("INSERT_HOLE_DIAMETER_HORIZONTAL", 2.6, "pilot end of the insert (INSERT_HOLE_DIAMETER_HORIZONTAL) is 2.6000"),
    ("LED_INSERT_HOLE_DEPTH", 3.5, "skin above the insert hole"),
    ("SCREW_HEAD_HEIGHT", 4.0, "clearance between a screw head"),
    ("DRIVER_COMPONENT_MARGIN", 0.3, "tallest driver board part and the tray's back end"),
    ("DRIVER_FRONT_HEIGHT_LIMIT", 6.5, "height limit of the driver board's parts"),
    ("DRIVER_STANDOFF", 0.8, "space behind the driver board"),
    ("DRIVER_CEILING_Z", 44.5, "top edge of the driver board and the compartment ceiling"),
    ("DRIVER_COMPARTMENT_HALF_WIDTH", 31.4, "driver board and the side walls"),
    ("DRIVER_BOARD_BOTTOM_Z", 5.8, "top edge of the driver board and the compartment ceiling"),
    ("FOOT_BLOCK_BOARD_CLEARANCE", 0.2, "driver board bottom edge and the foot block"),
    ("WIRE_WINDOW_HALF_WIDTH", 9.0, "wire window around driver pad"),
    ("DRIVER_LUG_HALF_SIZE", 2.0, "wall of the lug"),
    ("HOLLOW_ROOF_THICKNESS", 1.0, "roof of the hollow"),
    ("COMPARTMENT_WALL_THICKNESS", 1.0, "thickness of the compartment wall"),
    ("SEAM_LINK_LENGTH", 1.5, "overlap of a seam link"),
    ("LED_BOARD_END_INSET", 0.04, "gap between the two LED boards"),
    ("LED_BOARD_FIRST_SLOT_X", 5.5, "against its row slot"),
    ("JOINT_KEY_DEPTH", 1.0, "shoulder beside a joint key"),
    ("JOINT_KEY_DEPTH", 0.3, "depth of a joint key"),
    ("PRINTER_BUILD_VOLUME", (100.0, 256.0, 256.0), "length of tray_front_body"),
    ("LEAN_ANGLE", 40.0, "clearance of the back card of slot 0"),
    ("BOX_INNER_HEIGHT", 90.0, "lid clearance"),
    ("LED_BOARD_WIDTH", 62.0, "width of the LED board against the tray pocket"),
    ("MOUNT_HOLE_DIAMETER", 2.0, "clearance of the screw in the board mounting hole"),
    ("EDGE_PAD_LENGTH", 1.0, "overlap of a seam link beyond the length of a pad"),
    ("DRIVER_BOARD_BOTTOM_Z", 4.5, "wire window around driver pad"),
    ("DRIVER_CEILING_Z", 49.0, "plastic left above the compartment ceiling"),
    ("LED_SCREW_Y", 29.0, "distance of a mounting hole"),
    ("LED_SCREW_CELLS", (1, 6, 12), "mounting hole of LED board A"),
    ("CROSS_RAIL_WIDTH", 0.8, "board rail of the tray"),
    ("DRIVER_WIRE_DIAMETER", 6.5, "above the box floor"),
    ("DRIVER_WIRE_DIAMETER", 7.0, "top of the wire window"),
    ("WIRE_WINDOW_HALF_WIDTH", 9.4, "gap sides of the board rail"),
    ("BOARD_COMPARTMENT_END_CLEARANCE", 0.0, "clearance to the rail compartment ends"),
    ("CHAIN_HEADER_ROW_X", 57.5, "length of header pin inside the socket"),
    ("CHAIN_SOCKET_BODY_OFFSET", 2.1, "short of the pin header body in the header notch"),
    ("BOX_INNER_WIDTH", 470.0, "width of the seven trays touching"),
    ("CHAIN_NOTCH_TOP_Z", 35.8, "clearance above the header body in the driver compartment"),
    ("CHAIN_NOTCH_BOTTOM_Z", 20.3, "clearance below the socket body in its connector notch"),
    ("CHAIN_NOTCH_END_X", 6.95, "clearance between the socket body and the end of its connector notch"),
    ("CHAIN_NOTCH_ROOF_ANGLE", 40.0, "angle of the roof of a connector notch"),
    ("CHAIN_RELIEF_HALF_WIDTH", 1.2, "room beside a solder joint across the relief"),
    ("CHAIN_RELIEF_END_MARGIN", 1.2, "room beyond the end solder joints"),
    ("CHAIN_JOINT_LENGTH", 3.5, "length of a solder joint behind the board"),
    ("CHAIN_RELIEF_END_MARGIN", 4.0, "distance of the solder relief of the socket to a lug gusset"),
    ("CHAIN_CENTER_Y", 33.0, "distance of the socket body to the screw head"),
    ("CHAIN_HEADER_BODY_OFFSET", 3.5, "depth of the pin header body that lies on the board"),
    ("CHAIN_PIN_NETS", ("GND", "VBUS", "SDA", "SCL", "VBUS"), "does not name one net for each pin"),
    ("PRINTER_BUILD_VOLUME", (256.0, 256.0, 50.0), "height of tray_back_body"),
    ("CHAIN_PIN_NETS", ("GND", "VBUS", "SDA", "SCL", "GND", "VBUS"), "mirrored pin"),
    ("CHAIN_SUPPLY_NETS", ("GND", "VBUS", "VDD"), "is on no pin"),
    ("CHAIN_HEADER_PIN_LENGTH", 9.0, "closed end of the socket"),
)


@pytest.mark.parametrize(("name", "value", "expected"), _BAD_CONSTANTS)
def test_each_check_fails_when_its_constant_is_pushed_out_of_range(
    monkeypatch: pytest.MonkeyPatch, name: str, value: object, expected: str
) -> None:
    """Editing one constant out of range in ``constants.py`` makes ``all_problems`` name the violated invariant."""
    problems = _problems_after_edit(monkeypatch, name, value)
    assert any(expected in problem for problem in problems), (name, problems)
    with pytest.raises(ValueError, match=re.escape(expected)):
        checks.validate()


def test_net_names_of_the_charlieplex_lines() -> None:
    """Line k is L<k>; a pass-through net Pk carries on line Lk; any other name is refused."""
    assert [board_layout.line_net(line) for line in range(_ADDRESS_LINE_COUNT)] == ["L0", "L1", "L2", "L3"]
    assert [board_layout.own_line_of(pad.net) for pad in board_layout.edge_pads() if pad.edge == models.PadEdge.FRONT] == [
        "L0",
        "L1",
        "L2",
        "L3",
    ]
    with pytest.raises(ValueError, match="not a pass-through net"):
        board_layout.own_line_of("L1")


def test_pad_mating_checks_name_a_swapped_driver_pad(monkeypatch: pytest.MonkeyPatch) -> None:
    """Swapping two J4 pad nets, which no constant can do, is reported as a pad that meets the wrong net."""
    pads = driver.link_pads()
    swapped = [pads[1].model_copy(update={"net": pads[0].net}), pads[0].model_copy(update={"net": pads[1].net}), *pads[2:]]
    monkeypatch.setattr(driver, "link_pads", lambda: swapped)
    assert any("meets pad" in problem for problem in checks.all_problems())


def test_wire_checks_name_a_wire_at_the_wrong_y_or_above_the_board(monkeypatch: pytest.MonkeyPatch) -> None:
    """A wire shifted in Y, or a run height above the LED board's pad model, is reported."""
    wires = wiring.driver_wires()
    moved = [wires[0].model_copy(update={"row_y": wires[0].row_y + _PATCH_LENGTH}), *wires[1:]]
    monkeypatch.setattr(wiring, "driver_wires", lambda: moved)
    assert any("against the LED board pad of its net" in problem for problem in checks.all_problems())
    monkeypatch.undo()
    monkeypatch.setattr(wiring, "run_height", lambda: _RAISED_RUN_HEIGHT)
    assert any("below the pad model of LED board A" in problem for problem in checks.all_problems())


def test_rail_under_a_board_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    """The rails as specified keep clear of both boards in plan; a rail patched under board A is reported."""
    assert not any("in plan" in problem for problem in checks.all_problems())
    board_box = frames.led_board_box(models.LedBoardId.A)
    under_board = models.Box(
        x_span=models.Span(start=board_box.x_span.start + _PATCH_OFFSET, end=board_box.x_span.start + _PATCH_OFFSET + _PATCH_LENGTH),
        y_span=floor.symmetric_span(floor.inner_half_width()),
        z_span=rim.rim_z_span(),
    )
    solids = rim.rim_solids()
    monkeypatch.setattr(rim, "rim_solids", lambda: [*solids, under_board])
    problems = checks.all_problems()
    assert any("lies under LED board A in plan" in problem for problem in problems), problems


def test_rail_in_the_path_of_the_driver_board_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    """The foot blocks clear the driver board's bottom edge; a rail as tall as the floor of the tray across its path is reported."""
    assert not any("under its path" in problem for problem in checks.all_problems())
    board_box = frames.driver_board_box()
    across_path = models.Box(
        x_span=models.Span(start=constants.TRAY_START_X, end=constants.TRAY_START_X + _PATCH_LENGTH),
        y_span=floor.symmetric_span(board_box.y_span.end),
        z_span=rim.rim_z_span(),
    )
    solids = rim.rim_solids()
    monkeypatch.setattr(rim, "rim_solids", lambda: [*solids, across_path])
    problems = checks.all_problems()
    assert any("rail under its path" in problem for problem in problems), problems


def test_wire_inside_a_foot_block_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    """The foot blocks keep their margin to the wires; blocks whose inner face lies at |Y| 8.0 reach over the outer wires."""
    assert not any("rail or foot block" in problem for problem in checks.all_problems())
    original = rim.foot_blocks()[0]
    moved = original.model_copy(update={"y_span": models.Span(start=_WIDE_FOOT_BLOCK_INNER_Y, end=original.y_span.end)})
    monkeypatch.setattr(rim, "foot_blocks", lambda: [moved, moved.mirrored_y()])
    problems = checks.all_problems()
    assert any("rail or foot block" in problem and "WIRE_WINDOW_HALF_WIDTH" in problem for problem in problems), problems
