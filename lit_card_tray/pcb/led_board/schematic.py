"""
Schematic of the LED board.

Layout: one column per card slot (12 columns), three rows, each cell an LED
above its series resistor. Each column's anode rail (left) and cathode rail
(right) are wires that end in global labels naming the charlieplex line. The
two pad rows (eight pads at the back end, four at the front end) are drawn at the left and right with labelled stubs.
"""

import itertools

import pydantic

from lit_card_tray import constants
from lit_card_tray.layout import board
from lit_card_tray import models as base_models
from lit_card_tray.pcb import models
from lit_card_tray.pcb.led_board import names
from lit_card_tray.pcb.schematic import models as sch_models
from lit_card_tray.pcb.schematic import symbols

BOARD_TITLE: str = "Card LED row board"
"""Title of the schematic."""

PAPER_SIZE: str = "A3"
"""Sheet size; the 12-column grid does not fit smaller sheets at a readable scale."""

GRID: float = 1.27
"""Schematic grid (KiCad's default connection grid)."""

_COLUMN_PITCH: float = 20 * GRID
_ROW_PITCH: float = 20 * GRID
_RAIL_OFFSET: float = 6 * GRID
_LABEL_STUB: float = 2 * GRID
_PIN_LINK_GAP: float = 2 * GRID
_FIRST_COLUMN_X: float = 60 * GRID
_FIRST_ROW_TOP_Y: float = 60 * GRID
_TEXT_OFFSET_X: float = 2 * GRID
_FIELD_LINE_HEIGHT: float = 1 * GRID
_CONNECTOR_STUB: float = 4 * GRID
_LEFT_CONNECTOR_X: float = 32 * GRID
_RIGHT_CONNECTOR_X: float = 304 * GRID
_CONNECTOR_CENTER_Y: float = 80 * GRID
_NOTE_Y: float = 120 * GRID
_NOTE_X: float = 12 * GRID
_ANODE_LABEL_ROTATION: int = 180
_CATHODE_LABEL_ROTATION: int = 0
_LED_ROTATION: int = 90
_DATE: str = ""
_COMPANY: str = ""


def build_schematic(
    led_symbol_pins: list[sch_models.PinGeometry],
    resistor_symbol_pins: list[sch_models.PinGeometry],
    back_end_symbol_pins: list[sch_models.PinGeometry],
    front_end_symbol_pins: list[sch_models.PinGeometry],
) -> sch_models.SchematicSpec:
    """The complete schematic spec; pin lists come from the project library symbols."""
    builder = _Builder(led_symbol_pins, resistor_symbol_pins)
    for group in board.charlieplex_groups():
        builder.add_column(group)
    builder.add_connector(
        _Connector(
            reference=names.BACK_END_CONNECTOR,
            symbol=names.BACK_END_SYMBOL,
            footprint=names.BACK_END_FOOTPRINT,
            value="BACK END (DRIVER)",
            pins=back_end_symbol_pins,
            nets=constants.BACK_END_PAD_NAMES,
            column_x=_LEFT_CONNECTOR_X,
        )
    )
    builder.add_connector(
        _Connector(
            reference=names.FRONT_END_CONNECTOR,
            symbol=names.FRONT_END_SYMBOL,
            footprint=names.FRONT_END_FOOTPRINT,
            value="FRONT END (SEAM)",
            pins=front_end_symbol_pins,
            nets=constants.FRONT_END_PAD_NAMES,
            column_x=_RIGHT_CONNECTOR_X,
        )
    )
    return sch_models.SchematicSpec(
        project_name=names.BOARD_NAME,
        paper=PAPER_SIZE,
        title_block=sch_models.TitleBlock(
            title=BOARD_TITLE,
            revision=names.BOARD_REVISION,
            company=_COMPANY,
            date=_DATE,
            comments=[
                "Two boards per card row, joined across the seam by four solder links on the back",
                f"{constants.SLOTS_PER_BOARD} slots x {constants.LEDS_PER_SLOT} LEDs, charlieplexed on L0-L3",
            ],
        ),
        symbols=builder.symbols,
        wires=builder.wires,
        junctions=builder.junctions,
        labels=builder.labels,
        notes=[_addressing_note()],
    )


###### PRIVATE ######


class _Connector(pydantic.BaseModel):
    """One pad row of the board as it is drawn in the schematic."""

    reference: str
    symbol: str
    footprint: str
    value: str
    pins: list[sch_models.PinGeometry]
    nets: tuple[str, ...]
    """Net on each pin, in pin order."""
    column_x: float


class _Builder:
    """Accumulates schematic items while the columns and connectors are laid out."""

    def __init__(
        self,
        led_pins: list[sch_models.PinGeometry],
        resistor_pins: list[sch_models.PinGeometry],
    ) -> None:
        self.led_pins = led_pins
        self.resistor_pins = resistor_pins
        self.symbols: list[sch_models.SymbolInstance] = []
        self.wires: list[sch_models.Wire] = []
        self.junctions: list[base_models.BoardPoint] = []
        self.labels: list[sch_models.GlobalLabel] = []

    def add_column(self, group: base_models.CharlieplexGroup) -> None:
        """One slot: three LED/resistor cells between an anode rail and a cathode rail."""
        column_x = _FIRST_COLUMN_X + group.slot_index * _COLUMN_PITCH
        anode_ends: list[float] = []
        cathode_ends: list[float] = []
        for led_index in range(constants.LEDS_PER_SLOT):
            top_y = _FIRST_ROW_TOP_Y + led_index * _ROW_PITCH
            anode_y, cathode_y = self._add_cell(group.slot_index, led_index, column_x, top_y)
            anode_ends.append(anode_y)
            cathode_ends.append(cathode_y)
        self._add_rail(column_x - _RAIL_OFFSET, column_x, anode_ends, group.anode_line, _ANODE_LABEL_ROTATION)
        self._add_rail(column_x + _RAIL_OFFSET, column_x, cathode_ends, group.cathode_line, _CATHODE_LABEL_ROTATION)

    def add_connector(self, connector: _Connector) -> None:
        """A pad row with a labelled stub on each of its pins."""
        column_x = connector.column_x
        origin = base_models.BoardPoint(x=column_x, y=_CONNECTOR_CENTER_Y)
        self.symbols.append(
            sch_models.SymbolInstance(
                reference=connector.reference,
                library_symbol=connector.symbol,
                value=connector.value,
                position=origin,
                footprint=names.lib_id(connector.footprint),
                reference_position=base_models.BoardPoint(x=column_x + _TEXT_OFFSET_X, y=_CONNECTOR_CENTER_Y - 12 * GRID),
                value_position=base_models.BoardPoint(
                    x=column_x + _TEXT_OFFSET_X, y=_CONNECTOR_CENTER_Y - 12 * GRID + 2 * GRID
                ),
                in_bom=False,
            )
        )
        for pin in connector.pins:
            end = symbols.sheet_position(pin, origin, 0)
            net = connector.nets[int(pin.number) - 1]
            stub_end = base_models.BoardPoint(x=end.x - _CONNECTOR_STUB, y=end.y)
            self.wires.append(sch_models.Wire(start=end, end=stub_end))
            self.labels.append(sch_models.GlobalLabel(text=net, position=stub_end, rotation=_ANODE_LABEL_ROTATION))

    def _add_cell(self, slot_index: int, led_index: int, column_x: float, top_y: float) -> tuple[float, float]:
        """Place one LED above its resistor; return the sheet y of the anode and cathode line connections."""
        led_origin = base_models.BoardPoint(x=column_x, y=0.0)
        anode_pin = _pin(self.led_pins, names.LED_ANODE_PIN)
        cathode_pin = _pin(self.led_pins, names.LED_CATHODE_PIN)
        anode_offset = symbols.sheet_position(anode_pin, led_origin, _LED_ROTATION).y
        cathode_offset = symbols.sheet_position(cathode_pin, led_origin, _LED_ROTATION).y
        led_y = top_y - anode_offset
        led_cathode_y = led_y + cathode_offset
        inner_pin = _pin(self.resistor_pins, names.RESISTOR_INNER_PIN)
        outer_pin = _pin(self.resistor_pins, names.RESISTOR_OUTER_PIN)
        inner_offset = symbols.sheet_position(inner_pin, led_origin, 0).y
        outer_offset = symbols.sheet_position(outer_pin, led_origin, 0).y
        resistor_y = led_cathode_y + _PIN_LINK_GAP - inner_offset
        self._add_symbol(names.led_reference(slot_index, led_index), names.LED_SYMBOL, constants.LED_BOARD_LED_VALUE,
                         names.lib_id(names.LED_FOOTPRINT), column_x, led_y, _LED_ROTATION, constants.LED_BOARD_LED_LCSC)
        self._add_symbol(names.resistor_reference(slot_index, led_index), names.RESISTOR_SYMBOL,
                         constants.LED_BOARD_RESISTOR_VALUE, names.lib_id(names.RESISTOR_FOOTPRINT), column_x,
                         resistor_y, 0, constants.LED_BOARD_RESISTOR_LCSC)
        self.wires.append(
            sch_models.Wire(
                start=base_models.BoardPoint(x=column_x, y=led_cathode_y),
                end=base_models.BoardPoint(x=column_x, y=resistor_y + inner_offset),
            )
        )
        return top_y, resistor_y + outer_offset

    def _add_symbol(
        self, reference: str, symbol: str, value: str, footprint: str, column_x: float, y_position: float,
        rotation: int, lcsc: str,
    ) -> None:
        self.symbols.append(
            sch_models.SymbolInstance(
                reference=reference,
                library_symbol=symbol,
                value=value,
                position=base_models.BoardPoint(x=column_x, y=y_position),
                rotation=rotation,
                footprint=footprint,
                fields=[models.FieldSpec(name="LCSC", value=lcsc)],
                reference_position=base_models.BoardPoint(
                    x=column_x + _TEXT_OFFSET_X, y=y_position - _FIELD_LINE_HEIGHT
                ),
                value_position=base_models.BoardPoint(x=column_x + _TEXT_OFFSET_X, y=y_position + _FIELD_LINE_HEIGHT),
            )
        )

    def _add_rail(self, rail_x: float, column_x: float, pin_ys: list[float], line: str, label_rotation: int) -> None:
        """Horizontal link from each pin to the rail, the rail segments, and the labelled stub."""
        for pin_y in pin_ys:
            self.wires.append(
                sch_models.Wire(
                    start=base_models.BoardPoint(x=column_x, y=pin_y), end=base_models.BoardPoint(x=rail_x, y=pin_y)
                )
            )
        for upper, lower in itertools.pairwise(pin_ys):
            self.wires.append(
                sch_models.Wire(
                    start=base_models.BoardPoint(x=rail_x, y=upper), end=base_models.BoardPoint(x=rail_x, y=lower)
                )
            )
        stub_y = pin_ys[0] if label_rotation == _ANODE_LABEL_ROTATION else pin_ys[-1]
        direction = -1.0 if label_rotation == _ANODE_LABEL_ROTATION else 1.0
        stub_end = base_models.BoardPoint(x=rail_x + direction * _LABEL_STUB, y=stub_y)
        self.wires.append(sch_models.Wire(start=base_models.BoardPoint(x=rail_x, y=stub_y), end=stub_end))
        self.labels.append(sch_models.GlobalLabel(text=line, position=stub_end, rotation=label_rotation))
        junction_ys = pin_ys[1:-1] + [stub_y]
        for junction_y in sorted(set(junction_ys)):
            self.junctions.append(base_models.BoardPoint(x=rail_x, y=junction_y))


def _pin(pins: list[sch_models.PinGeometry], number: str) -> sch_models.PinGeometry:
    for pin in pins:
        if pin.number == number:
            return pin
    raise KeyError(f"symbol has no pin {number}")


def _addressing_note() -> sch_models.TextNote:
    lines = [
        "Charlieplex addressing",
        "The four lines L0-L3 come from four driver pins. To light a slot, drive its anode line high,",
        "its cathode line low, and leave the other two lines high-impedance. The 12 slots use the",
        "12 ordered (anode, cathode) line pairs; the 3 LEDs of a slot (each with its own 100R resistor)",
        "are in parallel between those two lines.",
    ]
    by_anode: dict[str, list[base_models.CharlieplexGroup]] = {}
    for group in board.charlieplex_groups():
        by_anode.setdefault(group.anode_line, []).append(group)
    for anode, groups in by_anode.items():
        slots = ", ".join(
            f"slot {group.slot_index + 1} (cathode {group.cathode_line})" for group in groups
        )
        lines.append(f"Anode {anode}: {slots}")
    lines.append(
        "P0-P3 run on the back layer from J1 (back end, driver end) to J2 (front end, seam end). Each steps one pad "
        "pitch near the front end, so that pad P_k of J2 lies at the y of L_k and faces the L_k pad of the next board."
    )
    return sch_models.TextNote(
        text="\n".join(lines), position=base_models.BoardPoint(x=_NOTE_X, y=_NOTE_Y)
    )
