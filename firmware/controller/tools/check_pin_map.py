"""Compares the pin table in ``firmware/controller/src/board.h`` with the controller board design: each signal is on
the design's pin, and the pins without a row, which the firmware treats as unused, are the design's unconnected ones.

Run from the project folder: ``python firmware/controller/tools/check_pin_map.py``. Prints every mismatch and exits
0 only when everything agrees. It is a script rather than a pytest test on purpose, as the driver board's is.
"""

import pathlib
import re
import sys

import pydantic

from lit_card_tray import constants
from lit_card_tray.pcb.controller_board import design


class PortPin(pydantic.BaseModel):
    """One pin of the microcontroller as a port letter and bit number."""

    port: str
    bit: int

    def __str__(self) -> str:
        return f"P{self.port}{self.bit}"


BOARD_HEADER = pathlib.Path(__file__).resolve().parent.parent / "src" / "board.h"
"""The header that is checked."""

# ATmega4808 32-pin TQFP: package pin number to the port pin on it.
TQFP32_PINOUT: dict[str, PortPin] = {
    package_pin: PortPin(port=port, bit=bit)
    for package_pin, (port, bit) in {
        "30": ("A", 0), "31": ("A", 1), "32": ("A", 2), "1": ("A", 3),
        "2": ("A", 4), "3": ("A", 5), "4": ("A", 6), "5": ("A", 7),
        "6": ("C", 0), "7": ("C", 1), "8": ("C", 2), "9": ("C", 3),
        "10": ("D", 0), "11": ("D", 1), "12": ("D", 2), "13": ("D", 3),
        "14": ("D", 4), "15": ("D", 5), "16": ("D", 6), "17": ("D", 7),
        "20": ("F", 0), "21": ("F", 1), "22": ("F", 2), "23": ("F", 3),
        "24": ("F", 4), "25": ("F", 5), "26": ("F", 6),
    }.items()
}
"""Port pin of each I/O package pin."""

NOT_FIRMWARE_PINS: frozenset[str] = frozenset({"UPDI"})
"""Nets on the microcontroller that the firmware has no table row for (besides the supplies)."""
SUPPLY_NETS: frozenset[str] = frozenset({"GND", "+3V3"})
"""Supply nets."""

SIGNAL_ROW_PATTERN = re.compile(r"^\s*X\(\s*(\w+)\s*,\s*([A-Z])\s*,\s*(\d+)\s*\)", re.MULTILINE)
"""A row of BOARD_SIGNAL_TABLE: name, port, bit."""
DEFINE_PATTERN = re.compile(r"^#define\s+(\w+)\s+(0x[0-9a-fA-F]+|\d+)\s*$", re.MULTILINE)
"""A numeric #define: name, value."""
TABLE_PATTERN_TEMPLATE = r"#define\s+{name}\(X\)((?:[^\n]*\\\n)*[^\n]*)"
"""Regular expression text for a table macro; ``{name}`` is replaced by the macro name."""


class HeaderTables(pydantic.BaseModel):
    """Everything read from board.h."""

    signals: dict[str, PortPin]
    defines: dict[str, int]


def main() -> int:
    """Parse board.h, compare it with the design, print each mismatch; returns the exit code."""
    header = _parse_header(BOARD_HEADER.read_text(encoding="utf-8"))
    problems = [*_check_pins(header), *_check_unused_pins(header), *_check_constants(header)]
    for problem in problems:
        print(f"MISMATCH: {problem}")
    if problems:
        print(f"{len(problems)} mismatch(es) between {BOARD_HEADER.name} and the board design")
        return 1
    print(
        f"{BOARD_HEADER.name} agrees with the board design: "
        f"{len(header.signals)} signals, {len(TQFP32_PINOUT) - len(header.signals)} unused pins"
    )
    return 0


###### PRIVATE #######

#### Header parsing ####

def _table_text(text: str, name: str) -> str:
    match = re.search(TABLE_PATTERN_TEMPLATE.format(name=name), text)
    if match is None:
        raise SystemExit(f"{BOARD_HEADER}: table {name} not found")
    return match.group(1)


def _parse_header(text: str) -> HeaderTables:
    signals = {
        name: PortPin(port=port, bit=int(bit))
        for name, port, bit in SIGNAL_ROW_PATTERN.findall(_table_text(text, "BOARD_SIGNAL_TABLE"))
    }
    defines = {name: int(value, 0) for name, value in DEFINE_PATTERN.findall(text)}
    return HeaderTables(signals=signals, defines=defines)


#### Comparisons ####

def _design_pins() -> dict[str, PortPin]:
    """Port pin of every signal net of the design that is on an I/O pin of the microcontroller."""
    prefix = f"{design.MCU_REFERENCE}."
    result: dict[str, PortPin] = {}
    for net, entries in design.nets().items():
        if net in SUPPLY_NETS or net in NOT_FIRMWARE_PINS:
            continue
        for entry in entries:
            if entry.startswith(prefix):
                result[net] = TQFP32_PINOUT[entry.removeprefix(prefix)]
    return result


def _check_pins(header: HeaderTables) -> list[str]:
    expected = _design_pins()
    actual = header.signals
    problems = [f"{net}: on {pin} in the design, missing in board.h" for net, pin in expected.items() if net not in actual]
    for name, pin in actual.items():
        if name not in expected:
            problems.append(f"{name}: in board.h, not on a microcontroller pin in the design")
        elif expected[name] != pin:
            problems.append(f"{name}: design {expected[name]}, board.h {pin}")
    return problems


def _check_unused_pins(header: HeaderTables) -> list[str]:
    """The I/O pins without a row in board.h are the ones the design leaves unconnected."""
    unconnected = {str(TQFP32_PINOUT[pin]) for pin in design.MCU_UNUSED_PINS if pin in TQFP32_PINOUT}
    without_row = {str(pin) for pin in TQFP32_PINOUT.values()} - {str(pin) for pin in header.signals.values()}
    return [
        *(f"{pin}: unconnected in the design, has a row in board.h" for pin in sorted(unconnected - without_row)),
        *(f"{pin}: no row in board.h, not unconnected in the design" for pin in sorted(without_row - unconnected)),
    ]


def _check_constants(header: HeaderTables) -> list[str]:
    pins = _design_pins()
    adc_inputs = {
        f"BOARD_ADC_{net}": pins[net].bit if net in pins else None
        for net in ("VSENSE", "LIGHT", "USB_SENSE", "BAT_SENSE")
    }
    expected = {
        "BOARD_I2C_ADDRESS_BASE": constants.I2C_ADDRESS_BASE,
        "BOARD_SLOTS_PER_DRIVER": constants.SLOTS_PER_ROW,
        "BOARD_DRIVER_COUNT": constants.ROW_COUNT - 1,
        "BOARD_SLOT_COUNT": (constants.ROW_COUNT - 1) * constants.SLOTS_PER_ROW,
        **adc_inputs,
    }
    problems: list[str] = []
    for name, value in expected.items():
        actual = header.defines.get(name)
        if actual != value:
            problems.append(f"{name}: design {value}, board.h {actual}")
    return problems


if __name__ == "__main__":
    sys.exit(main())
