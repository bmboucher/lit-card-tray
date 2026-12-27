"""
The test points of the controller board: pads on the back at the places of the driver board's test points, so that the
pogo pins of the driver board's test jig land on them. The place of each comes from the driver board's table by number;
this table gives the net and the back silkscreen name. A pogo position the controller board has no signal for has no
pad: the pin presses on solder mask there, and ``bare_places`` lists those positions.
"""

from lit_card_tray.pcb.controller_board import models as controller_models
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.driver_board import testpoints as driver_testpoints

GROUND_NET: str = "GND"
"""The ground net."""


def _signal(net: str, label: str, style: driver_models.LabelStyle) -> controller_models.TestSignal:
    return controller_models.TestSignal(net=net, label=label, label_style=style)


_LEFT, _RIGHT = driver_models.LabelStyle.LEFT, driver_models.LabelStyle.RIGHT
_ROTATED, _ABOVE = driver_models.LabelStyle.BELOW_ROTATED, driver_models.LabelStyle.ABOVE_HORIZONTAL

SIGNALS: dict[int, controller_models.TestSignal] = {
    1: _signal("USB_SENSE", "USB", _LEFT),
    2: _signal("DBG_TX", "TX", _LEFT),
    3: _signal("+5V", "VIN", _RIGHT),
    4: _signal(GROUND_NET, "GND", _RIGHT),
    5: _signal("SDA", "SDA", _RIGHT),
    6: _signal("SCL", "SCL", _RIGHT),
    7: _signal("STATUS", "STATUS", _ROTATED),
    8: _signal("SW_EN", "SW_EN", _ABOVE),
    9: _signal("BTN1_RAW", "B1", _ABOVE),
    10: _signal("VBUS", "VOUT", _ABOVE),
    15: _signal("VIN_LDO", "VLDO", _ROTATED),
    18: _signal("LIGHT_RAW", "LDR", _ROTATED),
}
"""Number of each test point of the controller board, with its net and name."""


def test_points() -> list[driver_models.TestPoint]:
    """Every test point in reference order, at the place of the driver board's test point of the same number."""
    points: list[driver_models.TestPoint] = []
    for number, place in enumerate(driver_testpoints.test_points(), start=1):
        signal = SIGNALS.get(number)
        if signal is None:
            continue
        points.append(
            driver_models.TestPoint(
                reference=place.reference,
                net=signal.net,
                label=signal.label,
                label_style=signal.label_style,
                x=place.x,
                y=place.y,
            )
        )
    return points


def bare_places() -> list[driver_models.TestPoint]:
    """The driver board's test points whose places hold no pad here, although a pogo pin of the jig presses there."""
    return [
        place for number, place in enumerate(driver_testpoints.test_points(), start=1) if number not in SIGNALS
    ]
