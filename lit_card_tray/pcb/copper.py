"""Copper of a board dump as shapely shapes, shared by the geometry checks of the boards."""

import shapely.affinity
import shapely.geometry
import shapely.geometry.base

from lit_card_tray.pcb import models
from lit_card_tray.pcb.router import geometry

COPPER_LAYERS: frozenset[models.Layer] = frozenset({models.Layer.FRONT_COPPER, models.Layer.BACK_COPPER})
"""The two copper layers of the boards."""


def box_polygon(box: models.BoundingBox) -> shapely.geometry.Polygon:
    """Shapely rectangle of a bounding box."""
    return shapely.geometry.box(box.min_x, box.min_y, box.max_x, box.max_y)


def pad_polygon(pad: models.PadDump) -> shapely.geometry.Polygon:
    """Shapely rectangle of a pad's bounding box (the dump holds the size after rotation)."""
    return shapely.geometry.box(
        pad.position.x - pad.size.x / 2,
        pad.position.y - pad.size.y / 2,
        pad.position.x + pad.size.x / 2,
        pad.position.y + pad.size.y / 2,
    )


def pad_outline(pad: models.PadDump) -> shapely.geometry.Polygon:
    """Shapely outline of a pad's copper: the circle, oval, rectangle or rounded rectangle of its shape, filling the
    bounding box that the dump holds (the dump gives the size after rotation, so this is right for pads turned by a
    multiple of 90 degrees, which all pads of the boards are). Use it where the corners of the box would matter, such as
    connectivity; ``pad_polygon`` is the box, which errs on the safe side for clearance checks."""
    outline = geometry.pad_polygon(pad.shape, pad.size, 0.0)
    return shapely.affinity.translate(outline, pad.position.x, pad.position.y)


def fill_polygon(fill: models.FillPolygon) -> shapely.geometry.base.BaseGeometry:
    """Shapely shape of one filled pour region, with its holes. A region that is not valid as stored is repaired, which can
    leave several polygons, so the result is a polygon or a multi-polygon."""
    polygon = shapely.geometry.Polygon(
        [(point.x, point.y) for point in fill.outline], [[(point.x, point.y) for point in hole] for hole in fill.holes]
    )
    return polygon if polygon.is_valid else polygon.buffer(0)


def copper_items(dump: models.BoardDump) -> list[models.CopperItem]:
    """Every piece of copper of the board: tracks, vias and the pads of every footprint (not the unplated holes)."""
    items: list[models.CopperItem] = []
    for track in dump.tracks:
        line = shapely.geometry.LineString([(track.start.x, track.start.y), (track.end.x, track.end.y)])
        items.append(
            models.CopperItem(label=f"track {track.net}", net=track.net, layers=[track.layer], shape=line.buffer(track.width / 2))
        )
    for via in dump.vias:
        items.append(
            models.CopperItem(
                label=f"via {via.net} at {via.position.x:.2f}, {via.position.y:.2f}",
                net=via.net,
                layers=[models.Layer.FRONT_COPPER, models.Layer.BACK_COPPER],
                shape=shapely.geometry.Point(via.position.x, via.position.y).buffer(via.diameter / 2),
            )
        )
    for footprint in dump.footprints:
        for pad in footprint.pads:
            layers = [layer for layer in pad.layers if layer in COPPER_LAYERS]
            if pad.kind != models.PadKind.NON_PLATED_HOLE and layers:
                items.append(
                    models.CopperItem(label=f"{footprint.reference}.{pad.name}", net=pad.net, layers=layers, shape=pad_polygon(pad))
                )
    return items
