"""Tests of the DC resistance of board copper, on synthetic geometry with known answers."""

import math
import typing

import pytest
import shapely
import shapely.geometry
import shapely.geometry.base

from lit_card_tray.pcb import models, resistance

FRONT = models.Layer.FRONT_COPPER
BACK = models.Layer.BACK_COPPER
STRIP_LENGTH = 20.0
STRIP_WIDTH = 1.0
PAD_SIZE = 1.0
VIA_TOLERANCE = 0.01
"""The barrel is shared over the cells under the via disc, so no current crowds into one cell; the measured error is
-0.2 percent at 0.1 mm and -0.3 percent at 0.05 mm."""
VIA_DIAMETER = 0.6
NARROW_TRACK_WIDTH = 0.25
"""Width of the VINT and VCP supply tracks of the driver board."""
NARROW_TRACK_LENGTH = 20.0
NARROW_TRACK_ANGLES = (0.0, 45.0, 90.0)
"""Directions of the test tracks in degrees: along an axis, and diagonal, the worst case of the grid."""
NARROW_TRACK_SHIFTS = (0.0, 0.01, 0.025, 0.04, 0.05, 0.065, 0.08, 0.095)
"""Offsets in mm of the track from the grid, in y and (scaled) in x, to run through the alignments of the track and the cells."""
NARROW_TRACK_SHIFT_X_RATIO = 0.37
"""The x shift is this fraction of the y shift, so that the track does not stay in step with the grid."""
NARROW_TRACK_ORIGIN = 5.0
STRIP_TOLERANCE = 0.02
"""Relative error allowed on a strip: the fixed cells of a pad end at cell centres, which shifts the length by up to
one cell, 0.1 mm of 18 mm at the default grid."""


def _strip(x_low: float, x_high: float, y_low: float = 0.0, width: float = STRIP_WIDTH) -> shapely.geometry.base.BaseGeometry:
    return shapely.geometry.box(x_low, y_low, x_high, y_low + width)


def _terminal(name: str, shape: shapely.geometry.base.BaseGeometry, *layers: models.Layer) -> models.Terminal:
    return models.Terminal(name=name, layers=frozenset(layers), shape=shape)


def _strip_net(extra: typing.Mapping[models.Layer, shapely.geometry.base.BaseGeometry] | None = None) -> models.NetCopper:
    """A strip on the front layer with a square pad at each end, and optionally more copper."""
    left = _strip(0, PAD_SIZE)
    right = _strip(STRIP_LENGTH - PAD_SIZE, STRIP_LENGTH)
    front = shapely.union_all([_strip(0, STRIP_LENGTH), *([extra[FRONT]] if extra and FRONT in extra else [])])
    return models.NetCopper(
        layers={FRONT: front, BACK: shapely.geometry.Polygon()},
        barrels=[],
        terminals={"A.1": _terminal("A.1", left, FRONT), "B.1": _terminal("B.1", right, FRONT)},
    )


def _strip_expected() -> float:
    return resistance.SHEET_RESISTANCE_OHM * (STRIP_LENGTH - 2 * PAD_SIZE) / STRIP_WIDTH


def _narrow_track_error(angle: float, shift: float) -> float:
    """Relative error of the measured resistance of a 0.25 mm track of 20 mm length at an angle on the grid, against sheet
    resistance times length over width. The terminals are discs of the track's width on its end points."""
    direction = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
    start = (NARROW_TRACK_ORIGIN + shift * NARROW_TRACK_SHIFT_X_RATIO, NARROW_TRACK_ORIGIN + shift)
    end = (start[0] + NARROW_TRACK_LENGTH * direction[0], start[1] + NARROW_TRACK_LENGTH * direction[1])
    track = shapely.geometry.LineString([start, end]).buffer(NARROW_TRACK_WIDTH / 2)
    start_disc = shapely.geometry.Point(start).buffer(NARROW_TRACK_WIDTH / 2)
    end_disc = shapely.geometry.Point(end).buffer(NARROW_TRACK_WIDTH / 2)
    net = models.NetCopper(
        layers={FRONT: track, BACK: shapely.geometry.Polygon()},
        barrels=[],
        terminals={"A.1": _terminal("A.1", start_disc, FRONT), "B.1": _terminal("B.1", end_disc, FRONT)},
    )
    expected = resistance.SHEET_RESISTANCE_OHM * NARROW_TRACK_LENGTH / NARROW_TRACK_WIDTH
    return resistance.path_resistance(net, ["A.1"], ["B.1"]) / expected - 1.0


@pytest.mark.parametrize("angle", NARROW_TRACK_ANGLES)
def test_a_narrow_track_error_stays_in_the_documented_band(angle: float) -> None:
    """The known bias of the grid on a 0.25 mm track, at any alignment with the cells: within
    ``NARROW_TRACK_ERROR_LOW`` to ``NARROW_TRACK_ERROR_HIGH`` (-20 to +80 percent). Measured: a track along an axis -17 to +25
    percent, one at 45 degrees +17 to +76 percent, so the band is not much wider than the bias."""
    errors = [_narrow_track_error(angle, shift) for shift in NARROW_TRACK_SHIFTS]
    assert min(errors) >= resistance.NARROW_TRACK_ERROR_LOW
    assert max(errors) <= resistance.NARROW_TRACK_ERROR_HIGH


def test_a_narrow_track_error_band_is_narrow_enough_to_mean_something() -> None:
    """Non-vacuity: the band is reached, so a track at 45 degrees reads at least 10 percent high at some alignment and a
    straight one at least 10 percent low or high; the bias is real and not hidden by a wide band."""
    diagonal = [_narrow_track_error(45.0, shift) for shift in NARROW_TRACK_SHIFTS]
    straight = [_narrow_track_error(0.0, shift) for shift in NARROW_TRACK_SHIFTS]
    assert max(diagonal) > 0.10
    assert max(abs(error) for error in straight) > 0.10


def test_sheet_resistance_value() -> None:
    assert resistance.SHEET_RESISTANCE_OHM == pytest.approx(0.491e-3, rel=0.001)


@pytest.mark.parametrize("grid", [0.1, 0.05])
def test_straight_strip(grid: float) -> None:
    measured = resistance.path_resistance(_strip_net(), ["A.1"], ["B.1"], grid)
    assert measured == pytest.approx(_strip_expected(), rel=STRIP_TOLERANCE)


def test_two_parallel_strips_halve_the_resistance() -> None:
    left = _strip(0, PAD_SIZE, 0, 3.0)
    right = _strip(STRIP_LENGTH - PAD_SIZE, STRIP_LENGTH, 0, 3.0)
    front = shapely.union_all([_strip(0, STRIP_LENGTH, 0.0), _strip(0, STRIP_LENGTH, 2.0), left, right])
    net = models.NetCopper(
        layers={FRONT: front},
        barrels=[],
        terminals={"A.1": _terminal("A.1", left, FRONT), "B.1": _terminal("B.1", right, FRONT)},
    )
    measured = resistance.path_resistance(net, ["A.1"], ["B.1"])
    assert measured == pytest.approx(_strip_expected() / 2, rel=STRIP_TOLERANCE)


def test_strips_on_both_layers_joined_by_a_via() -> None:
    via_x = STRIP_LENGTH / 2
    drill = 0.3
    front = _strip(0, via_x + 0.5)
    back = _strip(via_x - 0.5, STRIP_LENGTH)
    barrel = resistance.barrel_resistance(drill, 1.6)
    net = models.NetCopper(
        layers={FRONT: front, BACK: back},
        barrels=[models.Barrel(x=via_x, y=0.5, resistance=barrel, shape=shapely.geometry.Point(via_x, 0.5).buffer(VIA_DIAMETER / 2))],
        terminals={
            "A.1": _terminal("A.1", _strip(0, PAD_SIZE), FRONT),
            "B.1": _terminal("B.1", _strip(STRIP_LENGTH - PAD_SIZE, STRIP_LENGTH), BACK),
        },
    )
    expected = resistance.SHEET_RESISTANCE_OHM * (2 * (via_x - PAD_SIZE)) / STRIP_WIDTH + barrel
    assert barrel > 0.1 * expected
    assert resistance.path_resistance(net, ["A.1"], ["B.1"]) == pytest.approx(expected, rel=VIA_TOLERANCE)


def test_barrel_resistance_value() -> None:
    assert resistance.barrel_resistance(0.3, 1.6) == pytest.approx(1.46e-3, rel=0.01)


def test_separate_copper_is_infinite() -> None:
    left = _strip(0, 5)
    right = _strip(10, 15)
    net = models.NetCopper(
        layers={FRONT: shapely.union_all([left, right])},
        barrels=[],
        terminals={"A.1": _terminal("A.1", _strip(0, 1), FRONT), "B.1": _terminal("B.1", _strip(14, 15), FRONT)},
    )
    assert resistance.path_resistance(net, ["A.1"], ["B.1"]) == math.inf


def test_layers_without_a_barrel_are_infinite() -> None:
    net = models.NetCopper(
        layers={FRONT: _strip(0, 5), BACK: _strip(0, 5)},
        barrels=[],
        terminals={"A.1": _terminal("A.1", _strip(0, 1), FRONT), "B.1": _terminal("B.1", _strip(4, 5), BACK)},
    )
    assert resistance.path_resistance(net, ["A.1"], ["B.1"]) == math.inf


def test_isolated_copper_changes_nothing() -> None:
    island = {FRONT: shapely.geometry.box(5.0, 5.0, 9.0, 8.0)}
    plain = resistance.path_resistance(_strip_net(), ["A.1"], ["B.1"])
    with_island = resistance.path_resistance(_strip_net(island), ["A.1"], ["B.1"])
    assert with_island == pytest.approx(plain, rel=1e-9)


def test_grid_is_reusable_for_several_paths() -> None:
    net = _strip_net()
    grid = resistance.NetGrid(net)
    forward = grid.resistance(["A.1"], ["B.1"])
    assert grid.resistance(["B.1"], ["A.1"]) == pytest.approx(forward, rel=1e-9)
    assert forward == pytest.approx(_strip_expected(), rel=STRIP_TOLERANCE)


def test_terminals_sharing_cells_are_a_short() -> None:
    net = _strip_net()
    assert resistance.NetGrid(net).resistance(["A.1"], ["A.1"]) == 0.0


def test_unknown_terminal_raises() -> None:
    with pytest.raises(KeyError):
        resistance.path_resistance(_strip_net(), ["A.1"], ["nope"])
