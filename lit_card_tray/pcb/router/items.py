# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""Copper items (pads, tracks, vias) of the routing world and the store that holds and rasterises them."""

import collections.abc
import enum

import pydantic
import shapely.geometry

from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.router import geometry, grid
from lit_card_tray.pcb.router import models as router_models

_RADIUS_RESOLUTION: float = 1.0e4


class Part(enum.StrEnum):
    """Which geometry of an item is rasterised."""

    SHAPE = "shape"
    SOLDERABLE = "solderable"
    DRILL = "drill"


class CopperItem(pydantic.BaseModel, arbitrary_types_allowed=True):
    """One piece of copper on one or both layers."""

    key: int
    net: str | None
    layers: list[int]
    shape: geometry.Geometry
    solderable: geometry.Geometry | None = None
    drill_center: base_models.BoardPoint | None = None
    drill: float = 0.0
    routed: bool = False
    """Created by the router (and so removable)."""
    reserved: bool = False
    """Space kept free for a copper item the net may place later (not copper itself)."""
    connection: base_models.BoardPoint | None = None
    """Point a track ends at (pads only)."""
    terminal: tuple[str, str] | None = None
    """Reference and pad name for pads."""


class ItemStore:
    """All copper items, indexed by layer, with a cache of their rasterisations."""

    def __init__(self, request: router_models.RouterRequest, cell_grid: grid.Grid) -> None:
        self.grid = cell_grid
        self.request = request
        self._items: dict[int, CopperItem] = {}
        self._next_key = 0
        self._fills: dict[tuple[int, Part, int], grid.CellArray] = {}
        for pad in request.pads:
            self.add_pad(pad)
        for track in request.kept_tracks:
            self.add_track(track, routed=False)
        for via in request.kept_vias:
            self.add_via(via, routed=False)

    def all_items(self) -> collections.abc.Iterable[CopperItem]:
        """Every item in insertion order."""
        return self._items.values()

    def on_layer(self, layer: int) -> list[CopperItem]:
        """The items that have copper on a layer."""
        return [item for item in self._items.values() if layer in item.layers]

    def of_net(self, net: str) -> list[CopperItem]:
        """The items of a net."""
        return [item for item in self._items.values() if item.net == net]

    def clearance_of(self, item: CopperItem) -> float:
        """The clearance rule of an item's net (zero for items without a net)."""
        return 0.0 if item.net is None else self.request.net_rules(item.net).clearance

    def is_removable(self, item: CopperItem) -> bool:
        """Whether the item is routed copper of a routed (not plane) net, which may be ripped up."""
        return item.routed and item.net is not None and self.request.net_rules(item.net).kind == router_models.NetKind.ROUTED

    def add_pad(self, pad: router_models.RouterPad) -> CopperItem:
        """Register a pad."""
        drill_center = pad.connection if pad.drill is not None else None
        return self._add(
            CopperItem(
                key=self._next_key,
                net=pad.net,
                layers=[grid.layer_index(layer) for layer in pad.layers],
                shape=geometry.polygon_from_points(pad.copper),
                solderable=geometry.polygon_from_points(pad.solderable),
                drill_center=drill_center,
                drill=pad.drill or 0.0,
                connection=pad.connection,
                terminal=(pad.reference, pad.name),
            )
        )

    def add_track(self, track: pcb_models.TrackSpec, *, routed: bool) -> CopperItem:
        """Register a track."""
        return self._add(
            CopperItem(
                key=self._next_key,
                net=track.net,
                layers=[grid.layer_index(track.layer)],
                shape=geometry.track_polygon(track),
                routed=routed,
            )
        )

    def add_via(self, via: pcb_models.ViaSpec, *, routed: bool, reserved: bool = False) -> CopperItem:
        """Register a via (``reserved``: only the space for a via of the net)."""
        return self._add(
            CopperItem(
                key=self._next_key,
                net=via.net,
                layers=[grid.FRONT, grid.BACK],
                shape=geometry.disc(via.position, via.diameter),
                drill_center=via.position,
                drill=via.drill,
                routed=routed,
                reserved=reserved,
            )
        )

    def remove(self, items: list[CopperItem]) -> None:
        """Remove items (routed ones only in practice)."""
        for item in items:
            del self._items[item.key]
        removed = {item.key for item in items}
        self._fills = {key: cells for key, cells in self._fills.items() if key[0] not in removed}

    def fill(self, item: CopperItem, radius: float) -> grid.CellArray:
        """Cells whose centre is within ``radius`` of the item's copper (cached)."""
        return self.fill_part(item, Part.SHAPE, radius)

    def fill_part(self, item: CopperItem, part: Part, radius: float) -> grid.CellArray:
        """Cells whose centre is within ``radius`` of one geometry of the item (cached)."""
        cache_key = (item.key, part, int(round(radius * _RADIUS_RESOLUTION)))
        cells = self._fills.get(cache_key)
        if cells is None:
            cells = self.grid.fill(_part_geometry(item, part).buffer(radius))
            self._fills[cache_key] = cells
        return cells

    ###### PRIVATE ######

    def _add(self, item: CopperItem) -> CopperItem:
        self._items[item.key] = item
        self._next_key += 1
        return item


def _part_geometry(item: CopperItem, part: Part) -> geometry.Geometry:
    if part == Part.SOLDERABLE and item.solderable is not None:
        return item.solderable
    if part == Part.DRILL and item.drill_center is not None:
        return shapely.geometry.Point(item.drill_center.x, item.drill_center.y)
    return item.shape
