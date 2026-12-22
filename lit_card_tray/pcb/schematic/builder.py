"""
Helper that places symbols on a sheet and connects their pins with global labels.

Every connected pin gets a global label at its connection point, pointing away
from the symbol (vertical pins get a short wire stub and a horizontal label, so
all text reads left to right). Pins without a net must be listed as no-connects
and get a no-connect flag; any other pin without a net is an error.
"""

import pydantic

from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.schematic import models, symbols

GRID: float = 1.27
"""KiCad's default connection grid."""

STUB_LENGTH: float = 2 * GRID
"""Wire stub between a vertical pin and its horizontal label."""

_FULL_TURN: int = 360
_HALF_TURN: int = 180
_QUARTER_TURN: int = 90
_REFERENCE_GAP: float = 3.5 * GRID
_VALUE_GAP: float = 2.0 * GRID


class PinError(ValueError):
    """A symbol pin has neither a net nor a no-connect flag."""


class SymbolRequest(pydantic.BaseModel):
    """What the builder needs to know to place one symbol."""

    reference: str
    value: str
    symbol: str
    footprint: str
    position: base_models.BoardPoint
    rotation: int = 0
    fields: list[pcb_models.FieldSpec] = []
    dnp: bool = False
    in_bom: bool = True
    on_board: bool = True
    nets: dict[str, str] = {}
    """Nets for pins that are not in the netlist table (power flags), by pin number."""
    tie_pins: list[tuple[str, str]] = []
    """Pairs of pins on one net whose connection points are wired together; only the first of each pair gets a label."""
    long_stub_pins: list[str] = []
    """Pins that leave upwards whose label stub is twice as long, so that labels of neighbouring pins do not overlap."""
    text_lift: float = 0.0
    """Extra distance of the reference and value text above the pins, for symbols whose body reaches above them."""
    label_pins: bool = True
    """False if the caller wires the pins itself."""


def _top_label_height(pins: list[models.PinGeometry], request: SymbolRequest) -> float:
    """How far label stubs of pins that leave the symbol upwards reach above the pin ends."""
    upwards = request.label_pins and any(
        int(pin.angle + _HALF_TURN + request.rotation) % _FULL_TURN == _QUARTER_TURN for pin in pins
    )
    if not upwards:
        return 0.0
    return STUB_LENGTH * (2 if request.long_stub_pins else 1)


class SheetBuilder:
    """Accumulates the items of one schematic sheet."""

    def __init__(
        self,
        pins_by_symbol: dict[str, list[models.PinGeometry]],
        net_of_pin: dict[str, str],
        no_connect_pins: set[str],
    ) -> None:
        self.pins_by_symbol = pins_by_symbol
        self.net_of_pin = net_of_pin
        self.no_connect_pins = no_connect_pins
        self.symbols: list[models.SymbolInstance] = []
        self.wires: list[models.Wire] = []
        self.labels: list[models.GlobalLabel] = []
        self.no_connects: list[models.NoConnect] = []
        self.notes: list[models.TextNote] = []

    def place(self, request: SymbolRequest) -> models.SymbolInstance:
        """Add a symbol and label its pins; returns the instance."""
        pins = self.pins_by_symbol[request.symbol]
        positions = {pin.number: symbols.sheet_position(pin, request.position, request.rotation) for pin in pins}
        top_left_x = min(point.x for point in positions.values())
        top_y = min(point.y for point in positions.values()) - (_top_label_height(pins, request))
        instance = models.SymbolInstance(
            reference=request.reference,
            library_symbol=request.symbol,
            value=request.value,
            position=request.position,
            rotation=request.rotation,
            footprint=request.footprint,
            fields=request.fields,
            reference_position=base_models.BoardPoint(x=top_left_x, y=top_y - _REFERENCE_GAP - request.text_lift),
            value_position=base_models.BoardPoint(x=top_left_x, y=top_y - _VALUE_GAP - request.text_lift),
            in_bom=request.in_bom,
            on_board=request.on_board,
            dnp=request.dnp,
        )
        self.symbols.append(instance)
        tied = {second for _, second in request.tie_pins}
        for first, second in request.tie_pins:
            self.wires.append(models.Wire(start=positions[first], end=positions[second]))
        if request.label_pins:
            for pin in pins:
                if pin.number not in tied:
                    self._connect_pin(request, pin, positions[pin.number])
        return instance

    def note(self, text: str, x_position: float, y_position: float) -> None:
        """Add a text note."""
        self.notes.append(models.TextNote(text=text, position=base_models.BoardPoint(x=x_position, y=y_position)))

    def _connect_pin(self, request: SymbolRequest, pin: models.PinGeometry, position: base_models.BoardPoint) -> None:
        key = f"{request.reference}.{pin.number}"
        net = request.nets.get(pin.number) or self.net_of_pin.get(key)
        if net is not None:
            self._label(
                position,
                net,
                int((pin.angle + _HALF_TURN + request.rotation) % _FULL_TURN),
                STUB_LENGTH * (2 if pin.number in request.long_stub_pins else 1),
            )
        elif key in self.no_connect_pins:
            self.no_connects.append(models.NoConnect(position=position))
        else:
            raise PinError(f"{key} ({pin.name}) has no net and no no-connect flag")

    def _label(self, position: base_models.BoardPoint, net: str, outward: int, stub: float) -> None:
        if outward in (0, _HALF_TURN):
            self.labels.append(models.GlobalLabel(text=net, position=position, rotation=outward))
            return
        direction = -1.0 if outward == _QUARTER_TURN else 1.0
        end = base_models.BoardPoint(x=position.x, y=position.y + direction * stub)
        self.wires.append(models.Wire(start=position, end=end))
        self.labels.append(models.GlobalLabel(text=net, position=end, rotation=0))
