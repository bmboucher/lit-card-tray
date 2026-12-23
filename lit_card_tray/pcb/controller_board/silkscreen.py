"""Silkscreen texts of the controller board, all on the front (the back faces the tray)."""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import marks, models, transforms
from lit_card_tray.pcb.controller_board import design, placement
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.driver_board import placement as driver_placement
from lit_card_tray.pcb.driver_board import silkscreen as driver_silkscreen

TITLE_TEXT: str = "CONTROLLER"
REVISION_TEXT: str = f"rev {design.BOARD_REVISION}"
JUMPER_LEGEND: str = "SLOTS IN USE: CLOSED = ADD VALUE"
"""Legend above the count jumpers."""

HEADER_LABEL: str = "J2 PIN HEADER"
DECK_LABEL: str = "J4 DECK"

DECK_PIN_NAMES: tuple[str, ...] = ("B1", "GND", "LDR", "GND", "B2", "GND")
"""Names of pins 1 to 6 of J4: button 1, ground, light sensor, ground, button 2 (not fitted), ground."""

UPDI_PIN_NAMES: tuple[str, str, str] = ("UPDI", "GND", "3V3")
"""Names of pins 1 to 3 of J3, printed beyond the tips of its pins, reading upward."""
INPUT_PAD_NAMES: tuple[str, str] = ("+5V", "GND")
"""Names of pads 1 and 2 of J5."""

TEST_POINT_NAMES: dict[str, str] = {"DBG_TX": "TX", "DBG_RX": "RX", "VBUS": "5V", "+3V3": "3V3", "GND": "GND"}
"""Name printed below the test pad of each net."""

JUMPER_VALUE_DROP: float = 2.35
"""Distance below the centre of a count jumper at which its value is printed."""

_TITLE_POSITION: tuple[float, float] = (44.0, 38.4)
_REVISION_POSITION: tuple[float, float] = (53.0, 38.4)
_LEGEND_POSITION: tuple[float, float] = (20.5, 38.3)
_HEADER_LABEL_POSITION: tuple[float, float] = (57.35, 32.2)
_DECK_LABEL_POSITION: tuple[float, float] = (5.0, 14.9)
_HEADER_NAME_GAP: float = 1.4
"""Distance from a row of holes of J2 or J4 to the near end of its pin names."""

_LAST_NAME_DROP: float = driver_silkscreen.LAST_HEADER_NAME_DROP
_INPUT_NAME_DROP: float = 2.0
_INPUT_PAD_PITCH: float = 4.6
"""Pad pitch of the wire pads of J5."""

_UPDI_LABEL_Y: float = 15.2
_UPDI_PIN_PITCH: float = 2.54
_ROTATED: float = 90.0
_TEST_NAME_DROP: float = 1.85

MARKS: models.MarksPlacement = models.MarksPlacement(
    text_top=base_models.BoardPoint(x=14.6, y=12.9),
    logo_center=base_models.BoardPoint(x=14.6, y=4.8),
    logo_height=6.0,
    layer=models.Layer.FRONT_SILK,
    author_lines=(constants.AUTHOR_NAME, constants.BOARD_DATE, constants.AUTHOR_EMAIL),
)
"""The author lines and the open source hardware logo, at the bottom left, left of J3."""


def texts() -> list[models.TextSpec]:
    """All silkscreen texts."""
    return [*_fixed_texts(), *_header_texts(), *jumper_value_texts(), *_contact_texts(), *marks.author_texts(MARKS)]


def jumper_value_texts() -> list[models.TextSpec]:
    """The value of each count jumper, printed below it."""
    positions = {item.reference: item for item in placement.placements()}
    return [
        _text(str(value), positions[reference].x, positions[reference].y - JUMPER_VALUE_DROP)
        for reference, _, value in design.COUNT_JUMPERS
    ]


###### PRIVATE ######


def _text(
    text: str,
    x_position: float,
    y_position: float,
    *,
    large: bool = False,
    justify: models.Justify = models.Justify.CENTER,
    rotation: float = 0.0,
) -> models.TextSpec:
    return models.TextSpec(
        text=text,
        position=base_models.BoardPoint(
            x=transforms.round_coordinate(x_position), y=transforms.round_coordinate(y_position)
        ),
        layer=models.Layer.FRONT_SILK,
        height=constants.PCB_SILK_TEXT_HEIGHT if large else constants.PCB_SILK_MIN_TEXT_HEIGHT,
        thickness=constants.PCB_SILK_STROKE if large else constants.PCB_SILK_MIN_STROKE,
        horizontal=justify,
        rotation=rotation,
    )


def _position(reference: str) -> driver_models.Placement:
    return next(item for item in placement.placements() if item.reference == reference)


def _fixed_texts() -> list[models.TextSpec]:
    return [
        _text(TITLE_TEXT, *_TITLE_POSITION, large=True),
        _text(REVISION_TEXT, *_REVISION_POSITION),
        _text(JUMPER_LEGEND, *_LEGEND_POSITION),
        _text(HEADER_LABEL, *_HEADER_LABEL_POSITION, justify=models.Justify.RIGHT),
        _text(DECK_LABEL, *_DECK_LABEL_POSITION),
    ]


def _header_texts() -> list[models.TextSpec]:
    """The pin names of J2 and J4, left of their rows of holes; the name of the last pin of J2 is below it, as on the
    driver board."""
    header, deck = _position(design.HEADER_REFERENCE), _position(design.DECK_HEADER_REFERENCE)
    result: list[models.TextSpec] = []
    for number, name in enumerate(driver_silkscreen.CHAIN_PIN_NAMES, start=1):
        pin_y = driver_placement.chain_pin_y(number)
        if number == constants.CHAIN_PIN_COUNT:
            result.append(_text(name, header.x, pin_y - _LAST_NAME_DROP))
        else:
            result.append(_text(name, header.x - _HEADER_NAME_GAP, pin_y, justify=models.Justify.RIGHT))
    for number, name in enumerate(DECK_PIN_NAMES, start=1):
        pin_y = driver_placement.chain_pin_y(number)
        result.append(_text(name, deck.x - _HEADER_NAME_GAP, pin_y, justify=models.Justify.RIGHT))
    return result


def _contact_texts() -> list[models.TextSpec]:
    """The names of the input pads, of the pins of J3 and of the test pads."""
    pads = _position(design.INPUT_PADS_REFERENCE)
    pad_x = (pads.x, pads.x - _INPUT_PAD_PITCH)
    result = [_text(name, x, pads.y - _INPUT_NAME_DROP) for name, x in zip(INPUT_PAD_NAMES, pad_x, strict=True)]
    header = _position(design.UPDI_HEADER_REFERENCE)
    result += [
        _text(name, header.x + index * _UPDI_PIN_PITCH, _UPDI_LABEL_Y, rotation=_ROTATED)
        for index, name in enumerate(UPDI_PIN_NAMES)
    ]
    for reference, net in design.TEST_POINTS:
        point = _position(reference)
        result.append(_text(TEST_POINT_NAMES[net], point.x, point.y - _TEST_NAME_DROP))
    return result
