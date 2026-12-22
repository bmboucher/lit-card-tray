"""
Schematic of the driver board: one A3 sheet in blocks, connected by global labels.

Top left: bus connectors, supply and LED link pads. Middle: the MCU with its
decoupling. Right: programming pads, address jumpers, status LED, pull-ups and
test pads. Bottom: four identical DRV8833 driver blocks.
"""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.driver_board import design, parts, testpoints
from lit_card_tray.pcb.schematic import builder
from lit_card_tray.pcb.schematic import models as sch_models

BOARD_TITLE: str = "Card row driver"
"""Title of the schematic."""

PAPER_SIZE: str = "A3"
"""Sheet size."""

GRID: float = builder.GRID

_HORIZONTAL: int = 90
"""Rotation that lays a vertical two-pin symbol along x with pin 1 at the left."""

_FLIPPED: int = 180
_PASSIVE_TEXT_LIFT: float = 1.5 * GRID
"""Raises the text of horizontal capacitors above their plates."""
_DRIVER_CENTER_Y: float = 150
_DRIVER_PITCH: float = 66
_FIRST_DRIVER_X: float = 44
_DRIVER_CAPACITOR_ROW_Y: tuple[float, float, float] = (180, 188, 196)
"""Driver block layout in grid units."""
_FLAG_SYMBOL: str = parts.POWER_FLAG_SYMBOL
_FLAG_NETS: tuple[str, ...] = ("GND", "VBUS", "VM")
"""Nets driven by no power output pin; each gets a power flag so ERC knows they are supplied.
The internal supply (VINT) of each driver is flagged separately."""

_TEST_POINT_ROWS: int = 10
_TEST_POINT_FIRST_X: float = 276
_TEST_POINT_FIRST_Y: float = 22
_TEST_POINT_PITCH_X: float = 14
_TEST_POINT_PITCH_Y: float = 8
"""Grid of the test point symbols (TP1 to TP29) in grid units: ten rows per column, filled column by column."""

_VINT_FLAG_DX: float = 22
_VINT_FLAG_DY: float = 18


def build_schematic(pins_by_symbol: dict[str, list[sch_models.PinGeometry]]) -> sch_models.SchematicSpec:
    """The complete schematic spec; pin lists come from the project library symbols."""
    sheet = _Sheet(pins_by_symbol)
    sheet.supply_block()
    sheet.mcu_block()
    sheet.side_block()
    sheet.driver_blocks()
    return sch_models.SchematicSpec(
        project_name=design.BOARD_NAME,
        paper=PAPER_SIZE,
        title_block=sch_models.TitleBlock(
            title=BOARD_TITLE,
            revision=design.BOARD_REVISION,
            company="",
            date="",
            comments=[
                "One board per card row: drives the L0-L3 and P0-P3 charlieplex lines of two LED boards",
                "ATmega4808, four DRV8833, 3.3 V logic, I2C client daisy-chained through the 6-pin chain connectors J1 and J2",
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
        long_stub_pins: tuple[str, ...] = (),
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
                long_stub_pins=list(long_stub_pins),
            )
        )

    def flag(self, net: str, x_units: float, y_units: float) -> None:
        """Place a power flag that drives ``net``."""
        self._flag_count += 1
        self.canvas.place(
            builder.SymbolRequest(
                reference=f"#FLG{self._flag_count:02d}",
                value=_FLAG_SYMBOL,
                symbol=_FLAG_SYMBOL,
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

    #### Blocks ####

    def supply_block(self) -> None:
        """Bus connectors, series diode and bypass jumper, regulator, bulk capacitors, LED link pads."""
        self.heading("BUS, SUPPLY AND LED LINK", 8, 12)
        self.place("J1", 30, 25)
        self.place("J2", 30, 56)
        self.place("D1", 66, 25, _FLIPPED)
        self.place("SJ4", 66, 38)
        self.place("U6", 66, 62)
        for row, reference in enumerate(("C1", "C4", "C5", "C2", "C3")):
            self.place(reference, 100, 25 + 9 * row, _HORIZONTAL)
        self.place("J4", 30, 90)
        for column, net in enumerate(_FLAG_NETS):
            self.flag(net, 12 + 12 * column, 70)

    def mcu_block(self) -> None:
        """The ATmega4808 and its two decoupling capacitors."""
        self.heading("MCU", 126, 12)
        self.place("U1", 160, 70, tie_pins=((design.MCU_SUPPLY_PIN, design.MCU_ANALOG_SUPPLY_PIN),))
        self.place("C6", 126, 28, _HORIZONTAL)
        self.place("C7", 126, 37, _HORIZONTAL)

    def side_block(self) -> None:
        """Programming header and pogo pads, address jumpers, status LED, I2C pull-ups and the test points."""
        self.heading("PROGRAMMING, ADDRESS, STATUS", 208, 12)
        self.place(design.UPDI_HEADER_REFERENCE, 218, 28)
        self.place(design.POGO_REFERENCE, 238, 28)
        for row, reference in enumerate(design.SWITCHED_JUMPERS):
            self.place(reference, 258, 24 + 8 * row)
        self.place("R1", 224, 56, _HORIZONTAL)
        self.place("D2", 252, 56, _FLIPPED)
        self.place("R2", 224, 66, _HORIZONTAL)
        self.place("R3", 224, 76, _HORIZONTAL)
        self.place("R4", 224, 86, _HORIZONTAL)
        for index, point in enumerate(testpoints.test_points()):
            column, row = index // _TEST_POINT_ROWS, index % _TEST_POINT_ROWS
            self.place(point.reference, _TEST_POINT_FIRST_X + column * _TEST_POINT_PITCH_X, _TEST_POINT_FIRST_Y + row * _TEST_POINT_PITCH_Y)
        self.canvas.note(_ADDRESS_NOTE, *_note_position(208, 92))
        self.canvas.note(self.line_table(), *_note_position(208, 98))

    def line_table(self) -> str:
        """Text table of the line drivers with the MCU port bit of each input."""
        port = {pin.number: pin.name.rsplit("/", 1)[-1] for pin in self.canvas.pins_by_symbol[self.parts["U1"].symbol]}
        rows = ["Line drivers (IN1 drives the line high, IN2 low, both low = high impedance):"]
        for entry in design.LINE_DRIVERS:
            rows.append(
                f"{entry.line}: {entry.driver} half-bridge {entry.channel}, "
                f"IN1 <- {port[entry.in1_mcu_pin]}, IN2 <- {port[entry.in2_mcu_pin]}"
            )
        return "\n".join(rows)

    def driver_blocks(self) -> None:
        """Four identical DRV8833 blocks with their capacitors."""
        for index, driver in enumerate(design.DRIVERS):
            x_units = _FIRST_DRIVER_X + index * _DRIVER_PITCH
            self.heading(f"DRIVER {driver}: {_driver_lines(driver)}", x_units - 22, 120)
            self.place(driver, x_units, _DRIVER_CENTER_Y, long_stub_pins=(design.DRIVER_PIN_VINT,))
            self.flag(f"VINT_{driver}", x_units + _VINT_FLAG_DX, _DRIVER_CENTER_Y - _VINT_FLAG_DY)
            for reference, row_y in zip(design.DECOUPLING[driver], _DRIVER_CAPACITOR_ROW_Y, strict=True):
                self.place(reference, x_units, row_y, _HORIZONTAL)


def _note_position(x_units: float, y_units: float) -> tuple[float, float]:
    return x_units * GRID, y_units * GRID


def _driver_lines(driver: str) -> str:
    lines = [entry for entry in design.LINE_DRIVERS if entry.driver == driver]
    return ", ".join(f"{entry.line} (half-bridge {entry.channel})" for entry in lines)


_ADDRESS_NOTE: str = (
    f"I2C address = 0x{constants.I2C_ADDRESS_BASE:02X} + value of the closed jumpers "
    "(A0 = 1, A1 = 2, A2 = 4).\nFirmware reads PF0-PF2 with pull-ups: closed jumper = low = 1."
)
