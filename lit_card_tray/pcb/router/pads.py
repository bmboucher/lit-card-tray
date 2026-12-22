# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""Turning a placed footprint into router pads."""

import shapely.geometry
import shapely.ops

from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb import transforms
from lit_card_tray.pcb.router import geometry
from lit_card_tray.pcb.router import models as router_models

_FRONT_COPPER = {pcb_models.Layer.FRONT_COPPER, pcb_models.Layer.ALL_COPPER}
_BACK_COPPER = {pcb_models.Layer.BACK_COPPER, pcb_models.Layer.ALL_COPPER}
_FRONT_MASK = {pcb_models.Layer.FRONT_MASK, pcb_models.Layer.ALL_MASK}
_BACK_MASK = {pcb_models.Layer.BACK_MASK, pcb_models.Layer.ALL_MASK}


def router_pads(
    description: pcb_models.FootprintDescription,
    reference: str,
    position: base_models.BoardPoint,
    rotation: float,
    side: base_models.BoardSide,
    pad_nets: list[pcb_models.PadNet],
) -> list[router_models.RouterPad]:
    """Router pads of one placed footprint.

    Every pad that has copper becomes one router pad (a footprint may have several with the same
    name). Its solderable area is the bounding rectangle of its outline when the pad has a mask opening of its own,
    otherwise the part of the footprint's mask-only pads (pads without copper) that lies inside
    it. Paste-only pads are ignored. Non-plated holes become net-less copper discs with a drill.
    """
    net_of = {entry.pad: entry.net for entry in pad_nets}
    mask_only: list[geometry.Polygon] = []
    copper_pads: list[tuple[pcb_models.PadDescription, geometry.Polygon]] = []
    for pad in description.pads:
        outline = _placed_outline(pad, position, rotation, side)
        if _copper_layers(pad, side):
            copper_pads.append((pad, outline))
        elif _has_mask(pad):
            mask_only.append(outline)
    openings = shapely.ops.unary_union(mask_only) if mask_only else shapely.geometry.Polygon()
    return [
        _router_pad(pad, outline, openings, reference, position, rotation, side, net_of)
        for pad, outline in copper_pads
    ]


###### PRIVATE ######


def _copper_layers(pad: pcb_models.PadDescription, side: base_models.BoardSide) -> list[pcb_models.Layer]:
    front = bool(_FRONT_COPPER & set(pad.layers))
    back = bool(_BACK_COPPER & set(pad.layers))
    if side == base_models.BoardSide.BACK:
        front, back = back, front
    layers: list[pcb_models.Layer] = []
    if front:
        layers.append(pcb_models.Layer.FRONT_COPPER)
    if back:
        layers.append(pcb_models.Layer.BACK_COPPER)
    return layers


def _has_mask(pad: pcb_models.PadDescription) -> bool:
    """Whether the pad has a mask opening (the footprint's layers are the front layers; a back-side part is flipped)."""
    return bool((_FRONT_MASK | _BACK_MASK) & set(pad.layers))


def _placed_outline(
    pad: pcb_models.PadDescription,
    position: base_models.BoardPoint,
    rotation: float,
    side: base_models.BoardSide,
) -> geometry.Polygon:
    local = geometry.pad_polygon(pad.shape, pad.size, pad.rotation)
    corners = [
        transforms.to_board(
            base_models.BoardPoint(x=pad.position.x + corner_x, y=pad.position.y + corner_y), position, rotation, side
        )
        for corner_x, corner_y in list(local.exterior.coords)[:-1]
    ]
    return geometry.polygon_from_points(corners)


def _router_pad(
    pad: pcb_models.PadDescription,
    outline: geometry.Polygon,
    openings: geometry.Geometry,
    reference: str,
    position: base_models.BoardPoint,
    rotation: float,
    side: base_models.BoardSide,
    net_of: dict[str, str],
) -> router_models.RouterPad:
    if pad.kind == pcb_models.PadKind.NON_PLATED_HOLE:
        net = None
        solderable = shapely.geometry.Polygon()
    elif _has_mask(pad):
        net = net_of.get(pad.name)
        solderable = shapely.geometry.box(*outline.bounds)
    else:
        net = net_of.get(pad.name)
        solderable = outline.intersection(openings)
    return router_models.RouterPad(
        reference=reference,
        name=pad.name,
        net=net,
        layers=_copper_layers(pad, side),
        copper=geometry.points_from_polygon(outline),
        solderable=_polygon_points(solderable),
        connection=transforms.pad_center(pad, position, rotation, side),
        drill=pad.drill,
    )


def _polygon_points(area: geometry.Geometry) -> list[base_models.BoardPoint]:
    if area.is_empty or area.geom_type != "Polygon":
        return []
    return geometry.points_from_polygon(area)
