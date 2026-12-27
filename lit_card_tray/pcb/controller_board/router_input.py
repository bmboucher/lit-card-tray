"""
The input of the router for the controller board: the router request built from the placement, the nets, the net classes
and the keep-outs. The stored routes depend on exactly this (``routes.input_hash`` hashes the request).

The keep-outs around pads of the pour nets (halos and thermal spokes) are those of the driver board's router input,
written for this board's pours.
"""

import math
import typing

import shapely.affinity
import shapely.geometry

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import catalog, models, mounting
from lit_card_tray.pcb.controller_board import board, design, fixed_tracks, placement, rules, silkscreen, testpoints
from lit_card_tray.pcb.router import geometry as router_geometry
from lit_card_tray.pcb.router import models as router_models
from lit_card_tray.pcb.router import pads as router_pads

_FIRST_NETS: tuple[str, ...] = ("+5V",)
"""The wide input net is routed first, while the board is still open."""

_FIRST_NET_PRIORITY: int = 1

_POUR_HALO: float = 0.7
"""Width of the ring around a through-hole pad of a pour net that other nets' tracks and vias leave free on the pour's
layer, so that the thermal spokes of the pad reach the pour."""

_HALO_CORNERS: int = 16
_SPOKE_KEEPOUTS: int = 2
"""Thermal spokes of a pad of a pour net that are kept free: the least number KiCad accepts."""

_SPOKE_DIRECTIONS: tuple[tuple[int, int], ...] = ((1, 0), (-1, 0), (0, 1), (0, -1))
_DIAGONAL: float = math.sqrt(0.5)
_ROUND_SPOKE_DIRECTIONS: tuple[tuple[float, float], ...] = tuple(
    (x_sign * _DIAGONAL, y_sign * _DIAGONAL) for x_sign in (1, -1) for y_sign in (1, -1)
)
"""KiCad turns the spokes of a round pad by 45 degrees."""

_ROUND_PAD_FILL: float = 0.85
"""A pad outline as wide as it is tall that fills less than this share of its bounding box is a circle."""

_ROUND_PAD_ASPECT_TOLERANCE: float = 0.01
_LARGEST_SPOKED_PAD: float = 3.0
"""Pads longer than this have room for their spokes without help."""

_CHARACTER_WIDTH: float = 0.95
"""Width of one silkscreen character as a share of the text height, with margin."""

_TEXT_HEIGHT_FACTOR: float = 1.4
"""Height of the box of a text as a share of the text height, with margin."""


def router_request() -> router_models.RouterRequest:
    """The router request for the placed controller board."""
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
        footprint = specs[item.reference].footprint
        item_pads = router_pads.router_pads(
            descriptions.find(f"{constants.PCB_LIBRARY_NAME}:{footprint}"),
            item.reference,
            base_models.BoardPoint(x=item.x, y=item.y),
            item.rotation,
            item.side,
            pad_nets,
        )
        router_pad_list += item_pads
    pour = board.pour_outline()
    area = models.BoundingBox(min_x=pour[0].x, min_y=pour[0].y, max_x=pour[2].x, max_y=pour[2].y)
    return router_models.RouterRequest(
        board=models.BoundingBox(
            min_x=0.0, min_y=0.0, max_x=constants.DRIVER_BOARD_WIDTH, max_y=constants.DRIVER_BOARD_HEIGHT
        ),
        edge_clearance=constants.MIN_COPPER_TO_EDGE,
        pads=router_pad_list,
        nets=[_net(name) for name in design.nets()],
        plane_area=area,
        pour_areas={layer: area for layer in rules.POUR_NETS},
        plane_travel_cost=rules.PLANE_TRAVEL_COST,
        plane_clearance=constants.DRIVER_POUR_CLEARANCE,
        plane_min_width=constants.DRIVER_POUR_MIN_WIDTH,
        plane_thermal_gap=constants.DRIVER_POUR_THERMAL_GAP,
        pour_goal_margin=rules.POUR_GOAL_MARGIN,
        keepouts=[
            *_hole_keepouts(),
            *_edge_keepouts(),
            _header_strip_keepout(),
            *_text_keepouts(),
            *_jumper_keepouts(router_pad_list),
            _supply_corridor(),
            *_bare_pin_keepouts(),
            *_pour_halos(router_pad_list),
            *_thermal_spokes(router_pad_list),
        ],
        via_drill=constants.VIA_DRILL,
        via_diameter=constants.VIA_DIAMETER,
        kept_tracks=fixed_tracks.fixed_tracks(router_pad_list),
    ).model_copy(update={"pads": [_router_copper(pad, router_pad_list) for pad in router_pad_list]})


###### PRIVATE ######


def _jumper_keepouts(pad_list: list[router_models.RouterPad]) -> list[router_models.Keepout]:
    """A keep-out for vias over the whole rectangle of each count jumper pad (tracks and pour are not restricted)."""
    return [
        router_models.Keepout(outline=pad.copper, layers=pad.layers, no_tracks=False, no_pour=False)
        for pad in pad_list
        if pad.reference in _jumper_references()
    ]


def _jumper_references() -> set[str]:
    return {reference for reference, _, _ in design.COUNT_JUMPERS}


def _router_copper(
    pad: router_models.RouterPad, pad_list: list[router_models.RouterPad]
) -> router_models.RouterPad:
    """A count jumper pad with its copper given to the router in its true shape; any other pad unchanged. The footprint
    catalog describes a jumper pad as a rectangle, but its two outer corners are rounded, and a track that ends in such a
    corner does not touch it. The shape is a stadium filling the rectangle plus the square half that faces the other pad
    of the jumper. Vias are kept off the whole rectangle (``_jumper_keepouts``)."""
    if pad.reference not in _jumper_references():
        return pad
    rectangle = shapely.geometry.Polygon([(point.x, point.y) for point in pad.copper])
    min_x, min_y, max_x, max_y = rectangle.bounds
    other = next(item for item in pad_list if item.reference == pad.reference and item.name != pad.name)
    size = base_models.BoardPoint(x=max_x - min_x, y=max_y - min_y)
    stadium = router_geometry.pad_polygon(models.PadShape.OVAL, size, 0.0)
    moved = shapely.affinity.translate(stadium, (min_x + max_x) / 2, (min_y + max_y) / 2)

    # The pads of a jumper lie one above the other or side by side; keep the half on the other pad's side square.
    toward_x, toward_y = other.connection.x - pad.connection.x, other.connection.y - pad.connection.y
    if abs(toward_y) > abs(toward_x):
        low, high = sorted((pad.connection.y, max_y if toward_y > 0 else min_y))
        inner_half = shapely.geometry.box(min_x, low, max_x, high)
    else:
        low, high = sorted((pad.connection.x, max_x if toward_x > 0 else min_x))
        inner_half = shapely.geometry.box(low, min_y, high, max_y)
    outline = typing.cast("router_geometry.Polygon", moved.union(inner_half).simplify(0.0))
    return pad.model_copy(update={"copper": router_geometry.points_from_polygon(outline)})


def _net(name: str) -> router_models.RouterNet:
    layer = rules.pour_layer_of(name)
    return router_models.RouterNet(
        name=name,
        track_width=rules.track_width(name),
        clearance=constants.DRIVER_BOARD_CLEARANCE,
        kind=router_models.NetKind.ROUTED if layer is None else router_models.NetKind.PLANE,
        pour_layer=layer,
        priority=_FIRST_NET_PRIORITY if name in _FIRST_NETS else 0,
        back_penalty=name not in design.POWER_NETS,
        back_weight=1,
    )


def _strip(min_x: float, min_y: float, max_x: float, max_y: float) -> list[base_models.BoardPoint]:
    return [
        base_models.BoardPoint(x=min_x, y=min_y),
        base_models.BoardPoint(x=max_x, y=min_y),
        base_models.BoardPoint(x=max_x, y=max_y),
        base_models.BoardPoint(x=min_x, y=max_y),
    ]


def _hole_keepouts() -> list[router_models.Keepout]:
    """Round keep-outs around the mounting holes: the screw head on the front layer, the hole clearance on the back."""
    keepouts: list[router_models.Keepout] = []
    for hole in driver_layout.mount_holes():
        for face in mounting.FACES:
            outline = mounting.keepout_outline(hole.center, hole.keepout_radius(face.side))
            keepouts.append(router_models.Keepout(outline=outline, layers=[face.layer], no_pour=True))
    return keepouts


def _edge_keepouts() -> list[router_models.Keepout]:
    """The strips along the side edges, which hold no tracks, vias or pour."""
    width, height = constants.DRIVER_BOARD_WIDTH, constants.DRIVER_BOARD_HEIGHT
    edge = constants.DRIVER_EDGE_KEEPOUT
    layers = [models.Layer.FRONT_COPPER, models.Layer.BACK_COPPER]
    return [
        router_models.Keepout(outline=_strip(0.0, 0.0, edge, height), layers=layers),
        router_models.Keepout(outline=_strip(width - edge, 0.0, width, height), layers=layers),
    ]


def _header_strip_keepout() -> router_models.Keepout:
    """The front strip between the pads of J2 and the edge strip, over the span of its pins: no tracks or vias, so that
    the 5 V pour passes through it and joins the pour on either side of the header."""
    half_pad = constants.CHAIN_PAD_SIZE / 2
    header = driver_layout.chain_pins(base_models.ChainConnectorKind.HEADER)
    ys = [pin.center.y for pin in header]
    outline = _strip(
        constants.CHAIN_HEADER_ROW_X + half_pad + constants.DRIVER_POUR_CLEARANCE,
        min(ys) - half_pad,
        constants.DRIVER_BOARD_WIDTH - constants.DRIVER_EDGE_KEEPOUT,
        max(ys) + half_pad,
    )
    return router_models.Keepout(outline=outline, layers=[models.Layer.FRONT_COPPER], no_pour=False)


def _supply_corridor() -> router_models.Keepout:
    """The front strip of ``CONTROLLER_BOARD_SUPPLY_CORRIDOR``: no track or via of any net but the switched rail."""
    return router_models.Keepout(
        outline=_strip(*constants.CONTROLLER_BOARD_SUPPLY_CORRIDOR),
        layers=[models.Layer.FRONT_COPPER],
        exempt_nets=[rules.SUPPLY_NET],
        no_pour=False,
    )


def _bare_pin_keepouts() -> list[router_models.Keepout]:
    """On the back, around each jig pin that presses on solder mask: no track of another net than ground and no via of
    any net, so that a pin that wears through the mask meets ground. The ground pour stays."""
    keepouts: list[router_models.Keepout] = []
    for place in testpoints.bare_places():
        outline = mounting.keepout_outline(
            base_models.BoardPoint(x=place.x, y=place.y), constants.CONTROLLER_BOARD_BARE_PIN_RADIUS
        )
        layers = [models.Layer.BACK_COPPER]
        keepouts.append(
            router_models.Keepout(
                outline=outline, layers=layers, no_vias=False, no_pour=False, exempt_nets=[rules.GROUND_NET]
            )
        )
        keepouts.append(router_models.Keepout(outline=outline, layers=layers, no_tracks=False, no_pour=False))
    return keepouts


def _text_keepouts() -> list[router_models.Keepout]:
    """A box over each front silkscreen text where no via may lie (the text would print over the via)."""
    keepouts: list[router_models.Keepout] = []
    for text in silkscreen.texts():
        if text.layer != models.Layer.FRONT_SILK:
            continue
        width = len(text.text) * text.height * _CHARACTER_WIDTH
        height = text.height * _TEXT_HEIGHT_FACTOR
        offset = {models.Justify.LEFT: 0.0, models.Justify.CENTER: 0.5, models.Justify.RIGHT: 1.0}[text.horizontal]
        near = text.position.x - offset * width
        outline = _strip(near, text.position.y - height / 2, near + width, text.position.y + height / 2)
        if text.rotation:
            x, y = text.position.x, text.position.y
            low = y - offset * width
            outline = _strip(x - height / 2, low, x + height / 2, low + width)
        keepouts.append(router_models.Keepout(outline=outline, layers=[models.Layer.FRONT_COPPER], no_tracks=False, no_pour=False))
    return keepouts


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


def _thermal_spokes(pad_list: list[router_models.RouterPad]) -> list[router_models.Keepout]:
    """Keep-outs of other nets where pads of a pour net, on the pour's layer, reach the pour with their thermal spokes."""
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
    """The keep-out outlines of the spokes of a pad that no other pad or the pour's edge is in the way of, the one with
    the most room first."""
    copper_outline = shapely.geometry.Polygon([(point.x, point.y) for point in pad.copper])
    min_x, min_y, max_x, max_y = copper_outline.bounds
    if max(max_x - min_x, max_y - min_y) > _LARGEST_SPOKED_PAD:
        return []
    centre = ((min_x + max_x) / 2, (min_y + max_y) / 2)
    others = [
        shapely.geometry.Polygon([(point.x, point.y) for point in other.copper])
        for other in pad_list
        if other.net != pad.net and layer in other.layers
    ]
    pour = board.pour_outline()
    area = shapely.geometry.box(pour[0].x, pour[0].y, pour[2].x, pour[2].y)
    reach = constants.DRIVER_POUR_THERMAL_GAP + constants.DRIVER_POUR_MIN_WIDTH
    round_pad = (
        abs((max_x - min_x) - (max_y - min_y)) < _ROUND_PAD_ASPECT_TOLERANCE
        and copper_outline.area < _ROUND_PAD_FILL * (max_x - min_x) * (max_y - min_y)
    )
    found: list[tuple[float, int, list[base_models.BoardPoint]]] = []
    for number, (along_x, along_y) in enumerate(_ROUND_SPOKE_DIRECTIONS if round_pad else _SPOKE_DIRECTIONS):
        start = (max_x - min_x) / 2 if round_pad else abs(along_x) * (max_x - min_x) / 2 + abs(along_y) * (max_y - min_y) / 2
        spoke = _oriented_box(centre, (along_x, along_y), start, start + reach, constants.DRIVER_POUR_SPOKE_WIDTH)
        room = min((spoke.distance(other) for other in others), default=math.inf)
        if room < constants.DRIVER_POUR_CLEARANCE or not area.contains(spoke):
            continue
        widened = _oriented_box(
            centre,
            (along_x, along_y),
            start,
            start + reach + constants.DRIVER_POUR_CLEARANCE,
            constants.DRIVER_POUR_SPOKE_WIDTH + 2 * constants.DRIVER_POUR_CLEARANCE,
        )
        outline = [base_models.BoardPoint(x=x, y=y) for x, y in list(widened.exterior.coords)[:-1]]
        found.append((-room, number, outline))
    return [outline for _, _, outline in sorted(found, key=lambda entry: entry[:2])]


def _oriented_box(
    centre: tuple[float, float], along: tuple[float, float], start: float, end: float, width: float
) -> shapely.geometry.Polygon:
    """A rectangle of ``width`` from ``start`` to ``end`` away from the centre in the direction ``along``."""
    centre_x, centre_y = centre
    along_x, along_y = along
    half = width / 2
    return shapely.geometry.Polygon(
        [
            (centre_x + along_x * distance - along_y * side, centre_y + along_y * distance + along_x * side)
            for distance, side in ((start, -half), (end, -half), (end, half), (start, half))
        ]
    )
