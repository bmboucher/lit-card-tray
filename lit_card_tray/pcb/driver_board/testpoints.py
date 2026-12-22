"""
The test points of the driver board, TP1 to TP29: the single table everything else derives from (the parts list, the
netlist, the placement, the silkscreen names, the checks and the jig table).

Positions are the centres of the pads on the back as seen from the front. TP14 to TP21 sit behind the drivers, one pair
(VINT, VCP) per driver, from the driver positions; TP22 to TP29 are the eight outputs, which the jig measures here because
the J4 holes may already hold wires.
"""

from lit_card_tray import constants
from lit_card_tray.pcb import transforms
from lit_card_tray.pcb.driver_board import models

REFERENCE_PREFIX: str = "TP"
"""Prefix of the reference of every test point."""

PAIR_Y: float = 12.6
"""y of the VINT and VCP test points: on the back directly behind each driver, clear of the pins."""

PAIR_OFFSET: float = 1.3
"""Distance of the VINT test point to the left and of the VCP test point to the right of the driver's x. The pair spacing
(2.6 mm) is wider than the 2.54 mm pitch because the courtyards of two test points are 2.55 mm square."""

OUTPUT_X: tuple[float, ...] = (10.9, 19.3, 22.8, 30.2, 34.7, 42.6, 48.2, 57.0)
"""x of the test points on the outputs L0 P0 L1 P1 L2 P2 L3 P3: each 2 to 3 mm beside the output pin of its driver."""

OUTPUT_Y: float = 9.2
"""y of the output test points: the lowest test pads of the board, clear of the J4 holes and wires along the bottom edge."""


def test_points() -> list[models.TestPoint]:
    """Every test point in reference order (TP1, TP2, ...)."""
    return [
        point.model_copy(update={"reference": f"{REFERENCE_PREFIX}{number}"})
        for number, point in enumerate([*_fixed_points(), *_driver_pairs(), *_output_points()], start=1)
    ]


###### PRIVATE ######


def _point(net: str, label: str | None, style: models.LabelStyle | None, x_position: float, y_position: float) -> models.TestPoint:
    """A test point whose reference ``test_points`` fills in."""
    return models.TestPoint(reference="", net=net, label=label, label_style=style, x=x_position, y=y_position)


def _fixed_points() -> list[models.TestPoint]:
    """The debug signals, supplies, bus lines and control lines (TP1 to TP13). TP10 (VM) is at x 31.05, 1.4 mm left of the first
    plan (32.45): with it there the router could not connect the NFAULT and GND nets between the two middle drivers."""
    left, right = models.LabelStyle.LEFT, models.LabelStyle.RIGHT
    rotated, above = models.LabelStyle.BELOW_ROTATED, models.LabelStyle.ABOVE_HORIZONTAL
    return [
        _point("PF3", "PF3", left, 56.5, 28.0),
        _point("PF4", "PF4", left, 56.5, 31.5),
        _point("VBUS", "5V", right, 12.6, 26.9),
        _point("GND", "GND", right, 12.6, 29.5),
        _point("SDA", "SDA", right, 12.6, 24.3),
        _point("SCL", "SCL", right, 12.6, 21.7),
        _point("STATUS", "STATUS", rotated, 44.6, 37.2),
        _point("NSLEEP", "NSLEEP", above, 21.05, 12.6),
        _point("NFAULT", "NFAULT", above, 45.4, 12.6),
        _point("VM", "VM", above, 31.05, 12.6),
        _point("ADDR0", None, None, 48.4, 22.0),
        _point("ADDR1", None, None, 48.4, 25.0),
        _point("ADDR2", None, None, 48.4, 28.0),
    ]


def _driver_pairs() -> list[models.TestPoint]:
    """VINT and VCP of each driver, drivers from left to right."""
    rotated = models.LabelStyle.BELOW_ROTATED
    points: list[models.TestPoint] = []
    for driver, driver_x in zip(constants.DRIVER_BOARD_DRIVER_REFERENCES, constants.DRIVER_BOARD_DRIVER_X, strict=True):
        points.append(_point(f"VINT_{driver}", "VINT", rotated, transforms.round_coordinate(driver_x - PAIR_OFFSET), PAIR_Y))
        points.append(_point(f"VCP_{driver}", "VCP", rotated, transforms.round_coordinate(driver_x + PAIR_OFFSET), PAIR_Y))
    return points


def _output_points() -> list[models.TestPoint]:
    """The eight outputs, named by their line, below their pads."""
    below = models.LabelStyle.BELOW_HORIZONTAL
    return [
        _point(net, net, below, x_position, OUTPUT_Y)
        for net, x_position in zip(constants.BACK_END_PAD_NAMES, OUTPUT_X, strict=True)
    ]
