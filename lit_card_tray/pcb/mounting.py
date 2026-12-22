"""
Mounting holes shared by the PCB designs: the non-plated hole footprint, the hole instances of a board, the copper
keep-outs around each hole (the screw head on one face, the hole clearance on the other) and the checks of a built
board against them (one implementation for every board).
"""

import math

import shapely.geometry

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import copper, models, transforms

FOOTPRINT_NAME: str = "Mounting_Hole_2.6mm"
"""Custom footprint of the non-plated screw holes (the same in both boards)."""

REFERENCE_PREFIX: str = "H"
"""Reference prefix of the mounting holes."""

KEEPOUT_CORNERS: int = 32
"""Corners of the polygon that stands for the circular keep-out around a mounting hole."""

FACES: tuple[models.Face, models.Face] = (
    models.Face(layer=models.Layer.FRONT_COPPER, side=base_models.BoardSide.FRONT),
    models.Face(layer=models.Layer.BACK_COPPER, side=base_models.BoardSide.BACK),
)
"""The two faces of a board: copper layer and layout side, in that order. Every per-face loop uses this."""

_FILL_TOLERANCE: float = 1e-6
_COURTYARD_WIDTH: float = 0.05
_COURTYARD_MARGIN: float = 0.25
_FAB_TEXT_HEIGHT: float = 1.0
_FAB_TEXT_THICKNESS: float = 0.15
_TEXT_OFFSET: float = 2.0
_HOLE_LAYERS: list[models.Layer] = [models.Layer.ALL_COPPER, models.Layer.ALL_MASK]
_HOLE_TAGS: str = "mounting hole NPTH M2 screw"


def reference(number: int) -> str:
    """Reference designator of the ``number``-th hole (counted from one)."""
    return f"{REFERENCE_PREFIX}{number}"


def footprint() -> models.FootprintSpec:
    """The library footprint of a non-plated mounting hole."""
    diameter = constants.MOUNT_HOLE_DIAMETER
    courtyard = models.CircleShape(
        layer=models.Layer.FRONT_COURTYARD,
        width=_COURTYARD_WIDTH,
        center=base_models.BoardPoint(x=0.0, y=0.0),
        radius=transforms.round_coordinate(diameter / 2 + _COURTYARD_MARGIN),
    )
    return models.FootprintSpec(
        name=FOOTPRINT_NAME,
        description=f"Non-plated {diameter} mm hole for an M2 screw into a heat-set insert of the tray",
        tags=_HOLE_TAGS,
        kind=models.FootprintKind.OTHER,
        pads=[
            models.PadSpec(
                name="",
                kind=models.PadKind.NON_PLATED_HOLE,
                shape=models.PadShape.CIRCLE,
                position=base_models.BoardPoint(x=0.0, y=0.0),
                size=base_models.BoardPoint(x=diameter, y=diameter),
                layers=_HOLE_LAYERS,
                drill=diameter,
            )
        ],
        shapes=[courtyard],
        reference_position=transforms.rounded_point(0.0, -(diameter / 2 + _TEXT_OFFSET)),
        reference_layer=models.Layer.FRONT_FAB,
        value_position=transforms.rounded_point(0.0, diameter / 2 + _TEXT_OFFSET),
        text_height=_FAB_TEXT_HEIGHT,
        text_thickness=_FAB_TEXT_THICKNESS,
        exclude_from_bom=True,
        exclude_from_pos_files=True,
        board_only=True,
    )


def instances(holes: list[base_models.MountingHole]) -> list[models.FootprintInstance]:
    """One hole footprint per hole, numbered from one, excluded from the BOM and the position files."""
    return [
        models.FootprintInstance(
            reference=reference(number),
            value=FOOTPRINT_NAME,
            lib_id=f"{constants.PCB_LIBRARY_NAME}:{FOOTPRINT_NAME}",
            position=hole.center,
            board_only=True,
            exclude_from_bom=True,
            exclude_from_pos_files=True,
        )
        for number, hole in enumerate(holes, start=1)
    ]


def is_hole(footprint: models.FootprintDump) -> bool:
    """Whether a placed footprint is a mounting hole."""
    return footprint.lib_id.split(":", 1)[-1] == FOOTPRINT_NAME


def check_all(dump: models.BoardDump, holes: list[base_models.MountingHole], head_side: base_models.BoardSide) -> list[str]:
    """Every hole check of a board: the holes and their keep-outs, copper, pour fill, text and part bodies clear of
    them. ``head_side`` is the face on which the screw heads sit."""
    return (
        check_holes(dump, holes)
        + check_copper_clear(dump, holes)
        + check_fill_clear(dump, holes)
        + check_text_clear(dump, holes)
        + check_parts_clear_of_heads(dump, holes, head_side)
    )


def check_holes(dump: models.BoardDump, holes: list[base_models.MountingHole]) -> list[str]:
    """The holes are single non-plated footprints of the layout's size at the layout's positions, excluded from the BOM
    and position files, with one keep-out zone per face that forbids tracks, vias and pours and has the face's radius."""
    problems: list[str] = []
    found = [item for item in dump.footprints if is_hole(item)]
    if len(found) != len(holes):
        problems.append(f"{len(found)} mounting holes, expected {len(holes)}")
    for number, hole in enumerate(holes, start=1):
        name = reference(number)
        footprint = next((item for item in found if item.reference == name), None)
        if footprint is None:
            problems.append(f"{name} is missing")
            continue
        if _distance(footprint.position, hole.center) > constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"{name} is at {footprint.position}, expected {hole.center}")
        if len(footprint.pads) != 1 or footprint.pads[0].kind != models.PadKind.NON_PLATED_HOLE:
            problems.append(f"{name} is not a single non-plated hole")
        elif abs(footprint.pads[0].size.x - hole.diameter) > constants.PCB_GEOMETRY_TOLERANCE or abs(footprint.pads[0].size.y - hole.diameter) > constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"{name} has size {footprint.pads[0].size}, expected {hole.diameter}")
        if not (footprint.board_only and footprint.exclude_from_bom and footprint.exclude_from_pos_files):
            problems.append(f"{name} is not board-only and excluded from BOM and position files")
        for face in FACES:
            problems += _keepout_problems(dump, name, hole, face)
    return problems


def check_copper_clear(dump: models.BoardDump, holes: list[base_models.MountingHole]) -> list[str]:
    """No pad, track or via is closer to a hole centre than the face's keep-out radius, on that face's copper layer."""
    problems: list[str] = []
    items = copper.copper_items(dump)
    for number, hole in enumerate(holes, start=1):
        center = shapely.geometry.Point(hole.center.x, hole.center.y)
        for face in FACES:
            radius = hole.keepout_radius(face.side)
            problems += [
                f"{item.label} is {item.shape.distance(center):.3f} from the centre of {reference(number)} on {face.layer.value}"
                f" (keep-out {radius})"
                for item in items
                if face.layer in item.layers and item.shape.distance(center) < radius - constants.PCB_GEOMETRY_TOLERANCE
            ]
    return problems


def check_fill_clear(dump: models.BoardDump, holes: list[base_models.MountingHole]) -> list[str]:
    """The filled copper of every pour stays out of the keep-out disc of every hole, each layer's fill against the radius
    of that layer's face only."""
    problems: list[str] = []
    for zone in dump.zones:
        if zone.is_keepout or not zone.fill:
            continue
        for face in FACES:
            fill = shapely.unary_union([_fill_polygon(item) for item in zone.fill if item.layer == face.layer])
            for number, hole in enumerate(holes, start=1):
                disc = shapely.geometry.Point(hole.center.x, hole.center.y).buffer(hole.keepout_radius(face.side) - constants.PCB_GEOMETRY_TOLERANCE)
                if fill.intersection(disc).area > _FILL_TOLERANCE:
                    problems.append(f"the {zone.net} pour on {face.layer.value} is inside the keep-out of {reference(number)}")
    return problems


def check_text_clear(dump: models.BoardDump, holes: list[base_models.MountingHole]) -> list[str]:
    """No silkscreen text comes within ``PCB_HOLE_TEXT_MARGIN`` of a hole wall."""
    problems: list[str] = []
    silk = (models.Layer.FRONT_SILK, models.Layer.BACK_SILK)
    for number, hole in enumerate(holes, start=1):
        reach = shapely.geometry.Point(hole.center.x, hole.center.y).buffer(hole.diameter / 2 + constants.PCB_HOLE_TEXT_MARGIN)
        problems += [
            f"text {item.text!r} is on {reference(number)}"
            for item in dump.texts
            if item.layer in silk and copper.box_polygon(item.bounds).intersects(reach)
        ]
    return problems


def check_parts_clear_of_heads(
    dump: models.BoardDump, holes: list[base_models.MountingHole], head_side: base_models.BoardSide
) -> list[str]:
    """No part on the face of the screw heads has its body (fabrication box, courtyard or a pad) within
    ``PCB_HEAD_PART_MARGIN`` of a head disc (radius ``SCREW_HEAD_DIAMETER / 2``)."""
    problems: list[str] = []
    clearance = constants.SCREW_HEAD_DIAMETER / 2 + constants.PCB_HEAD_PART_MARGIN
    for footprint in dump.footprints:
        if is_hole(footprint) or footprint.side != head_side:
            continue
        body = shapely.unary_union(_body_shapes(footprint))
        for number, hole in enumerate(holes, start=1):
            distance = body.distance(shapely.geometry.Point(hole.center.x, hole.center.y))
            if distance < clearance - constants.PCB_GEOMETRY_TOLERANCE:
                problems.append(
                    f"{footprint.reference} is {distance:.3f} from the centre of {reference(number)} "
                    f"(screw head and margin: {clearance})"
                )
    return problems


def keepout_zones(holes: list[base_models.MountingHole]) -> list[models.ZoneSpec]:
    """Copper keep-outs around the holes: on each copper layer a disc of the hole's keep-out radius for that face.

    The front copper layer is the face of ``BoardSide.FRONT``. Tracks, vias and copper pours are kept out; the pads are
    checked by ``check_copper_clear`` (the hole's own pad is not copper).
    """
    zones: list[models.ZoneSpec] = []
    for number, hole in enumerate(holes, start=1):
        for face in FACES:
            zones.append(
                models.ZoneSpec(
                    layers=[face.layer],
                    outline=keepout_outline(hole.center, hole.keepout_radius(face.side)),
                    clearance=0.0,
                    min_width=0.0,
                    name=f"{reference(number)} {face.layer.value} keep-out",
                    keepout=models.KeepoutSpec(no_tracks=True, no_vias=True, no_pour=True, no_pads=False),
                )
            )
    return zones


def keepout_outline(center: base_models.BoardPoint, radius: float) -> list[base_models.BoardPoint]:
    """A regular polygon that contains the circle of the given radius around a centre."""
    corner_radius = radius / math.cos(math.pi / KEEPOUT_CORNERS)
    return [
        base_models.BoardPoint(
            x=center.x + corner_radius * math.cos(2 * math.pi * corner / KEEPOUT_CORNERS),
            y=center.y + corner_radius * math.sin(2 * math.pi * corner / KEEPOUT_CORNERS),
        )
        for corner in range(KEEPOUT_CORNERS)
    ]


###### PRIVATE ######


def _distance(first: base_models.BoardPoint, second: base_models.BoardPoint) -> float:
    return math.hypot(first.x - second.x, first.y - second.y)


def _fill_polygon(item: models.FillPolygon) -> shapely.geometry.Polygon:
    polygon = shapely.geometry.Polygon(
        [(point.x, point.y) for point in item.outline], [[(point.x, point.y) for point in ring] for ring in item.holes]
    )
    return polygon if polygon.is_valid else polygon.buffer(0)


def _body_shapes(footprint: models.FootprintDump) -> list[shapely.geometry.Polygon]:
    boxes = [box for box in (footprint.fabrication, footprint.courtyard) if box is not None]
    return [copper.box_polygon(box) for box in boxes] + [copper.pad_polygon(pad) for pad in footprint.pads]


def _keepout_problems(dump: models.BoardDump, name: str, hole: base_models.MountingHole, face: models.Face) -> list[str]:
    """One keep-out zone on the face, centred on the hole, forbidding tracks, vias and pours, reaching the face's radius."""
    radius = hole.keepout_radius(face.side)
    matching = [
        zone
        for zone in dump.zones
        if zone.is_keepout
        and zone.layers == [face.layer]
        and abs((zone.bounds.min_x + zone.bounds.max_x) / 2 - hole.center.x) < constants.PCB_GEOMETRY_TOLERANCE
        and abs((zone.bounds.min_y + zone.bounds.max_y) / 2 - hole.center.y) < constants.PCB_GEOMETRY_TOLERANCE
    ]
    if len(matching) != 1:
        return [f"{name} has {len(matching)} keep-out zones on {face.layer.value}, expected 1"]
    zone = matching[0]
    problems: list[str] = []
    half_width = (zone.bounds.max_x - zone.bounds.min_x) / 2
    if not radius - constants.PCB_GEOMETRY_TOLERANCE <= half_width <= radius + constants.PCB_KEEPOUT_CORNER_SLACK:
        problems.append(f"{name} keep-out on {face.layer.value} reaches {half_width:.3f}, expected {radius:.3f}")
    for label, forbidden in (("tracks", zone.no_tracks), ("vias", zone.no_vias), ("pours", zone.no_pour)):
        if not forbidden:
            problems.append(f"{name} keep-out on {face.layer.value} does not forbid {label}")
    return problems
