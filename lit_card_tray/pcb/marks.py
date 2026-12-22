"""
The author lines and the open source hardware logo that every board carries on its back silkscreen.

The logo is the community "gear" symbol, for hardware that meets the Open Source Hardware Definition. It is not the
certification mark of the Open Source Hardware Association, which needs a registration. ``artwork/oshw_gear.json`` holds
its outline. The outline is symmetric about its vertical axis, so it needs no mirroring on the back.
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


def author_texts(placement: models.MarksPlacement) -> list[models.TextSpec]:
    """The author lines on the back silkscreen, centred below each other."""
    return [
        models.TextSpec(
            text=line,
            position=base_models.BoardPoint(x=placement.text_top.x, y=placement.text_top.y - index * constants.PCB_MARKS_LINE_PITCH),
            layer=models.Layer.BACK_SILK,
            height=constants.PCB_SILK_MIN_TEXT_HEIGHT,
            thickness=constants.PCB_SILK_MIN_STROKE,
            mirrored=True,
        )
        for index, line in enumerate(AUTHOR_LINES)
    ]


def logo_shape(placement: models.MarksPlacement) -> models.PolygonShape:
    """The open source hardware logo on the back silkscreen, filled."""
    artwork = models.Artwork.model_validate_json(GEAR_PATH.read_text(encoding="utf-8"))
    return models.PolygonShape(
        layer=models.Layer.BACK_SILK,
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
    """The author lines and the logo are on the back silkscreen, clear of each other, of every other back text and of
    every pad and hole that reaches the back."""
    problems: list[str] = []
    back_texts = [item for item in dump.texts if item.layer == models.Layer.BACK_SILK]
    marks: list[tuple[str, models.BoundingBox]] = []
    for line in AUTHOR_LINES:
        found = [item for item in back_texts if item.text == line]
        if len(found) != 1:
            problems.append(f"text {line!r} is on the back {len(found)} times, expected once")
        marks += [(line, item.bounds) for item in found]
    logos = [shape for shape in dump.shapes if shape.layer == models.Layer.BACK_SILK and _is_logo(shape, placement)]
    if len(logos) != 1:
        problems.append(f"the open source hardware logo is on the back {len(logos)} times, expected once")
    marks += [("logo", shape.bounds) for shape in logos]

    # Everything the marks must stay clear of: the other marks, the other texts, the pads and the holes.
    obstacles = [(name, copper.box_polygon(bounds)) for name, bounds in marks]
    obstacles += [(item.text, copper.box_polygon(item.bounds)) for item in back_texts if item.text not in AUTHOR_LINES]
    obstacles += [
        (f"{footprint.reference}.{pad.name}", copper.pad_polygon(pad))
        for footprint in dump.footprints
        for pad in footprint.pads
        if pad.drill is not None or models.Layer.BACK_COPPER in pad.layers
    ]
    for name, bounds in marks:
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
