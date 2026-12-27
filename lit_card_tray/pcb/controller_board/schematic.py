"""Schematic of the controller board: one A3 sheet in blocks, connected by global labels."""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.controller_board import design, parts, testpoints
from lit_card_tray.pcb.schematic import builder
from lit_card_tray.pcb.schematic import models as sch_models

BOARD_TITLE: str = "Card row controller"
"""Title of the schematic."""

PAPER_SIZE: str = "A3"
"""Sheet size."""

GRID: float = builder.GRID

_HORIZONTAL: int = 90
"""Rotation that lays a vertical two-pin symbol along x with pin 1 at the left."""

_PASSIVE_TEXT_LIFT: float = 1.5 * GRID
_FLAG_NETS: tuple[str, ...] = ("GND", "+5V", "VIN_LDO")
"""Nets driven by no power output pin; each gets a power flag."""

_BLOCKS: tuple[tuple[str, float, float, tuple[str, ...], int], ...] = (
    ("5 V INPUT AND LOAD SWITCH", 14, 20, ("C1", "C2", "R3", "C10", "Q1", "Q2", "R5", "R4", "C5"), 2),
    ("SWITCHED RAIL", 90, 20, ("C8", "C9", "R6", "R11", "R12", "J2"), 2),
    ("LOGIC SUPPLY", 14, 118, ("R1", "C3", "U2", "C4", "C6", "C7"), 2),
    ("BUS AND STATUS LED", 244, 20, ("R7", "R8", "R9", "D1"), 2),
    ("CHARGER AND BATTERY SENSE", 244, 62, ("R14", "R16", "C12", "R17", "R18", "C14"), 3),
    ("DECK: BUTTON AND LIGHT SENSOR", 244, 110, ("R13", "C11", "R10", "C13", "R15"), 2),
    ("SLOT COUNT JUMPERS", 244, 178, tuple(reference for reference, _, _ in design.COUNT_JUMPERS), 4),
    ("WIRE HOLES AND POGO PADS", 286, 146, (design.POGO_REFERENCE, design.WIRE_HOLES_REFERENCE), 2),
    ("TEST PADS", 14, 178, tuple(point.reference for point in testpoints.test_points()), 10),
)
"""Block heading, position of its first symbol in grid units, references and symbols per row."""

_WIDE_PITCH_BLOCKS: dict[str, float] = {"CHARGER AND BATTERY SENSE": 28, "DECK: BUTTON AND LIGHT SENSOR": 28}
"""Column pitch of the blocks whose neighbours carry long net labels on the sides that face each other."""

_BLOCK_PITCH_X: float = 22
_BLOCK_PITCH_Y: float = 18
_HEADING_RISE: float = 10
_MCU_POSITION: tuple[float, float] = (166, 70)
_FLAG_ORIGIN: tuple[float, float] = (96, 140)


def build_schematic(pins_by_symbol: dict[str, list[sch_models.PinGeometry]]) -> sch_models.SchematicSpec:
    """The complete schematic spec; pin lists come from the project library symbols."""
    sheet = _Sheet(pins_by_symbol)
    for heading, x_units, y_units, references, per_row in _BLOCKS:
        sheet.block(heading, (x_units, y_units), references, per_row)
    sheet.heading("MCU", _MCU_POSITION[0] - 22, _MCU_POSITION[1] - 52)
    sheet.place(design.MCU_REFERENCE, *_MCU_POSITION, tie_pins=((design.MCU_SUPPLY_PIN, design.MCU_ANALOG_SUPPLY_PIN),))
    for index, net in enumerate(_FLAG_NETS):
        sheet.flag(net, _FLAG_ORIGIN[0] + 16 * index, _FLAG_ORIGIN[1])
    return sch_models.SchematicSpec(
        project_name=design.BOARD_NAME,
        paper=PAPER_SIZE,
        title_block=sch_models.TitleBlock(
            title=BOARD_TITLE,
            revision=design.BOARD_REVISION,
            company="",
            date="",
            comments=[
                "I2C host of the driver boards: 5 V switch, button, light and battery sense",
                "ATmega4808 at 3.3 V; P-channel load switch with a slow turn-on",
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
    ) -> None:
        """Place a part of the design table."""
        part = self.parts[reference]
        fields = [pcb_models.FieldSpec(name="LCSC", value=part.lcsc)] if part.lcsc else []
        self.canvas.place(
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
                text_lift=_PASSIVE_TEXT_LIFT if rotation == _HORIZONTAL else 0.0,
                tie_pins=list(tie_pins),
            )
        )

    def block(self, heading: str, origin: tuple[float, float], references: tuple[str, ...], per_row: int) -> None:
        """A heading and the references below it in rows; two-pin parts lie along x."""
        self.heading(heading, origin[0] - 8, origin[1] - _HEADING_RISE)
        pitch_x = _WIDE_PITCH_BLOCKS.get(heading, _BLOCK_PITCH_X)
        for index, reference in enumerate(references):
            row, column = divmod(index, per_row)
            symbol = self.parts[reference].symbol
            rotation = _HORIZONTAL if symbol in ("R", "C", "C_Polarized") else 0
            self.place(reference, origin[0] + column * pitch_x, origin[1] + row * _BLOCK_PITCH_Y, rotation)

    def flag(self, net: str, x_units: float, y_units: float) -> None:
        """Place a power flag that drives ``net``."""
        self._flag_count += 1
        self.canvas.place(
            builder.SymbolRequest(
                reference=f"#FLG{self._flag_count:02d}",
                value=parts.POWER_FLAG_SYMBOL,
                symbol=parts.POWER_FLAG_SYMBOL,
                footprint="",
                position=_at(x_units, y_units),
                nets={"1": net},
                in_bom=False,
                on_board=False,
            )
        )

    def heading(self, text: str, x_units: float, y_units: float) -> None:
        """A block heading."""
        point = _at(x_units, y_units)
        self.canvas.note(text, point.x, point.y)
