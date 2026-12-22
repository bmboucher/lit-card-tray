"""
Silkscreen texts of the LED board.

The front silkscreen has room only in the two end zones beside the first and last cavity (the rest of the front
face is under the LED cavities, which stay clear). The back face is against the box floor and carries the title,
the slot numbers and the names of the solder pads; its texts are mirrored so that they read correctly from the back.
"""

from lit_card_tray import constants
from lit_card_tray.layout import board as board_layout
from lit_card_tray import models as base_models
from lit_card_tray.pcb import marks, models
from lit_card_tray.pcb.led_board import names, parts

BOARD_TITLE: str = "LIT CARD LED ROW"
"""Silkscreen title."""

BOARD_REVISION_TEXT: str = f"rev {names.BOARD_REVISION}"
"""Silkscreen revision."""

TO_DRIVER_TEXT: str = "TO DRIVER"
"""Label of the eight-pad end (J1): it points toward the driver board. Both boards of a row lie the same way round, so
the label is true for each of them."""

TO_FRONT_TEXT: str = "TO FRONT"
"""Label of the four-pad end (J2): it points toward the front of the row (the seam to the next board, if any)."""

MARKS: models.MarksPlacement = models.MarksPlacement(
    text_top=base_models.BoardPoint(x=36.0, y=-17.5), logo_center=base_models.BoardPoint(x=84.0, y=-20.0), logo_height=8.0
)
"""The author lines and the open source hardware logo on the back."""

QUARTER_TURN: float = 90.0
"""Rotation of the texts that read along the board's y axis."""

END_TEXT_X: float = 1.5
"""x of the centre line of the texts of the back end zone (the zone is the first 2.9 mm of the board)."""

SLOT_NUMBER_Y: float = 14.0
"""y of the slot numbers on the back silkscreen."""

TITLE_CENTER: tuple[float, float] = (36.0, -14.0)
"""Position of the title line on the back silkscreen."""

END_LABEL_Y: float = 20.0
"""y of the end labels on the back silkscreen (clear of the rows of pads)."""

REVISION_FRONT_Y: float = 20.0
"""y of the revision on the front silkscreen of the back end zone."""

PAD_NAME_GAP: float = 0.45
"""Distance between a pad and the name printed beside it."""

PAD_NAME_ADVANCE: float = 1.05
"""Width of one character of a pad name (including its margin), used to place the text beside its pad."""

VIA_NAME_GAP: float = 0.25
"""Distance kept between a pad name and the copper of a via in its row."""

LANE_NAME_RISE: float = 1.0
"""Height of the centre of a front-end pad name above the lane of its own line. The text then lies on the edge of its
own lane and clear of the lane of the line above (the lanes are one pad pitch apart)."""

STEP_NAME_GAP: float = 0.5
"""Distance between a front-end pad name and the point where the lane of its line starts to step toward the pad."""


def silk_texts() -> list[models.TextSpec]:
    """Every silkscreen text of the board."""
    return _front_texts() + _back_texts() + marks.author_texts(MARKS)


def pad_name_position(edge: base_models.PadEdge, pad: base_models.EdgePad) -> base_models.BoardPoint:
    """Centre of the name of a pad. A back-end name lies beside its pad in the pad's row, moved further in if a via of
    that row is in the way. A front-end name (the front end has no room in its row, where the lane of the line of the
    same number ends at a via) lies just above the lane of its own line, short of the point where that lane steps
    toward the pad."""
    width = len(pad.net) * PAD_NAME_ADVANCE
    if edge == base_models.PadEdge.FRONT:
        own_y = constants.EDGE_PAD_Y_POSITIONS[constants.BACK_END_PAD_NAMES.index(pad.net)]
        center_x = parts.pass_step_x(pad.net) - STEP_NAME_GAP - width / 2
        return base_models.BoardPoint(x=center_x, y=own_y + LANE_NAME_RISE)
    near = board_layout.edge_pad_x_span(edge).end + PAD_NAME_GAP
    in_row = sorted(via_x for via_x, via_y in _rail_vias() if abs(via_y - pad.y) < constants.EDGE_PAD_PITCH / 2)
    reach = constants.VIA_DIAMETER / 2 + VIA_NAME_GAP
    for via_x in in_row:
        if near < via_x + reach and via_x - reach < near + width:
            near = via_x + reach
    return base_models.BoardPoint(x=near + width / 2, y=pad.y)


###### PRIVATE ######


def _rail_vias() -> list[tuple[float, float]]:
    """(x, y) of every rail via: on each rail, at the y of the lane of its line."""
    points: list[tuple[float, float]] = []
    for group in board_layout.charlieplex_groups():
        for line, rail_x in (
            (group.anode_line, board_layout.anode_rail_x(group.slot_index)),
            (group.cathode_line, board_layout.cathode_rail_x(group.slot_index)),
        ):
            points.append((rail_x, constants.EDGE_PAD_Y_POSITIONS[constants.BACK_END_PAD_NAMES.index(line)]))
    return points


def _text(
    text: str,
    x_position: float,
    y_position: float,
    layer: models.Layer,
    *,
    height: float = constants.PCB_SILK_TEXT_HEIGHT,
    rotation: float = 0.0,
) -> models.TextSpec:
    return models.TextSpec(
        text=text,
        position=base_models.BoardPoint(x=x_position, y=y_position),
        layer=layer,
        height=height,
        thickness=constants.PCB_SILK_STROKE if height > constants.PCB_SILK_MIN_TEXT_HEIGHT else constants.PCB_SILK_MIN_STROKE,
        rotation=rotation,
        mirrored=layer == models.Layer.BACK_SILK,
    )


def _front_texts() -> list[models.TextSpec]:
    front = models.Layer.FRONT_SILK
    seam_x = constants.LED_BOARD_LENGTH - END_TEXT_X
    return [
        _text(TO_DRIVER_TEXT, END_TEXT_X, 0.0, front, rotation=QUARTER_TURN),
        _text(BOARD_REVISION_TEXT, END_TEXT_X, REVISION_FRONT_Y, front, rotation=QUARTER_TURN),
        _text(TO_FRONT_TEXT, seam_x, 0.0, front, rotation=QUARTER_TURN),
    ]


def _back_texts() -> list[models.TextSpec]:
    back = models.Layer.BACK_SILK
    seam_x = constants.LED_BOARD_LENGTH - END_TEXT_X
    title_x, title_y = TITLE_CENTER
    texts = [
        _text(f"{BOARD_TITLE} {BOARD_REVISION_TEXT}", title_x, title_y, back),
        _text(TO_DRIVER_TEXT, END_TEXT_X, END_LABEL_Y, back, rotation=QUARTER_TURN),
        _text(TO_FRONT_TEXT, seam_x, END_LABEL_Y, back, rotation=QUARTER_TURN),
    ]
    texts += [
        _text(str(slot_index + 1), board_layout.led_site_x(slot_index), SLOT_NUMBER_Y, back)
        for slot_index in range(constants.SLOTS_PER_BOARD)
    ]
    for edge in (base_models.PadEdge.BACK, base_models.PadEdge.FRONT):
        for pad in parts.edge_pads_of(edge):
            position = pad_name_position(edge, pad)
            texts.append(_text(pad.net, position.x, position.y, back, height=constants.PCB_SILK_MIN_TEXT_HEIGHT))
    return texts
