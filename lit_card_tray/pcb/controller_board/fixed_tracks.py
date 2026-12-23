"""
Fixed front-layer tracks of the controller board, laid before the router runs: each decoupling capacitor of the
microcontroller (``design.MCU_DECOUPLING``) is joined to the U1 supply and ground pins it serves by a short track that
leaves the pin straight outward and then turns once at 45 degrees into the capacitor pad. The router keeps this copper
and routes every other net around it.
"""

import math

from lit_card_tray import models as base_models
from lit_card_tray.pcb import models, transforms
from lit_card_tray.pcb.controller_board import design, rules
from lit_card_tray.pcb.router import models as router_models


def fixed_tracks(pad_list: list[router_models.RouterPad]) -> list[models.TrackSpec]:
    """The fixed tracks of the decoupling capacitors of U1: for each row of ``design.MCU_DECOUPLING`` one path from the
    supply pin to pad 1 of the capacitor and one from the ground pin to its pad 2."""
    pads = {(pad.reference, pad.name): pad for pad in pad_list}
    tracks: list[models.TrackSpec] = []
    for capacitor, supply_pin, ground_pin in design.MCU_DECOUPLING:
        for pin, pad_name in ((supply_pin, "1"), (ground_pin, "2")):
            pin_pad = pads[(design.MCU_REFERENCE, pin)]
            capacitor_pad = pads[(capacitor, pad_name)]
            if pin_pad.net is None or pin_pad.net != capacitor_pad.net:
                raise ValueError(f"{design.MCU_REFERENCE}.{pin} and {capacitor}.{pad_name} are not on one net")
            corner_points = _path(pin_pad.connection, capacitor_pad.connection, _outward(pin_pad, pad_list))
            tracks += _segments(pin_pad.net, corner_points)
    return tracks


###### PRIVATE ######


def _outward(pin_pad: router_models.RouterPad, pad_list: list[router_models.RouterPad]) -> tuple[float, float]:
    """The unit vector along the long axis of a pin pad that points away from the centre of U1."""
    mcu_pads = [pad for pad in pad_list if pad.reference == design.MCU_REFERENCE]
    centre_x = sum(pad.connection.x for pad in mcu_pads) / len(mcu_pads)
    centre_y = sum(pad.connection.y for pad in mcu_pads) / len(mcu_pads)
    xs = [point.x for point in pin_pad.copper]
    ys = [point.y for point in pin_pad.copper]
    if max(xs) - min(xs) >= max(ys) - min(ys):
        return (math.copysign(1.0, pin_pad.connection.x - centre_x), 0.0)
    return (0.0, math.copysign(1.0, pin_pad.connection.y - centre_y))


def _path(
    pin: base_models.BoardPoint, target: base_models.BoardPoint, outward: tuple[float, float]
) -> list[base_models.BoardPoint]:
    """Corner points of the path from the pin straight outward, then one 45-degree segment to the target."""
    along = (target.x - pin.x) * outward[0] + (target.y - pin.y) * outward[1]
    across = (target.x - pin.x) * -outward[1] + (target.y - pin.y) * outward[0]
    if along < abs(across):
        raise ValueError(f"no 45-degree path from ({pin.x}, {pin.y}) to ({target.x}, {target.y})")
    straight = along - abs(across)
    corner = transforms.rounded_point(pin.x + straight * outward[0], pin.y + straight * outward[1])
    return [transforms.rounded_point(pin.x, pin.y), corner, transforms.rounded_point(target.x, target.y)]


def _segments(net: str, points: list[base_models.BoardPoint]) -> list[models.TrackSpec]:
    """Tracks along consecutive points, skipping zero-length segments."""
    return [
        models.TrackSpec(net=net, layer=models.Layer.FRONT_COPPER, start=start, end=end, width=rules.track_width(net))
        for start, end in zip(points, points[1:])
        if (start.x, start.y) != (end.x, end.y)
    ]
