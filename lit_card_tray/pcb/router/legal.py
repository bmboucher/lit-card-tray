# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""Exact (off-grid) legality tests of candidate track segments of one net."""

import shapely
import shapely.strtree

from lit_card_tray import models as base_models
from lit_card_tray.pcb.router import geometry, grid, items

_TOLERANCE = 1.0e-7


class SegmentChecker:
    """Tests whether a straight track of one net keeps every rule against the other nets' copper."""

    def __init__(self, store: items.ItemStore, net: str, *, relaxed: bool = False) -> None:
        request = store.request
        self._rules = request.net_rules(net)
        self._store = store
        self._net = net
        self._items: list[list[items.CopperItem]] = []
        self._trees: list[shapely.strtree.STRtree] = []
        for layer in range(grid.LAYER_COUNT):
            foreign = [item for item in store.on_layer(layer) if item.net != net and not (relaxed and store.is_removable(item))]
            self._items.append(foreign)
            self._trees.append(shapely.strtree.STRtree([item.shape for item in foreign]))
        self._reach = self._rules.clearance + max([store.clearance_of(item) for item in store.all_items()] + [0.0])
        inset = request.edge_clearance
        self._inner = geometry.rectangle(request.board).buffer(-inset)
        self._keepouts: list[list[geometry.Polygon]] = [[] for _ in range(grid.LAYER_COUNT)]
        for keepout in request.keepouts:
            if keepout.no_tracks and net not in keepout.exempt_nets:
                for layer in grid.layer_indices(keepout.layers):
                    self._keepouts[layer].append(geometry.polygon_from_points(keepout.outline))

    def segment_ok(self, layer: int, start: base_models.BoardPoint, end: base_models.BoardPoint) -> bool:
        """Whether a track of the net's width between the points breaks no rule."""
        copper = geometry.segment_polygon(start, end, self._rules.track_width)
        return self.copper_ok(layer, copper)

    def copper_ok(self, layer: int, copper: geometry.Polygon) -> bool:
        """Whether copper of the net on a layer breaks no rule."""
        if not self._inner.buffer(_TOLERANCE).contains(copper):
            return False
        if any(keepout.intersects(copper) for keepout in self._keepouts[layer]):
            return False
        found = self._trees[layer].query(copper, predicate="dwithin", distance=self._reach)
        for index in found:
            item = self._items[layer][int(index)]
            needed = max(self._rules.clearance, self._store.clearance_of(item))
            if copper.distance(item.shape) < needed - _TOLERANCE:
                return False
        return True

