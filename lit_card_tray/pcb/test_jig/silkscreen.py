"""Silkscreen of the test jig: part labels, title, spacer outline and the rubber feet circles on the back."""

import math

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import geometry
from lit_card_tray.pcb import catalog, marks, models, transforms
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.test_jig import design, placement

SPACER_TEXT: str = "SPACER"
EDGE_TEXT: str = "J4 EDGE"
TITLE_SECOND_LINE: str = "row driver"
USB_TEXT: str = "USB"
PICO_TEXT: str = "Pico 2 W"
PRINTED_TEXTS: dict[str, str] = {"SW1": "START", "D2": "PASS", "D3": "FAIL"}
"""Text printed beside a part in place of its reference."""

LABEL_POSITIONS: dict[str, tuple[float, float]] = {
    "U2": (87.0, 62.0),
    "U3": (22.2, 61.5),
    "U4": (78.0, 43.2),
    "C1": (27.3, 89.6),
    "C2": (90.25, 44.0),
    "C3": (20.25, 45.0),
    "C4": (79.0, 45.0),
    "C5": (95.55, 44.0),
    "C6": (25.55, 45.0),
    "C7": (86.5, 70.7),
    "D1": (22.4, 94.3),
    "D2": (75.0, 65.0),
    "D3": (84.5, 65.3),
    "Q1": (4.8, 77.0),
    "Q2": (10.5, 77.0),
    "SW1": (78.0, 74.2),
    "J1": (6.0, 86.2),
}
"""Where the reference (or the text of ``PRINTED_TEXTS``) of each non-resistor part is printed, in the board frame."""

CAPACITOR_LEGEND: str = "C2 C3 C4: 100nF\nC5 C6 C7: 10nF\nC1: 100uF 25V"
"""Values of the capacitors (their labels carry only the reference)."""

_TITLE_X: float = 79.0
_TITLE_FIRST_Y: float = 12.5
_TITLE_SECOND_Y: float = 9.6
_SPACER_TEXT_POSITION: tuple[float, float] = (36.0, 41.5)
_EDGE_TEXT_POSITION: tuple[float, float] = (36.0, 4.2)
_ARROW_HEAD: float = 1.0
_BACK_TEXT_X: float = 33.0
_BACK_NOTE_Y: float = 33.0
_BACK_TITLE_Y: float = 3.0
_FOOT_LINE_WIDTH: float = 0.15
_LABEL_GAP: float = 0.8
_EDGE_INSET: float = 0.8
_LEGEND_POSITION: tuple[float, float] = (79.0, 3.5)
_PICO_TEXT_PINS: int = 15
"""The text "Pico 2 W" is printed this many pin pitches to the right of pin 1, on the centre line of the module."""
_POWER_TEXT_X: float = 13.4
_PLUS_TEXT_Y: float = 95.6
_GROUND_TEXT_Y: float = 90.5
_USB_TEXT_INSET: float = 5.5
"""Distance of the text "USB" from the right edge of the USB zone (the USB end of the Pico), clear of R20, which lies in
the left part of the zone."""
_ARROW_LENGTH: float = 2.6
"""Distance of the tip of the J4 edge arrow below the text."""

_RESISTOR_PREFIX: str = "R"
_ROTATED: float = 90.0
_PRECISION_MARK: str = "0.1%"


MARKS: models.MarksPlacement = models.MarksPlacement(
    text_top=base_models.BoardPoint(x=78.4, y=7.0), logo_center=base_models.BoardPoint(x=51.0, y=4.3), logo_height=5.0
)
"""The author lines and the open source hardware logo on the back."""


def texts() -> list[models.TextSpec]:
    """All silkscreen texts, front and back (back texts are mirrored so that they read from the back)."""
    return [*_front_texts(), *_part_texts(), *_back_texts(), *marks.author_texts(MARKS)]


def shapes() -> list[models.Shape]:
    """Spacer outline with the J4 edge arrow on the front; the feet circles and the logo on the back."""
    return [*_spacer_shapes(), *_foot_shapes(), marks.logo_shape(MARKS)]


###### PRIVATE ######


def _text(
    text: str,
    x_position: float,
    y_position: float,
    layer: models.Layer = models.Layer.FRONT_SILK,
    *,
    large: bool = False,
    justify: models.Justify = models.Justify.CENTER,
    rotation: float = 0.0,
) -> models.TextSpec:
    return models.TextSpec(
        text=text,
        position=base_models.BoardPoint(x=transforms.round_coordinate(x_position), y=transforms.round_coordinate(y_position)),
        layer=layer,
        height=constants.PCB_SILK_TEXT_HEIGHT if large else constants.PCB_SILK_MIN_TEXT_HEIGHT,
        thickness=constants.PCB_SILK_STROKE if large else constants.PCB_SILK_MIN_STROKE,
        horizontal=justify,
        mirrored=layer == models.Layer.BACK_SILK,
        rotation=rotation,
    )


def _front_texts() -> list[models.TextSpec]:
    pico = _position("U1")
    return [
        _text(constants.TEST_JIG_SILK_TEXT, _TITLE_X, _TITLE_FIRST_Y, large=True),
        _text(TITLE_SECOND_LINE, _TITLE_X, _TITLE_SECOND_Y),
        _text(SPACER_TEXT, *_SPACER_TEXT_POSITION, large=True),
        _text(EDGE_TEXT, *_EDGE_TEXT_POSITION),
        _text(PICO_TEXT, pico.x + _PICO_TEXT_PINS * constants.TEST_JIG_PICO_PIN_PITCH, pico.y + constants.TEST_JIG_PICO_ROW_SPACING / 2, large=True),
        _text(CAPACITOR_LEGEND, _LEGEND_POSITION[0], _LEGEND_POSITION[1]),
        _text("+5V", _POWER_TEXT_X, _PLUS_TEXT_Y),
        _text("GND", _POWER_TEXT_X, _GROUND_TEXT_Y),
        _text(USB_TEXT, constants.TEST_JIG_USB_ZONE_MAX_X - _USB_TEXT_INSET, pico.y + constants.TEST_JIG_PICO_ROW_SPACING / 2, large=True),
    ]


def _position(reference: str) -> driver_models.Placement:
    return next(item for item in placement.placements() if item.reference == reference)


def _part_texts() -> list[models.TextSpec]:
    """Resistors carry reference and value (two lines) between their pads; every other part carries its reference at the
    position of ``LABEL_POSITIONS``."""
    descriptions = catalog.load_catalog(design.BOARD_NAME)
    specs = {part.reference: part for part in design.parts()}
    result: list[models.TextSpec] = []
    for item in placement.placements():
        part = specs[item.reference]
        if item.reference.startswith(_RESISTOR_PREFIX):
            box = descriptions.find(f"{constants.PCB_LIBRARY_NAME}:{part.footprint}").courtyard
            if box is not None:
                result.append(_resistor_label(item, part.value, box))
        elif item.reference in LABEL_POSITIONS:
            x_position, y_position = LABEL_POSITIONS[item.reference]
            result.append(_text(PRINTED_TEXTS.get(item.reference, item.reference), x_position, y_position))
    return result


def _resistor_label(item: driver_models.Placement, value: str, box: models.BoundingBox) -> models.TextSpec:
    """A two-line label (reference above value) centred on a resistor."""
    first, second = _resistor_lines(item.reference, value)
    center = transforms.to_board(
        base_models.BoardPoint(x=(box.min_x + box.max_x) / 2, y=(box.min_y + box.max_y) / 2),
        base_models.BoardPoint(x=item.x, y=item.y),
        item.rotation,
    )
    rotation = _ROTATED if math.isclose(item.rotation % 180.0, _ROTATED) else 0.0
    return _text(f"{first}\n{second}", center.x, center.y, rotation=rotation)


def _resistor_lines(reference: str, value: str) -> tuple[str, str]:
    """The two lines of a resistor label: the reference (with a ``0.1%`` mark when it has one) and the value."""
    if _PRECISION_MARK in value:
        return f"{reference} {_PRECISION_MARK}", value.replace(_PRECISION_MARK, "").strip()
    return reference, value


def _back_texts() -> list[models.TextSpec]:
    layer = models.Layer.BACK_SILK
    return [
        _text(f"{constants.TEST_JIG_TITLE} {design.BOARD_REVISION}", _BACK_TEXT_X, _BACK_TITLE_Y, layer),
        _text(constants.TEST_JIG_BACK_SILK_TEXT.replace(", with", ",\nwith"), _BACK_TEXT_X, _BACK_NOTE_Y, layer),
    ]


def _spacer_shapes() -> list[models.Shape]:
    outline = geometry.spacer_outline()
    first = base_models.BoardPoint(x=outline.x_span.start + _EDGE_INSET, y=outline.y_span.start + _EDGE_INSET)
    second = base_models.BoardPoint(x=outline.x_span.end, y=outline.y_span.end)
    result: list[models.Shape] = [
        models.RectShape(layer=models.Layer.FRONT_SILK, width=constants.PCB_SILK_MIN_STROKE, corner_a=first, corner_b=second)
    ]
    x_position, y_position = _EDGE_TEXT_POSITION
    tip = base_models.BoardPoint(x=x_position, y=y_position - _ARROW_LENGTH)
    return result + [
        models.LineShape(
            layer=models.Layer.FRONT_SILK,
            width=constants.PCB_SILK_MIN_STROKE,
            start=tip,
            end=base_models.BoardPoint(x=tip.x - _ARROW_HEAD, y=tip.y + _ARROW_HEAD),
        ),
        models.LineShape(
            layer=models.Layer.FRONT_SILK,
            width=constants.PCB_SILK_MIN_STROKE,
            start=tip,
            end=base_models.BoardPoint(x=tip.x + _ARROW_HEAD, y=tip.y + _ARROW_HEAD),
        ),
    ]


def _foot_shapes() -> list[models.Shape]:
    return [
        models.CircleShape(
            layer=models.Layer.BACK_SILK,
            width=_FOOT_LINE_WIDTH,
            center=base_models.BoardPoint(x=x_position, y=y_position),
            radius=constants.TEST_JIG_FOOT_DIAMETER / 2,
        )
        for x_position, y_position in constants.TEST_JIG_FOOT_CENTERS
    ]
