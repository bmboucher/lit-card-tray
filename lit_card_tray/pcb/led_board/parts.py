"""Library parts of the LED board: copies of KiCad standard parts and the three custom footprints."""

from lit_card_tray import constants
from lit_card_tray.layout import board
from lit_card_tray import models as base_models
from lit_card_tray.pcb import models, mounting, transforms
from lit_card_tray.pcb.led_board import names

EDGE_FOOTPRINT_DESCRIPTION: str = (
    "Row of rectangular SMD solder pads on the back copper only (mask opening, no paste) along one short edge "
    "of the LED board; the footprint is placed on the back side"
)

_COURTYARD_WIDTH: float = 0.05
_COURTYARD_MARGIN: float = 0.25
_FAB_TEXT_HEIGHT: float = 1.0
_FAB_TEXT_THICKNESS: float = 0.15
_TEXT_OFFSET: float = 2.0
_EDGE_PAD_LAYERS: list[models.Layer] = [models.Layer.FRONT_COPPER, models.Layer.FRONT_MASK]
"""Pad layers of the edge footprints; the footprints are placed flipped to the back side, so these become the back layers."""

_EDGE_FOOTPRINT_NAMES: dict[base_models.PadEdge, str] = {
    base_models.PadEdge.BACK: names.BACK_END_FOOTPRINT,
    base_models.PadEdge.FRONT: names.FRONT_END_FOOTPRINT,
}


def library_parts() -> models.LibraryParts:
    """Everything the LED board needs in the project library."""
    return models.LibraryParts(
        symbols=[
            models.PartSource(library="Device", name=names.LED_SYMBOL),
            models.PartSource(library="Device", name=names.RESISTOR_SYMBOL),
            models.PartSource(library="Connector_Generic", name=names.BACK_END_SYMBOL),
            models.PartSource(library="Connector_Generic", name=names.FRONT_END_SYMBOL),
        ],
        footprints=[
            models.PartSource(library="LED_SMD", name=names.LED_FOOTPRINT),
            models.PartSource(library="Resistor_SMD", name=names.RESISTOR_FOOTPRINT),
        ],
        custom_footprints=[
            _edge_footprint(base_models.PadEdge.BACK),
            _edge_footprint(base_models.PadEdge.FRONT),
            mounting.footprint(),
        ],
    )


def edge_footprint_name(edge: base_models.PadEdge) -> str:
    """Name of the footprint of the pad row at a short edge of the board."""
    return _EDGE_FOOTPRINT_NAMES[edge]


def edge_connector_origin_x(edge: base_models.PadEdge) -> float:
    """Board frame x of the origin of an edge pad footprint (the board edge it sits on)."""
    return 0.0 if edge == base_models.PadEdge.BACK else constants.LED_BOARD_LENGTH


def edge_pads_of(edge: base_models.PadEdge) -> list[base_models.EdgePad]:
    """The pads of one edge in pad-number order (pad 1 first, from +y to -y)."""
    return [pad for pad in board.edge_pads() if pad.edge == edge]


def pass_step_x(net: str) -> float:
    """x where the lane of a P line leaves its own y: the front-end pad centre minus the height of the 45 degree step
    (one pad pitch, the distance from the line's back-end pad row to its front-end pad row)."""
    own_y = constants.EDGE_PAD_Y_POSITIONS[constants.BACK_END_PAD_NAMES.index(net)]
    front_pad = next(pad for pad in edge_pads_of(base_models.PadEdge.FRONT) if pad.net == net)
    return board.edge_pad_x_span(base_models.PadEdge.FRONT).center - abs(front_pad.y - own_y)


###### PRIVATE ######


def _edge_footprint(edge: base_models.PadEdge) -> models.FootprintSpec:
    pads_of_edge = edge_pads_of(edge)
    span = board.edge_pad_x_span(edge)
    origin_x = edge_connector_origin_x(edge)
    pads = [
        models.PadSpec(
            name=str(number),
            kind=models.PadKind.SMD,
            shape=models.PadShape.RECT,
            # Placed on the back side, local y is mirrored into board y.
            position=transforms.rounded_point(span.center - origin_x, -pad.y),
            size=base_models.BoardPoint(x=span.length, y=constants.EDGE_PAD_WIDTH),
            layers=_EDGE_PAD_LAYERS,
        )
        for number, pad in enumerate(pads_of_edge, start=1)
    ]
    half_width = max(abs(pad.y) for pad in pads_of_edge) + constants.EDGE_PAD_WIDTH / 2 + _COURTYARD_MARGIN
    courtyard = models.RectShape(
        layer=models.Layer.FRONT_COURTYARD,
        width=_COURTYARD_WIDTH,
        corner_a=transforms.rounded_point(span.start - origin_x - _COURTYARD_MARGIN, -half_width),
        corner_b=transforms.rounded_point(span.end - origin_x + _COURTYARD_MARGIN, half_width),
    )
    return models.FootprintSpec(
        name=edge_footprint_name(edge),
        description=EDGE_FOOTPRINT_DESCRIPTION,
        tags="solder pads edge",
        kind=models.FootprintKind.SMD,
        pads=pads,
        shapes=[courtyard],
        reference_position=transforms.rounded_point(span.center - origin_x, half_width + _TEXT_OFFSET),
        reference_layer=models.Layer.FRONT_FAB,
        value_position=transforms.rounded_point(span.center - origin_x, -half_width - _TEXT_OFFSET),
        text_height=_FAB_TEXT_HEIGHT,
        text_thickness=_FAB_TEXT_THICKNESS,
        exclude_from_bom=True,
        exclude_from_pos_files=True,
    )
