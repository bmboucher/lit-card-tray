"""Silkscreen texts of the controller board: on the front, and mirrored on the back."""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import marks, models, transforms
from lit_card_tray.pcb.controller_board import design, placement, testpoints
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.driver_board import parts as driver_parts
from lit_card_tray.pcb.driver_board import placement as driver_placement
from lit_card_tray.pcb.driver_board import silkscreen as driver_silkscreen

TITLE_TEXT: str = "CONTROLLER"
REVISION_TEXT: str = f"rev {design.BOARD_REVISION}"
PROGRAM_HEADER_LABEL: str = "J3 PROGRAM"
"""Name of the programming header, left of its body."""

HEADER_LABEL: str = "J2 PIN HEADER"

WIRE_HOLE_NAMES: tuple[str, ...] = ("5V", "GND", "USB", "BAT", "LDR", "GND", "B1", "GND")
"""Names of holes 1 to 8 of J4: supply, charger sense, battery sense, light sensor and button, with a ground beside the supply,
the light sensor and the button."""

_TITLE_POSITION: tuple[float, float] = (12.6, 38.3)
_REVISION_POSITION: tuple[float, float] = (12.6, 36.4)
_PROGRAM_LABEL_POSITION: tuple[float, float] = (32.8, 37.8)
_HEADER_LABEL_POSITION: tuple[float, float] = (57.35, 32.2)
_HEADER_NAME_GAP: float = 1.4
"""Distance from the row of holes of J2 to the near end of its pin names."""

_PROGRAM_NAME_GAP: float = 1.15
"""Distance from the row of holes of J3 to the upper end of its pin names, which read upward below the holes."""

_LAST_NAME_DROP: float = driver_silkscreen.LAST_HEADER_NAME_DROP
_HOLE_NAME_Y: float = 3.0
"""y at which the rotated name of each wire hole starts; it runs upward from there."""

_ROTATED: float = 90.0
_TEST_LABEL_DISTANCE: float = 3.0
"""Distance from a test point centre to the centre of its name when the name lies to its side."""

_TEST_RING_RADIUS: float = 1.01
"""Outer radius of the silkscreen ring of a test point footprint."""

_CONTACT_LABEL_GAP: float = 0.3
"""Gap between a test contact and the near end of a name above or below it."""

_BACK_TITLE_POSITION: tuple[float, float] = (15.0, 38.0)

MARKS: models.MarksPlacement = models.MarksPlacement(
    text_top=base_models.BoardPoint(x=11.4, y=33.4),
    logo_center=base_models.BoardPoint(x=44.6, y=27.8),
    logo_height=6.0,
    layer=models.Layer.FRONT_SILK,
    author_lines=(constants.AUTHOR_NAME, constants.BOARD_DATE, constants.AUTHOR_EMAIL),
)
"""The author lines at the upper left and the open source hardware logo right of U1."""


def texts() -> list[models.TextSpec]:
    """All silkscreen texts."""
    return [
        *_fixed_texts(),
        *_header_texts(),
        *_program_header_texts(),
        *_hole_texts(),
        *_back_texts(),
        *marks.author_texts(MARKS),
    ]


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
        position=base_models.BoardPoint(
            x=transforms.round_coordinate(x_position), y=transforms.round_coordinate(y_position)
        ),
        layer=layer,
        height=constants.PCB_SILK_TEXT_HEIGHT if large else constants.PCB_SILK_MIN_TEXT_HEIGHT,
        thickness=constants.PCB_SILK_STROKE if large else constants.PCB_SILK_MIN_STROKE,
        horizontal=justify,
        mirrored=layer == models.Layer.BACK_SILK,
        rotation=rotation,
    )


def _position(reference: str) -> driver_models.Placement:
    return next(item for item in placement.placements() if item.reference == reference)


def _fixed_texts() -> list[models.TextSpec]:
    return [
        _text(TITLE_TEXT, *_TITLE_POSITION, large=True),
        _text(REVISION_TEXT, *_REVISION_POSITION),
        _text(PROGRAM_HEADER_LABEL, *_PROGRAM_LABEL_POSITION, justify=models.Justify.RIGHT),
        _text(HEADER_LABEL, *_HEADER_LABEL_POSITION, justify=models.Justify.RIGHT),
    ]


def _header_texts() -> list[models.TextSpec]:
    """The pin names of J2, left of its row of holes; the name of the last pin is below it, as on the driver board."""
    header = _position(design.HEADER_REFERENCE)
    result: list[models.TextSpec] = []
    for number, name in enumerate(driver_silkscreen.CHAIN_PIN_NAMES, start=1):
        pin_y = driver_placement.chain_pin_y(number)
        if number == constants.CHAIN_PIN_COUNT:
            result.append(_text(name, header.x, pin_y - _LAST_NAME_DROP))
        else:
            result.append(_text(name, header.x - _HEADER_NAME_GAP, pin_y, justify=models.Justify.RIGHT))
    return result


def _program_header_texts() -> list[models.TextSpec]:
    """The pin names of J3, each below its hole (the body of the header is above the holes)."""
    header = _position(design.PROGRAM_HEADER_REFERENCE)
    return [
        _text(
            name,
            header.x + index * constants.UPDI_HEADER_PIN_PITCH,
            header.y - _PROGRAM_NAME_GAP,
            justify=models.Justify.RIGHT,
            rotation=_ROTATED,
        )
        for index, name in enumerate(driver_silkscreen.POGO_PAD_NAMES)
    ]


def _hole_texts() -> list[models.TextSpec]:
    """The names of the wire holes, above each hole and reading upward, on the front and on the back."""
    result: list[models.TextSpec] = []
    for name, center in zip(WIRE_HOLE_NAMES, driver_parts.link_pad_centers(), strict=True):
        result.append(_text(name, center.x, _HOLE_NAME_Y, justify=models.Justify.LEFT, rotation=_ROTATED))
        # Mirrored text runs the other way from its anchor, so the right justification makes it run upward too.
        result.append(
            _text(name, center.x, _HOLE_NAME_Y, models.Layer.BACK_SILK, justify=models.Justify.RIGHT, rotation=_ROTATED)
        )
    return result


def _contact_text(
    text: str, style: driver_models.LabelStyle, x_position: float, y_position: float, radius: float
) -> models.TextSpec:
    """The back text of a contact name, placed from the contact's centre, the radius of its outline and the style."""
    back = models.Layer.BACK_SILK
    reach = radius + _CONTACT_LABEL_GAP
    half_height = constants.PCB_SILK_MIN_TEXT_HEIGHT / 2
    match style:
        case driver_models.LabelStyle.LEFT:
            return _text(text, x_position - _TEST_LABEL_DISTANCE, y_position, back)
        case driver_models.LabelStyle.RIGHT:
            return _text(text, x_position + _TEST_LABEL_DISTANCE, y_position, back)
        case driver_models.LabelStyle.BELOW_ROTATED:
            return _text(text, x_position, y_position - reach, back, justify=models.Justify.LEFT, rotation=_ROTATED)
        case driver_models.LabelStyle.ABOVE_HORIZONTAL:
            return _text(text, x_position, y_position + reach + half_height, back)
        case driver_models.LabelStyle.BELOW_HORIZONTAL:
            return _text(text, x_position, y_position - reach - half_height, back)


def _back_texts() -> list[models.TextSpec]:
    """The names of the test points and of the pads of J5, and the name of the side."""
    result = [
        _contact_text(point.label, point.label_style, point.x, point.y, _TEST_RING_RADIUS)
        for point in testpoints.test_points()
        if point.label is not None and point.label_style is not None
    ]
    origin = _position(design.POGO_REFERENCE)
    radius = constants.DRIVER_POGO_PAD_DIAMETER / 2
    result += [
        _contact_text(name, driver_models.LabelStyle.BELOW_ROTATED, origin.x + offset, origin.y, radius)
        for name, offset in zip(driver_silkscreen.POGO_PAD_NAMES, driver_parts.pogo_pad_offsets(), strict=True)
    ]
    result.append(_text(driver_silkscreen.BACK_TITLE, *_BACK_TITLE_POSITION, models.Layer.BACK_SILK))
    return result
