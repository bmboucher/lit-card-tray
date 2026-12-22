"""
The input of the router for the test jig: the router request built from the placement, the nets, the net classes and
the keep-outs. The stored routes depend on exactly this (``routes.input_hash`` hashes the request).
"""

import math

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import geometry
from lit_card_tray.pcb import catalog, models, mounting
from lit_card_tray.pcb.router import models as router_models
from lit_card_tray.pcb.router import pads as router_pads
from lit_card_tray.pcb.test_jig import board, design, placement, rules

_FIRST_NETS: tuple[str, ...] = ("+5V_IN", "+5V", "V_SW", "DUT_VBUS")
"""The wide supply nets have priority 2: they are routed after the 3.3 V rails and before every other net (a higher
priority routes first)."""

_FIRST_NET_PRIORITY: int = 2
_RAIL_PRIORITY: int = 3
"""The 3.3 V rails have priority 3: they reach every IC of the board from the Pico, so they are routed first."""
_POUR_HALO: float = 1.1
"""Width of the ring around a ground pad that other nets' tracks and vias leave free on the back layer, so that the
thermal spokes of the pad reach the pour."""
_HALO_CORNERS: int = 16
_DUPLICATE_SUFFIX: str = "#"
"""Added to the name of the second and later pads of a footprint that share a pad name, in the router request only: KiCad
wants copper between such pads, so the router connects each of them."""
_ALL_COPPER: list[models.Layer] = [models.Layer.FRONT_COPPER, models.Layer.BACK_COPPER]


def router_request() -> router_models.RouterRequest:
    """The router request for the placed jig board."""
    descriptions = catalog.load_catalog(design.BOARD_NAME)
    specs = {part.reference: part for part in design.parts()}
    net_of_pin = design.net_of_pin()
    router_pad_list: list[router_models.RouterPad] = []
    for item in placement.placements():
        pad_nets = [
            models.PadNet(pad=pin.split(".", 1)[1], net=net)
            for pin, net in net_of_pin.items()
            if pin.split(".", 1)[0] == item.reference
        ]
        router_pad_list += router_pads.router_pads(
            descriptions.find(f"{constants.PCB_LIBRARY_NAME}:{specs[item.reference].footprint}"),
            item.reference,
            base_models.BoardPoint(x=item.x, y=item.y),
            item.rotation,
            item.side,
            pad_nets,
        )
    router_pad_list = _unique_names(router_pad_list)
    pour = board.pour_outline()
    return router_models.RouterRequest(
        board=models.BoundingBox(
            min_x=0.0, min_y=0.0, max_x=constants.TEST_JIG_BOARD_WIDTH, max_y=constants.TEST_JIG_BOARD_HEIGHT
        ),
        edge_clearance=constants.MIN_COPPER_TO_EDGE,
        pads=router_pad_list,
        nets=[_net(name) for name in design.nets()],
        plane_area=models.BoundingBox(min_x=pour[0].x, min_y=pour[0].y, max_x=pour[2].x, max_y=pour[2].y),
        plane_clearance=constants.TEST_JIG_POUR_CLEARANCE,
        plane_min_width=constants.TEST_JIG_POUR_MIN_WIDTH,
        plane_thermal_gap=constants.TEST_JIG_POUR_THERMAL_GAP,
        keepouts=[*_hole_keepouts(), _antenna_keepout(), *_ground_corridors(), *_pour_halos(router_pad_list)],
        via_drill=constants.VIA_DRILL,
        via_diameter=constants.VIA_DIAMETER,
    )


###### PRIVATE ######


def _net(name: str) -> router_models.RouterNet:
    return router_models.RouterNet(
        name=name,
        track_width=rules.track_width(name),
        clearance=constants.TEST_JIG_CLEARANCE,
        kind=router_models.NetKind.PLANE if name == board.GROUND_NET else router_models.NetKind.ROUTED,
        priority=_priority(name),
        back_penalty=name not in design.POWER_NETS,
        back_weight=1,
    )


def _priority(name: str) -> int:
    """Routing priority (a higher one routes first): the 3.3 V rails 3, the wide supply nets 2, every other net 0."""
    if name in _FIRST_NETS:
        return _FIRST_NET_PRIORITY
    if name in design.RAIL_3V3_NETS:
        return _RAIL_PRIORITY
    return 0


def _hole_keepouts() -> list[router_models.Keepout]:
    """Round keep-outs around the mounting holes: the screw head on the back layer, the hole clearance on the front."""
    keepouts: list[router_models.Keepout] = []
    for hole in geometry.mounting_holes():
        for face in mounting.FACES:
            outline = mounting.keepout_outline(hole.center, hole.keepout_radius(face.side))
            keepouts.append(router_models.Keepout(outline=outline, layers=[face.layer]))
    return keepouts


def _unique_names(pad_list: list[router_models.RouterPad]) -> list[router_models.RouterPad]:
    """Rename the repeated pad names of a footprint so that every pad is its own terminal."""
    seen: dict[tuple[str, str], int] = {}
    result: list[router_models.RouterPad] = []
    for pad in pad_list:
        key = (pad.reference, pad.name)
        count = seen.get(key, 0)
        seen[key] = count + 1
        result.append(pad if count == 0 else pad.model_copy(update={"name": f"{pad.name}{_DUPLICATE_SUFFIX}{count}"}))
    return result


def _ground_corridors() -> list[router_models.Keepout]:
    """Back-layer strips that only the ground net may cross, so the pour stays connected across the signal tracks."""
    corridors: list[router_models.Keepout] = []
    for min_x, min_y, max_x, max_y in constants.TEST_JIG_GROUND_CORRIDORS:
        outline = [
            base_models.BoardPoint(x=min_x, y=min_y),
            base_models.BoardPoint(x=max_x, y=min_y),
            base_models.BoardPoint(x=max_x, y=max_y),
            base_models.BoardPoint(x=min_x, y=max_y),
        ]
        corridors.append(router_models.Keepout(outline=outline, layers=[models.Layer.BACK_COPPER], exempt_nets=[board.GROUND_NET]))
    return corridors


def _pour_halos(pad_list: list[router_models.RouterPad]) -> list[router_models.Keepout]:
    """Keep-outs of other nets around the through-hole ground pads, on the back layer where the pour is."""
    halos: list[router_models.Keepout] = []
    for pad in pad_list:
        if pad.net != board.GROUND_NET or pad.drill is None:
            continue
        radius = _POUR_HALO + max(math.hypot(point.x - pad.connection.x, point.y - pad.connection.y) for point in pad.copper)
        outline = [
            base_models.BoardPoint(
                x=pad.connection.x + radius * math.cos(2 * math.pi * corner / _HALO_CORNERS),
                y=pad.connection.y + radius * math.sin(2 * math.pi * corner / _HALO_CORNERS),
            )
            for corner in range(_HALO_CORNERS)
        ]
        halos.append(router_models.Keepout(outline=outline, layers=[models.Layer.BACK_COPPER], exempt_nets=[board.GROUND_NET]))
    return halos


def _antenna_keepout() -> router_models.Keepout:
    region = board.antenna_region()
    outline = [
        base_models.BoardPoint(x=region.min_x, y=region.min_y),
        base_models.BoardPoint(x=region.max_x, y=region.min_y),
        base_models.BoardPoint(x=region.max_x, y=region.max_y),
        base_models.BoardPoint(x=region.min_x, y=region.max_y),
    ]
    return router_models.Keepout(outline=outline, layers=_ALL_COPPER)
