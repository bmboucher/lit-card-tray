"""Silkscreen texts of the driver board (front, and back mirrored so that it reads correctly from the back)."""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import marks, models, transforms
from lit_card_tray.pcb.driver_board import design, parts, placement, testpoints
from lit_card_tray.pcb.driver_board import models as driver_models

TITLE_TEXT: str = "DRIVER"
"""The title, in the large text size, at the top left."""

BOARD_REVISION_TEXT: str = f"rev {design.BOARD_REVISION}"
"""The revision, in the small text size, below the title."""

REPOSITORY_TEXT: str = constants.REPOSITORY_URL.removeprefix("https://")
"""The repository address on the back (one line, without the scheme)."""

PRINTED_NET_NAMES: dict[str, str] = {"VBUS": "5V"}
"""Name printed for a net whose silkscreen name differs from the net name (the others print as they are)."""

CHAIN_PIN_NAMES: tuple[str, ...] = tuple(PRINTED_NET_NAMES.get(net, net) for net in constants.CHAIN_PIN_NETS)
"""Pin names of J1 and J2 from the top pin to the bottom pin (the nets of ``constants.CHAIN_PIN_NETS``)."""

SOCKET_LABEL: str = "J1 SOCKET"
HEADER_LABEL: str = "J2 PIN HEADER"
"""Texts beside the rows of holes of J1 and J2 that name the part to fit (both rows of holes look the same)."""

UPDI_TEXT: str = "UPDI GND 3V3"
"""Pin names of J3 from left to right as seen from the front."""

UPDI_BACK_TEXT: str = "3V3 GND UPDI"
"""Pin names of J3 from left to right as seen from the back (the reverse of the front order)."""

ADDRESS_TEXT: str = f"ADDR = 0x{constants.I2C_ADDRESS_BASE:02X} + A"
BYPASS_TEXT: str = "VM BYPASS"
BACK_TITLE: str = "BACK - FACES TRAY"
FRONT_REFERENCES: tuple[str, ...] = ("U1", "U2", "U3", "U4", "U5")
"""Parts whose reference designator is printed on the front silkscreen (the others are on the fabrication layer only)."""

_TITLE_X: float = 7.2
_TITLE_Y: float = 38.4
_REVISION_Y: float = 36.3
_REPOSITORY_X: float = 16.1
_REPOSITORY_Y: float = 33.3
"""Centre of the repository address on the back, below ``BACK_TITLE``. Its left end is just past the 1.5 mm side margin of
the geometry checks; its top clears SJ4 by 0.3 mm and the corner mounting hole by 1 mm. It sits 1 mm higher than the back
name of J3 and ends 1.4 mm before it, so that the two read as separate texts."""

CHAIN_NAME_GAP: float = 1.4
"""Distance from the row of holes of J1 and J2 to the near end of their pin names."""

LAST_HEADER_NAME_DROP: float = 2.05
"""Distance below the last pin of J2 at which its name is printed, centred on the row of holes, beyond the end of the row.
Beside the pin the name "GND" would span x 54.05 to 57.35 and y 15.80 to 17.50, over C16 (the VCP capacitor of U2, centred
at x 54.5, y 17.0), so it is printed 2.05 mm lower, at y 14.6, clear of C16 and of the pad."""

_SOCKET_LABEL_Y: float = 14.0
_HEADER_LABEL_Y: float = 31.6
"""y of the part labels: J1's below its last pin and J2's above its first pin, clear of the bodies and of the parts."""

_SOCKET_LABEL_DX: float = -3.65
_HEADER_LABEL_DX: float = -1.4
"""x of the part label from the row of holes: J1's starts left of its row (on the board), J2's ends left of its row."""

_UPDI_LABEL_DX: float = 3.3
"""Offset of the UPDI label centre from the header origin: right of the middle pin, clear of C6."""

_UPDI_HEADER_PITCH: float = 2.54
"""Distance from the J3 origin (pin 1) to its middle pin, where the back label is centred."""

POGO_PAD_NAMES: tuple[str, str, str] = ("UPDI", "GND", "3V3")
"""Names of the J5 pads from left to right as seen from the front."""

_TEST_LABEL_DISTANCE: float = 3.0
"""Distance from a test point centre to the centre of its name when the name lies to its side."""

_TEST_RING_RADIUS: float = 1.01
"""Outer radius of the silkscreen ring of a test point footprint."""

_CONTACT_LABEL_GAP: float = 0.3
"""Gap between a test contact (the ring of a test point, the edge of a J5 pad) and the near end of a name below it. The
names below a pad are rotated by 90 degrees and, mirrored on the back, read downward from the pad (as seen from the back),
so that each is as narrow as a text line is high and the three of J5 fit in the 2.54 mm pad pitch."""

_ROTATED: float = 90.0
"""Rotation of the names below a pad (on the back they read downward as seen from the back)."""

_UPDI_LABEL_Y: float = 32.3
_MCU_REFERENCE_X: float = 24.2
_DRIVER_REFERENCE_Y: float = 5.4
_ADDRESS_LABEL_DX: float = -3.6
_ADDRESS_NOTE_Y: float = 19.6
_BYPASS_LABEL_Y: float = 37.3
_LINK_LABEL_Y: float = 3.7
_BACK_TITLE_X: float = 15.0
_BACK_TITLE_Y: float = 38.0


MARKS: models.MarksPlacement = models.MarksPlacement(
    text_top=base_models.BoardPoint(x=18.9, y=23.3),
    logo_center=base_models.BoardPoint(x=47.4, y=24.9),
    logo_height=6.0,
    layer=models.Layer.FRONT_SILK,
    author_lines=(constants.AUTHOR_NAME, constants.BOARD_DATE, constants.AUTHOR_EMAIL),
)
"""The author lines and the open source hardware logo on the front.

The author lines sit between J1 and U1, in the order name, date, email. The email line (17.4 mm long) is wider than the
space between the pin names of J1 and the left pins of U1 (15 mm), so it is the last line: it runs in the strip above the
capacitors of U4 and U5 and below the lower left pins of U1, from beside the name of J1 pin 5 to just short of U1 pin 9,
with at least 0.4 mm to each. The logo, 6 mm high, sits between U1 and J2, clear of the vias there."""


def texts() -> list[models.TextSpec]:
    """All silkscreen texts."""
    return _front_texts() + _back_texts() + marks.author_texts(MARKS)


def chain_name_anchor(reference: str, number: int) -> driver_models.NameAnchor:
    """Anchor point and justification of the name of pin ``number`` (1 is the top pin) of J1 or J2. J1's names start
    ``CHAIN_NAME_GAP`` right of its row of holes, J2's end ``CHAIN_NAME_GAP`` left of its row, except the name of the last
    pin of J2, which is centred on the row, ``LAST_HEADER_NAME_DROP`` below the pin."""
    row_x = _position(reference).x
    pin_y = placement.chain_pin_y(number)
    if reference == "J1":
        return driver_models.NameAnchor(x=row_x + CHAIN_NAME_GAP, y=pin_y, justify=models.Justify.LEFT)
    if number == constants.CHAIN_PIN_COUNT:
        return driver_models.NameAnchor(
            x=row_x, y=transforms.round_coordinate(pin_y - LAST_HEADER_NAME_DROP), justify=models.Justify.CENTER
        )
    return driver_models.NameAnchor(x=row_x - CHAIN_NAME_GAP, y=pin_y, justify=models.Justify.RIGHT)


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
        position=base_models.BoardPoint(x=x_position, y=y_position),
        layer=layer,
        height=constants.PCB_SILK_TEXT_HEIGHT if large else constants.PCB_SILK_MIN_TEXT_HEIGHT,
        thickness=constants.PCB_SILK_STROKE if large else constants.PCB_SILK_MIN_STROKE,
        horizontal=justify,
        mirrored=layer == models.Layer.BACK_SILK,
        rotation=rotation,
    )


def _position(reference: str) -> driver_models.Placement:
    return next(item for item in placement.placements() if item.reference == reference)


def _front_texts() -> list[models.TextSpec]:
    result = [
        _text(TITLE_TEXT, _TITLE_X, _TITLE_Y, large=True, justify=models.Justify.LEFT),
        _text(BOARD_REVISION_TEXT, _TITLE_X, _REVISION_Y, justify=models.Justify.LEFT),
        _text(SOCKET_LABEL, _position("J1").x + _SOCKET_LABEL_DX, _SOCKET_LABEL_Y, justify=models.Justify.LEFT),
        _text(HEADER_LABEL, _position("J2").x + _HEADER_LABEL_DX, _HEADER_LABEL_Y, justify=models.Justify.RIGHT),
    ]
    result += _chain_texts("J1")
    result += _chain_texts("J2")
    updi = _position(design.UPDI_HEADER_REFERENCE)
    result.append(_text(UPDI_TEXT, updi.x + _UPDI_LABEL_DX, _UPDI_LABEL_Y))
    result.append(_text("U1", _MCU_REFERENCE_X, _position("U1").y + 5.9))
    for driver in design.DRIVERS:
        result.append(_text(driver, _position(driver).x, _DRIVER_REFERENCE_Y))
    return result


def _chain_texts(reference: str) -> list[models.TextSpec]:
    """The pin names of a chain connector, one per pad."""
    result: list[models.TextSpec] = []
    for number, name in enumerate(CHAIN_PIN_NAMES, start=1):
        anchor = chain_name_anchor(reference, number)
        result.append(_text(name, anchor.x, anchor.y, justify=anchor.justify))
    return result


def _contact_text(text: str, style: driver_models.LabelStyle, x_position: float, y_position: float, radius: float) -> models.TextSpec:
    """The back text of a contact name, placed from the contact's centre, the radius of its outline (the ring of a test
    point, the pad edge of J5) and the label style."""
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


def _test_point_texts() -> list[models.TextSpec]:
    """The names of the test points that have one."""
    return [
        _contact_text(point.label, point.label_style, point.x, point.y, _TEST_RING_RADIUS)
        for point in testpoints.test_points()
        if point.label is not None and point.label_style is not None
    ]


def _pogo_texts() -> list[models.TextSpec]:
    """The names of the three pads of J5, each below its pad."""
    origin = _position(design.POGO_REFERENCE)
    return [
        _contact_text(name, driver_models.LabelStyle.BELOW_ROTATED, origin.x + offset, origin.y, constants.DRIVER_POGO_PAD_DIAMETER / 2)
        for name, offset in zip(POGO_PAD_NAMES, parts.pogo_pad_offsets(), strict=True)
    ]


def _back_texts() -> list[models.TextSpec]:
    back = models.Layer.BACK_SILK
    result: list[models.TextSpec] = []
    for index, jumper in enumerate(design.SWITCHED_JUMPERS):
        origin = _position(jumper)
        result.append(_text(f"A{index}", origin.x + _ADDRESS_LABEL_DX, origin.y, back))
    result.append(_text(ADDRESS_TEXT, _position("SJ2").x, _ADDRESS_NOTE_Y, back))
    bypass = _position("SJ4")
    result.append(_text(BYPASS_TEXT, bypass.x, _BYPASS_LABEL_Y, back))
    for pad, center in zip(driver_layout.link_pads(), parts.link_pad_centers(), strict=True):
        result.append(_text(pad.net, center.x, _LINK_LABEL_Y, back))
    result += _test_point_texts() + _pogo_texts()
    updi = _position(design.UPDI_HEADER_REFERENCE)
    result.append(_text(UPDI_BACK_TEXT, updi.x + _UPDI_HEADER_PITCH, _UPDI_LABEL_Y, back))
    result.append(_text(BACK_TITLE, _BACK_TITLE_X, _BACK_TITLE_Y, back))
    result.append(_text(REPOSITORY_TEXT, _REPOSITORY_X, _REPOSITORY_Y, back))
    return result
