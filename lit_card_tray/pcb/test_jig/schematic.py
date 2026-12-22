"""
Schematic of the test jig PCB: one A3 sheet in blocks, connected by global labels.

Left: power input and the DUT power switch with the current sense. Middle: the Pico. Right: the UPDI, logic and I2C
resistors, the output line monitor and the two multiplexers. Bottom: the user interface and the 32 pogo pins.
"""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.schematic import builder
from lit_card_tray.pcb.schematic import models as sch_models
from lit_card_tray.pcb.test_jig import design, parts

PAPER_SIZE: str = "A3"
"""Sheet size."""

GRID: float = builder.GRID

_COLUMNS_PER_ROW: int = 6
_BLOCK_PITCH_X: float = 17
_BLOCK_PITCH_Y: float = 16
_HEADING_RISE: float = 12
"""Distance of a block heading above the first row of its symbols (their reference text lies in between)."""
_POGO_HEADING_RISE: float = 5
_FOOTING_DROP: float = 17
"""Distance of the heading of a multiplexer or the monitor below its symbol."""
_POGO_COLUMNS: int = 11
_POGO_PITCH_X: float = 20
_POGO_PITCH_Y: float = 11
_POGO_ORIGIN: tuple[float, float] = (12, 193)
_PICO_POSITION: tuple[float, float] = (150, 62)
_MONITOR_POSITION: tuple[float, float] = (250, 64)
_MUX_TIED_PINS: tuple[tuple[str, str], ...] = (('8', '7'),)
"""VEE (pin 7) and GND (pin 8) of the multiplexers are both on GND: one wire and one label."""
_POGO_REFERENCE_SHIFT: float = -3.2
"""Vertical move in mm of the reference of a pogo pin, from over the symbol to above it."""
_MUX_A_POSITION: tuple[float, float] = (206, 156)
_MUX_B_POSITION: tuple[float, float] = (290, 156)
_FLAG_POSITION: tuple[float, float] = (134, 16)
_UI_ORIGIN: tuple[float, float] = (100, 100)
_UI_PARTS: tuple[tuple[str, float], ...] = (("R50", 100), ("R51", 117), ("SW1", 134), ("D2", 151), ("D3", 175))
"""The user interface parts and their x; the LEDs with their labels are wider than the pitch of the other blocks."""

_BLOCKS: tuple[tuple[str, tuple[float, float], tuple[str, ...]], ...] = (
    ("POWER IN, DUT POWER SWITCH, CURRENT SENSE", (22, 24), ("J1", "D1", "C1", "Q1", "Q2", "C7", "R16", "R17", "R18", "R19", "R20", "R21", "R22", "R23", "R24")),
    ("DUT LOGIC AND UPDI", (200, 24), ("R1", "R2", "R3", "R4", "R7", "R5", "R6")),
    ("BIAS OF THE OUTPUT LINES", (214, 106), tuple(f"R{number}" for number in range(8, 16))),
    ("MUX A RESISTORS", (12, 128), tuple(f"R{number}" for number in range(25, 34))),
    ("MUX B DIVIDERS", (12, 154), tuple(f"R{number}" for number in range(34, 50))),
    ("DECOUPLING", (12, 100), ("C2", "C3", "C4", "C5", "C6")),
)
"""Block heading, position of its first symbol in grid units, and its references (filled row by row)."""

_ROWS_PER_COLUMN_OVERRIDE: dict[str, int] = {"MUX A RESISTORS": 9, "MUX B DIVIDERS": 8}


def build_schematic(pins_by_symbol: dict[str, list[sch_models.PinGeometry]]) -> sch_models.SchematicSpec:
    """The complete schematic spec; pin lists come from the project library symbols."""
    sheet = _Sheet(pins_by_symbol)
    for heading, origin, references in _BLOCKS:
        sheet.block(heading, origin, references)
    sheet.place(design.PICO, *_PICO_POSITION)
    sheet.place(design.MONITOR, *_MONITOR_POSITION)
    sheet.place(design.MUX_A, *_MUX_A_POSITION, tie_pins=_MUX_TIED_PINS)
    sheet.place(design.MUX_B, *_MUX_B_POSITION, tie_pins=_MUX_TIED_PINS)
    sheet.heading("RASPBERRY PI PICO 2 W", _PICO_POSITION[0] - 12, _PICO_POSITION[1] - 38)
    sheet.heading("OUTPUT LINE MONITOR", _MONITOR_POSITION[0] - 6, _MONITOR_POSITION[1] + _FOOTING_DROP + 5)
    sheet.heading("MULTIPLEXER A (U2)", _MUX_A_POSITION[0] - 6, _MUX_A_POSITION[1] + _FOOTING_DROP)
    sheet.heading("MULTIPLEXER B (U3)", _MUX_B_POSITION[0] - 6, _MUX_B_POSITION[1] + _FOOTING_DROP)
    sheet.heading("USER INTERFACE", _UI_ORIGIN[0] - 2, _UI_ORIGIN[1] - _HEADING_RISE)
    for reference, x_units in _UI_PARTS:
        sheet.place(reference, x_units, _UI_ORIGIN[1])
    sheet.pogo_block()
    for net in design.FLAGGED_NETS:
        sheet.flag(net, *_FLAG_POSITION)
    return sch_models.SchematicSpec(
        project_name=design.BOARD_NAME,
        paper=PAPER_SIZE,
        title_block=sch_models.TitleBlock(
            title=constants.TEST_JIG_TITLE,
            revision=design.BOARD_REVISION,
            company="",
            date="",
            comments=[
                "two analog multiplexers, START button, PASS/FAIL LEDs",
                "5 V supply with current sense, UPDI, I2C, output line monitor,",
                "Programs and tests the driver board through 32 pogo pins:",
            ],
        ),
        symbols=sheet.canvas.symbols,
        wires=sheet.canvas.wires,
        labels=sheet.canvas.labels,
        no_connects=sheet.canvas.no_connects,
        notes=sheet.canvas.notes,
    )


###### PRIVATE ######


def _at(x_units: float, y_units: float) -> base_models.BoardPoint:
    return base_models.BoardPoint(x=x_units * GRID, y=y_units * GRID)


class _Sheet:
    """Lays the blocks out on the sheet."""

    def __init__(self, pins_by_symbol: dict[str, list[sch_models.PinGeometry]]) -> None:
        self.parts = {part.reference: part for part in design.parts()}
        self.canvas = builder.SheetBuilder(pins_by_symbol, design.net_of_pin(), set(design.no_connects()))
        self._flag_count = 0

    def place(
        self,
        reference: str,
        x_units: float,
        y_units: float,
        rotation: int = 0,
        tie_pins: tuple[tuple[str, str], ...] = (),
    ) -> sch_models.SymbolInstance:
        """Place a part of the design table; ``tie_pins`` are pairs of pins on one net joined by a wire under one label."""
        part = self.parts[reference]
        fields = [pcb_models.FieldSpec(name="MPN", value=part.mpn)] if part.mpn else []
        return self.canvas.place(
            builder.SymbolRequest(
                reference=reference,
                value=part.value,
                symbol=part.symbol,
                footprint=f"{constants.PCB_LIBRARY_NAME}:{part.footprint}",
                position=_at(x_units, y_units),
                rotation=rotation,
                fields=fields,
                dnp=part.dnp,
                in_bom=part.assembled,
                tie_pins=list(tie_pins),
            )
        )

    def block(self, heading: str, origin: tuple[float, float], references: tuple[str, ...]) -> None:
        """A heading and the references below it in rows."""
        per_row = _ROWS_PER_COLUMN_OVERRIDE.get(heading, _COLUMNS_PER_ROW)
        self.heading(heading, origin[0] - 2, origin[1] - _HEADING_RISE)
        for index, reference in enumerate(references):
            row, column = divmod(index, per_row)
            self.place(reference, origin[0] + column * _BLOCK_PITCH_X, origin[1] + row * _BLOCK_PITCH_Y)

    def pogo_block(self) -> None:
        """The 32 pogo pins in rows of eight."""
        self.heading("POGO PINS (P1 TO P29: TP1 TO TP29 OF THE DRIVER BOARD, P30 TO P32: J5 PADS 1 TO 3)", _POGO_ORIGIN[0] - 2, _POGO_ORIGIN[1] - _POGO_HEADING_RISE)
        for index in range(design.POGO_COUNT):
            row, column = divmod(index, _POGO_COLUMNS)
            instance = self.place(f"P{index + 1}", _POGO_ORIGIN[0] + column * _POGO_PITCH_X, _POGO_ORIGIN[1] + row * _POGO_PITCH_Y, 90)
            position = instance.reference_position
            instance.reference_position = base_models.BoardPoint(x=position.x, y=position.y + _POGO_REFERENCE_SHIFT)

    def flag(self, net: str, x_units: float, y_units: float) -> None:
        """Place a power flag that drives ``net``."""
        self._flag_count += 1
        self.canvas.place(
            builder.SymbolRequest(
                reference=f"#FLG{self._flag_count:02d}",
                value=parts.POWER_FLAG_SYMBOL,
                symbol=parts.POWER_FLAG_SYMBOL,
                footprint="",
                position=_at(x_units + 12 * (self._flag_count - 1), y_units),
                nets={"1": net},
                in_bom=False,
                on_board=False,
            )
        )

    def heading(self, text: str, x_units: float, y_units: float) -> None:
        """A block heading."""
        point = _at(x_units, y_units)
        self.canvas.note(text, point.x, point.y)
