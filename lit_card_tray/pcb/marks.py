"""
The author lines and the open source hardware logo that every board carries on its silkscreen (the back, except on the
driver board, which carries them on the front).

The logo is the community "gear" symbol, for hardware that meets the Open Source Hardware Definition. It is not the
certification mark of the Open Source Hardware Association, which needs a registration. ``artwork/oshw_gear.json`` holds
its outline. The outline is symmetric about its vertical axis, so it needs no mirroring on either side.
"""

import pathlib

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import copper, models

GEAR_PATH: pathlib.Path = pathlib.Path(__file__).with_name("artwork") / "oshw_gear.json"
"""Outline of the logo."""

AUTHOR_LINES: tuple[str, ...] = (constants.AUTHOR_NAME, constants.AUTHOR_EMAIL, constants.BOARD_DATE)
"""The author lines from top to bottom."""

_GEAR_LINE_WIDTH: float = 0.0
"""Outline stroke of the filled logo: none, so that its notches keep their size."""

_SIDE_NAMES: dict[models.Layer, str] = {models.Layer.FRONT_SILK: "front", models.Layer.BACK_SILK: "back"}
"""Name of the board side of a silkscreen layer, for the problem descriptions."""

_COPPER_LAYERS: dict[models.Layer, models.Layer] = {
    models.Layer.FRONT_SILK: models.Layer.FRONT_COPPER,
    models.Layer.BACK_SILK: models.Layer.BACK_COPPER,
}
"""Copper layer on the same side as a silkscreen layer."""


def author_texts(placement: models.MarksPlacement) -> list[models.TextSpec]:
    """The author lines on the silkscreen layer of the placement, centred below each other (mirrored on the back)."""
    return [
        models.TextSpec(
            text=line,
            position=base_models.BoardPoint(x=placement.text_top.x, y=placement.text_top.y - index * constants.PCB_MARKS_LINE_PITCH),
            layer=placement.layer,
            height=constants.PCB_SILK_MIN_TEXT_HEIGHT,
            thickness=constants.PCB_SILK_MIN_STROKE,
            mirrored=placement.layer == models.Layer.BACK_SILK,
        )
        for index, line in enumerate(author_lines(placement))
    ]


def author_lines(placement: models.MarksPlacement) -> tuple[str, ...]:
    """The author lines of a placement from top to bottom: its own order if it has one, otherwise ``AUTHOR_LINES``."""
    return AUTHOR_LINES if placement.author_lines is None else placement.author_lines


def logo_shape(placement: models.MarksPlacement) -> models.PolygonShape:
    """The open source hardware logo on the silkscreen layer of the placement, filled."""
    artwork = models.Artwork.model_validate_json(GEAR_PATH.read_text(encoding="utf-8"))
    return models.PolygonShape(
        layer=placement.layer,
        width=_GEAR_LINE_WIDTH,
        points=[
            base_models.BoardPoint(
                x=placement.logo_center.x + point.x * placement.logo_height,
                y=placement.logo_center.y + point.y * placement.logo_height,
            )
            for point in artwork.points
        ],
        filled=True,
    )


def check_marks(dump: models.BoardDump, placement: models.MarksPlacement) -> list[str]:
    """The author lines and the logo are on the silkscreen layer of the placement, clear of each other, of every other text
    on that layer and of every pad and hole that reaches that side."""
    problems: list[str] = []
    layer_name = _SIDE_NAMES[placement.layer]
    layer_texts = [item for item in dump.texts if item.layer == placement.layer]
    subjects: list[tuple[str, models.BoundingBox]] = []
    lines = author_lines(placement)
    if sorted(lines) != sorted(AUTHOR_LINES):
        problems.append(f"the author lines of the placement are {lines}, expected the lines of {AUTHOR_LINES} in some order")
    for line in lines:
        found = [item for item in layer_texts if item.text == line]
        if len(found) != 1:
            problems.append(f"text {line!r} is on the {layer_name} {len(found)} times, expected once")
        subjects += [(line, item.bounds) for item in found]
    logos = [shape for shape in dump.shapes if shape.layer == placement.layer and _is_logo(shape, placement)]
    if len(logos) != 1:
        problems.append(f"the open source hardware logo is on the {layer_name} {len(logos)} times, expected once")
    subjects += [("logo", shape.bounds) for shape in logos]
    return problems + check_clearance(dump, placement.layer, subjects)


def check_clearance(dump: models.BoardDump, layer: models.Layer, subjects: list[tuple[str, models.BoundingBox]]) -> list[str]:
    """Problems of the subjects (name and bounds) that are closer than ``PCB_SILK_PAD_CLEARANCE`` to each other, to a text
    on the silkscreen ``layer`` that is not a subject, or to a pad or hole that has copper or a drill on that side."""
    subject_names = {name for name, _ in subjects}
    obstacles = [(name, copper.box_polygon(bounds)) for name, bounds in subjects]
    obstacles += [(item.text, copper.box_polygon(item.bounds)) for item in dump.texts if item.layer == layer and item.text not in subject_names]
    obstacles += [
        (f"{footprint.reference}.{pad.name}", copper.pad_polygon(pad))
        for footprint in dump.footprints
        for pad in footprint.pads
        if pad.drill is not None or _COPPER_LAYERS[layer] in pad.layers
    ]
    problems: list[str] = []
    for name, bounds in subjects:
        outline = copper.box_polygon(bounds)
        problems += [
            f"{name!r} is closer than {constants.PCB_SILK_PAD_CLEARANCE} to {other!r}"
            for other, shape in obstacles
            if other != name and outline.distance(shape) < constants.PCB_SILK_PAD_CLEARANCE
        ]
    return problems


###### PRIVATE ######


def _is_logo(shape: models.ShapeDump, placement: models.MarksPlacement) -> bool:
    """Whether a graphic has the centre and the height of the logo."""
    center_x = (shape.bounds.min_x + shape.bounds.max_x) / 2
    center_y = (shape.bounds.min_y + shape.bounds.max_y) / 2
    differences = (
        center_x - placement.logo_center.x,
        center_y - placement.logo_center.y,
        shape.bounds.height - placement.logo_height,
    )
    return all(abs(difference) < constants.PCB_MARKS_TOLERANCE for difference in differences)
