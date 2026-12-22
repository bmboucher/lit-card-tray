"""
The input of the router for the driver board: the router request built from the placement, the nets, the net classes
and the keep-outs. The stored routes depend on exactly this (``routes.input_hash`` hashes the request).
"""

import math

import shapely.geometry

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import catalog, models, mounting
from lit_card_tray.pcb.driver_board import board, design, fixed_tracks, placement, rules, silkscreen
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.router import models as router_models
from lit_card_tray.pcb.router import pads as router_pads

_TRUNK_NETS: tuple[str, ...] = ("NSLEEP", "NFAULT")
"""Control lines shared by all four drivers; they run along the strip below the drivers."""

_FIRST_NET = "VM"
"""The motor supply has the most pads and reaches every driver; it is routed while the board is still open."""

_TRUNK_PRIORITY: int = 2
"""Routing priority of the shared control lines."""

_FIRST_NET_PRIORITY: int = 1
"""Routing priority of the motor supply; every other net has priority 0."""

_TRUNK_BACK_WEIGHT = 6
"""The trunks stay on the front layer; a long back-layer run would wall off the outputs from the link pads."""

_POUR_HALO = 0.7
"""Width of the ring around a through-hole pad of a pour net that other nets' tracks and vias leave free on the pour's
layer, so that the thermal spokes of the pad reach the pour."""

_HALO_CORNERS = 16
"""Corners of the polygon that approximates a halo."""

_CORRIDOR_PAD: tuple[str, str] = (design.UPDI_HEADER_REFERENCE, "2")
"""The middle pad of the UPDI header (a ground pad between the UPDI and 3V3 pads)."""

_CORRIDOR_HALF_WIDTH: float = 0.8
"""Half width of the back-layer strip kept free of other nets' copper from ``_CORRIDOR_PAD`` to the top of the pour. The pad
sits between two pads of other nets, so tracks on both sides of it can close the pour around it into a piece that no other
copper joins; KiCad then reports the thermal relief of the pad as starved. The strip leaves a clear path from the pad up to
the top edge of the pour, where the pour is open. It is wide enough for a strip of pour, but it does not prove the pour is
joined: the KiCad DRC is the check that the thermal relief is complete."""

_SPOKE_KEEPOUTS = 2
"""Thermal spokes of a pad of a pour net that are kept free: the least number KiCad accepts."""

_SPOKE_DIRECTIONS: tuple[tuple[int, int], ...] = ((1, 0), (-1, 0), (0, 1), (0, -1))
_DIAGONAL = math.sqrt(0.5)
_ROUND_SPOKE_DIRECTIONS: tuple[tuple[float, float], ...] = tuple(
    (x_sign * _DIAGONAL, y_sign * _DIAGONAL) for x_sign in (1, -1) for y_sign in (1, -1)
)
"""KiCad turns the spokes of a round pad by 45 degrees."""

_ROUND_PAD_FILL = 0.85
"""A pad outline as wide as it is tall that fills less than this share of its bounding box is a circle (a circle fills
0.785 of it, a rounded rectangle more than 0.9)."""

_ROUND_PAD_ASPECT_TOLERANCE = 0.01

_LARGEST_SPOKED_PAD = 3.0
"""Pads longer than this (exposed pads) have room for their spokes without help."""

_NAME_CHARACTER_WIDTH = 1.1
_NAME_HEIGHT = 1.7
"""Width per character and height of the box of a pin-name text of J1 and J2, with the margin the silkscreen checks use."""

_ALL_COPPER: list[models.Layer] = [models.Layer.FRONT_COPPER, models.Layer.BACK_COPPER]


def router_request() -> router_models.RouterRequest:
    """The router request for the placed driver board."""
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
    pour = board.back_pour_outline()
    return router_models.RouterRequest(
        board=models.BoundingBox(min_x=0.0, min_y=0.0, max_x=constants.DRIVER_BOARD_WIDTH, max_y=constants.DRIVER_BOARD_HEIGHT),
        edge_clearance=constants.MIN_COPPER_TO_EDGE,
        pads=router_pad_list,
        nets=[_net(name) for name in design.nets()],
        plane_area=models.BoundingBox(min_x=pour[0].x, min_y=pour[0].y, max_x=pour[2].x, max_y=pour[2].y),
        pour_areas={layer: _bounds(board.pour_outline(layer)) for layer in rules.POUR_NETS},
        plane_travel_cost=rules.PLANE_TRAVEL_COST,
        plane_clearance=constants.DRIVER_POUR_CLEARANCE,
        plane_min_width=constants.DRIVER_POUR_MIN_WIDTH,
        plane_thermal_gap=constants.DRIVER_POUR_THERMAL_GAP,
        pour_goal_margin=rules.POUR_GOAL_MARGIN,
        keepouts=[
            *_keepouts(),
            *_pin_name_keepouts(),
            *_part_label_keepouts(),
            *_pour_halos(router_pad_list),
            *_thermal_spokes(router_pad_list),
            *_pad_corridors(router_pad_list),
        ],
        via_drill=constants.VIA_DRILL,
        via_diameter=constants.VIA_DIAMETER,
        kept_tracks=fixed_tracks.fixed_tracks(router_pad_list),
    )



###### PRIVATE ######


def _bounds(outline: list[base_models.BoardPoint]) -> models.BoundingBox:
    xs = [point.x for point in outline]
    ys = [point.y for point in outline]
    return models.BoundingBox(min_x=min(xs), min_y=min(ys), max_x=max(xs), max_y=max(ys))


def _net(name: str) -> router_models.RouterNet:
    return router_models.RouterNet(
        name=name,
        track_width=rules.track_width(name),
        clearance=constants.DRIVER_BOARD_CLEARANCE,
        kind=router_models.NetKind.ROUTED if rules.pour_layer_of(name) is None else router_models.NetKind.PLANE,
        pour_layer=rules.pour_layer_of(name),
        priority=_priority(name),
        back_penalty=name not in design.POWER_NETS,
        back_weight=_TRUNK_BACK_WEIGHT if name in _TRUNK_NETS else 1,
    )


def _priority(name: str) -> int:
    """Routing priority: the shared control lines first, then the motor supply."""
    if name in _TRUNK_NETS:
        return _TRUNK_PRIORITY
    if name == _FIRST_NET:
        return _FIRST_NET_PRIORITY
    return 0


def _pour_halos(pad_list: list[router_models.RouterPad]) -> list[router_models.Keepout]:
    """Keep-outs of other nets around the through-hole pads of each pour net, on the layer of its pour."""
    halos: list[router_models.Keepout] = []
    for pad in pad_list:
        layer = None if pad.net is None else rules.pour_layer_of(pad.net)
        if pad.net is None or layer is None or pad.drill is None:
            continue
        radius = _POUR_HALO + max(math.hypot(point.x - pad.connection.x, point.y - pad.connection.y) for point in pad.copper)
        outline = [
            base_models.BoardPoint(
                x=pad.connection.x + radius * math.cos(2 * math.pi * corner / _HALO_CORNERS),
                y=pad.connection.y + radius * math.sin(2 * math.pi * corner / _HALO_CORNERS),
            )
            for corner in range(_HALO_CORNERS)
        ]
        halos.append(router_models.Keepout(outline=outline, layers=[layer], exempt_nets=[pad.net]))
    return halos


def _pad_corridors(pad_list: list[router_models.RouterPad]) -> list[router_models.Keepout]:
    """The back-layer strip above the ground pad ``_CORRIDOR_PAD`` that other nets' tracks and vias leave free (a clear path
    up to the edge of the pour; whether the thermal relief is complete is for the DRC to say). Only a ground pour on the
    back gets it: on the front, parts stand above the pad."""
    if rules.POUR_NETS[models.Layer.BACK_COPPER] != rules.GROUND_NET:
        return []
    pad = next(item for item in pad_list if (item.reference, item.name) == _CORRIDOR_PAD)
    top = constants.DRIVER_BOARD_HEIGHT - constants.MIN_COPPER_TO_EDGE
    outline = _strip(pad.connection.x - _CORRIDOR_HALF_WIDTH, pad.connection.y, pad.connection.x + _CORRIDOR_HALF_WIDTH, top)
    return [
        router_models.Keepout(outline=outline, layers=[models.Layer.BACK_COPPER], exempt_nets=[rules.GROUND_NET])
    ]


def _strip(min_x: float, min_y: float, max_x: float, max_y: float) -> list[base_models.BoardPoint]:
    return [
        base_models.BoardPoint(x=min_x, y=min_y),
        base_models.BoardPoint(x=max_x, y=min_y),
        base_models.BoardPoint(x=max_x, y=max_y),
        base_models.BoardPoint(x=min_x, y=max_y),
    ]


def _pin_name_keepouts() -> list[router_models.Keepout]:
    """A box over each pin name of J1 and J2 where no via may lie (the text would print over the via's pad)."""
    keepouts: list[router_models.Keepout] = []
    for reference in ("J1", "J2"):
        for number, name in enumerate(silkscreen.CHAIN_PIN_NAMES, start=1):
            anchor = silkscreen.chain_name_anchor(reference, number)
            near, far = _name_extent(name, anchor)
            y_position = anchor.y
            keepouts.append(
                router_models.Keepout(
                    outline=_strip(min(near, far), y_position - _NAME_HEIGHT / 2, max(near, far), y_position + _NAME_HEIGHT / 2),
                    layers=[models.Layer.FRONT_COPPER],
                    no_tracks=False,
                )
            )
    return keepouts


def _name_extent(name: str, anchor: driver_models.NameAnchor) -> tuple[float, float]:
    """The two x ends of a printed pin name from its anchor and justification."""
    match anchor.justify:
        case models.Justify.LEFT:
            return anchor.x, anchor.x + len(name) * _NAME_CHARACTER_WIDTH
        case models.Justify.RIGHT:
            return anchor.x, anchor.x - len(name) * _NAME_CHARACTER_WIDTH
        case models.Justify.CENTER:
            return anchor.x - len(name) * _NAME_CHARACTER_WIDTH / 2, anchor.x + len(name) * _NAME_CHARACTER_WIDTH / 2


def _supply_strip_keepouts() -> list[router_models.Keepout]:
    """Front-layer boxes that forbid tracks and vias but allow the pour, in the strip between the row of pads of each chain
    connector and its edge strip, over the span of its six pins. The front 5 V pour passes through this strip and joins the
    pour pieces on either side of the connector; a track there would cut it."""
    half_pad = constants.CHAIN_PAD_SIZE / 2
    clearance = constants.DRIVER_POUR_CLEARANCE
    edge = constants.DRIVER_EDGE_KEEPOUT
    low_y = placement.chain_pin_y(constants.CHAIN_PIN_COUNT) - half_pad
    high_y = placement.chain_pin_y(1) + half_pad
    strips = (
        (constants.CHAIN_HEADER_ROW_X + half_pad + clearance, constants.DRIVER_BOARD_WIDTH - edge),
        (edge, constants.CHAIN_SOCKET_ROW_X - half_pad - clearance),
    )
    return [
        router_models.Keepout(outline=_strip(min_x, low_y, max_x, high_y), layers=[models.Layer.FRONT_COPPER], no_pour=False)
        for min_x, max_x in strips
    ]


def _part_label_keepouts() -> list[router_models.Keepout]:
    """A box over each part label of J1 and J2 where no via may lie."""
    keepouts: list[router_models.Keepout] = []
    for text in silkscreen.texts():
        if text.text not in (silkscreen.SOCKET_LABEL, silkscreen.HEADER_LABEL):
            continue
        direction = 1.0 if text.horizontal == models.Justify.LEFT else -1.0
        near = text.position.x
        far = near + direction * len(text.text) * _NAME_CHARACTER_WIDTH
        outline = _strip(min(near, far), text.position.y - _NAME_HEIGHT / 2, max(near, far), text.position.y + _NAME_HEIGHT / 2)
        keepouts.append(router_models.Keepout(outline=outline, layers=[models.Layer.FRONT_COPPER], no_tracks=False))
    return keepouts


def _thermal_spokes(pad_list: list[router_models.RouterPad]) -> list[router_models.Keepout]:
    """Keep-outs of other nets where pads of a pour net, on the pour's layer, reach the pour with their thermal
    spokes. Without them tracks may leave a pad a single spoke, which KiCad reports as a starved thermal. A pad at the
    edge of the pour has spokes on one side only, which the round halo of a through-hole pad does not reach past."""
    keepouts: list[router_models.Keepout] = []
    for pad in pad_list:
        layer = None if pad.net is None else rules.pour_layer_of(pad.net)
        if pad.net is None or layer is None or layer not in pad.layers:
            continue
        for outline in _clear_spokes(pad, layer, pad_list)[:_SPOKE_KEEPOUTS]:
            keepouts.append(router_models.Keepout(outline=outline, layers=[layer], exempt_nets=[pad.net]))
    return keepouts


def _clear_spokes(
    pad: router_models.RouterPad, layer: models.Layer, pad_list: list[router_models.RouterPad]
) -> list[list[base_models.BoardPoint]]:
    """The keep-out outlines of the spokes of a pad that no other pad or the pour's edge is in the way of, the
    one with the most room first."""
    copper_outline = shapely.geometry.Polygon([(point.x, point.y) for point in pad.copper])
    min_x, min_y, max_x, max_y = copper_outline.bounds
    if max(max_x - min_x, max_y - min_y) > _LARGEST_SPOKED_PAD:
        return []
    centre_x, centre_y = (min_x + max_x) / 2, (min_y + max_y) / 2
    others = [
        shapely.geometry.Polygon([(point.x, point.y) for point in other.copper])
        for other in pad_list
        if other.net != pad.net and layer in other.layers
    ]
    pour = board.pour_outline(layer)
    area = shapely.geometry.box(pour[0].x, pour[0].y, pour[2].x, pour[2].y)
    reach = constants.DRIVER_POUR_THERMAL_GAP + constants.DRIVER_POUR_MIN_WIDTH
    round_pad = (
        abs((max_x - min_x) - (max_y - min_y)) < _ROUND_PAD_ASPECT_TOLERANCE
        and copper_outline.area < _ROUND_PAD_FILL * (max_x - min_x) * (max_y - min_y)
    )
    found: list[tuple[float, int, list[base_models.BoardPoint]]] = []
    for number, (along_x, along_y) in enumerate(_ROUND_SPOKE_DIRECTIONS if round_pad else _SPOKE_DIRECTIONS):
        start = (max_x - min_x) / 2 if round_pad else abs(along_x) * (max_x - min_x) / 2 + abs(along_y) * (max_y - min_y) / 2
        spoke = _oriented_box(centre_x, centre_y, (along_x, along_y), start, start + reach, constants.DRIVER_POUR_SPOKE_WIDTH)
        room = min((spoke.distance(other) for other in others), default=math.inf)
        if room < constants.DRIVER_POUR_CLEARANCE or not area.contains(spoke):
            continue
        widened = _oriented_box(
            centre_x,
            centre_y,
            (along_x, along_y),
            start,
            start + reach + constants.DRIVER_POUR_CLEARANCE,
            constants.DRIVER_POUR_SPOKE_WIDTH + 2 * constants.DRIVER_POUR_CLEARANCE,
        )
        outline = [base_models.BoardPoint(x=x, y=y) for x, y in list(widened.exterior.coords)[:-1]]
        found.append((-room, number, outline))
    return [outline for _, _, outline in sorted(found, key=lambda entry: entry[:2])]


def _oriented_box(
    centre_x: float, centre_y: float, along: tuple[float, float], start: float, end: float, width: float
) -> shapely.geometry.Polygon:
    """A rectangle of ``width`` from ``start`` to ``end`` away from the centre in the direction ``along``."""
    along_x, along_y = along
    half = width / 2
    return shapely.geometry.Polygon(
        [
            (centre_x + along_x * distance - along_y * side, centre_y + along_y * distance + along_x * side)
            for distance, side in ((start, -half), (end, -half), (end, half), (start, half))
        ]
    )


def _hole_keepouts() -> list[router_models.Keepout]:
    """Round keep-outs around the mounting holes: the screw head on the front layer, the hole clearance on the back."""
    keepouts: list[router_models.Keepout] = []
    for hole in driver_layout.mount_holes():
        for face in mounting.FACES:
            outline = mounting.keepout_outline(hole.center, hole.keepout_radius(face.side))
            keepouts.append(router_models.Keepout(outline=outline, layers=[face.layer], no_pour=True))
    return keepouts


def _keepouts() -> list[router_models.Keepout]:
    width = constants.DRIVER_BOARD_WIDTH
    height = constants.DRIVER_BOARD_HEIGHT
    edge = constants.DRIVER_EDGE_KEEPOUT
    link = constants.DRIVER_LINK_KEEPOUT_HEIGHT
    link_nets = list(constants.BACK_END_PAD_NAMES)
    return [*_hole_keepouts(), *_supply_strip_keepouts(),
        router_models.Keepout(outline=_strip(0.0, 0.0, edge, height), layers=_ALL_COPPER),
        router_models.Keepout(outline=_strip(width - edge, 0.0, width, height), layers=_ALL_COPPER),
        router_models.Keepout(outline=_strip(0.0, 0.0, width, constants.DRIVER_LINK_TRACK_MIN_HEIGHT), layers=_ALL_COPPER, no_pour=False),
        router_models.Keepout(outline=_strip(0.0, 0.0, width, link), layers=_ALL_COPPER, no_tracks=False),
        router_models.Keepout(outline=_strip(0.0, 0.0, width, link), layers=_ALL_COPPER, no_vias=False, exempt_nets=link_nets),
    ]
