"""Compares the pin and slot tables in ``firmware/src/board.h`` with the driver board design.

Run from the project folder: ``python firmware/tools/check_pin_map.py``. Prints every mismatch and exits 0
only when everything agrees. It is a script rather than a pytest test on purpose.
"""

import pathlib
import re
import sys

import pydantic

from lit_card_tray import constants
from lit_card_tray.pcb.driver_board import design

class PortPin(pydantic.BaseModel):
    """One pin of the microcontroller as a port letter and bit number."""

    port: str
    bit: int

    def __str__(self) -> str:
        return f"P{self.port}{self.bit}"


BOARD_HEADER = pathlib.Path(__file__).resolve().parent.parent / "src" / "board.h"
"""The header that is checked."""
MCU_REFERENCE = "U1"
"""Reference designator of the microcontroller in the design."""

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

LINE_ROW_PATTERN = re.compile(r"^\s*X\(\s*(\w+)\s*,\s*([A-Z])\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", re.MULTILINE)
"""A row of BOARD_LINE_TABLE: name, port, high bit, low bit."""
SIGNAL_ROW_PATTERN = re.compile(r"^\s*X\(\s*(\w+)\s*,\s*([A-Z])\s*,\s*(\d+)\s*\)", re.MULTILINE)
"""A row of BOARD_SIGNAL_TABLE: name, port, bit."""
DEFINE_PATTERN = re.compile(r"^#define\s+(\w+)\s+(0x[0-9a-fA-F]+|\d+)\s*$", re.MULTILINE)
"""A numeric #define: name, value."""
TABLE_PATTERN_TEMPLATE = r"#define\s+{name}\(X\)((?:[^\n]*\\\n)*[^\n]*)"
"""Regular expression text for a table macro; ``{name}`` is replaced by the macro name."""


class HeaderLine(pydantic.BaseModel):
    """One row of BOARD_LINE_TABLE."""

    name: str
    high: PortPin
    low: PortPin


class HeaderTables(pydantic.BaseModel):
    """Everything read from board.h."""

    lines: list[HeaderLine]
    signals: dict[str, PortPin]
    defines: dict[str, int]


def main() -> int:
    """Parse board.h, compare it with the design, print each mismatch; returns the exit code."""
    header = _parse_header(BOARD_HEADER.read_text(encoding="utf-8"))
    problems = [*_check_lines(header), *_check_signals(header), *_check_constants(header)]
    for problem in problems:
        print(f"MISMATCH: {problem}")
    if problems:
        print(f"{len(problems)} mismatch(es) between {BOARD_HEADER.name} and the board design")
        return 1
    print(f"{BOARD_HEADER.name} agrees with the board design: {len(header.lines)} lines, {len(header.signals)} signals")
    return 0


###### PRIVATE #######

#### Header parsing ####

def _table_text(text: str, name: str) -> str:
    match = re.search(TABLE_PATTERN_TEMPLATE.format(name=name), text)
    if match is None:
        raise SystemExit(f"{BOARD_HEADER}: table {name} not found")
    return match.group(1)


def _parse_header(text: str) -> HeaderTables:
    lines = [
        HeaderLine(name=name, high=PortPin(port=port, bit=int(high)), low=PortPin(port=port, bit=int(low)))
        for name, port, high, low in LINE_ROW_PATTERN.findall(_table_text(text, "BOARD_LINE_TABLE"))
    ]
    signals = {
        name: PortPin(port=port, bit=int(bit))
        for name, port, bit in SIGNAL_ROW_PATTERN.findall(_table_text(text, "BOARD_SIGNAL_TABLE"))
    }
    defines = {name: int(value, 0) for name, value in DEFINE_PATTERN.findall(text)}
    return HeaderTables(lines=lines, signals=signals, defines=defines)


#### Comparisons ####

def _pin_for_package_pin(package_pin: str) -> PortPin | None:
    return TQFP32_PINOUT.get(package_pin)


def _check_lines(header: HeaderTables) -> list[str]:
    problems: list[str] = []
    header_by_name = {line.name: line for line in header.lines}
    for driver in design.LINE_DRIVERS:
        row = header_by_name.pop(driver.line, None)
        if row is None:
            problems.append(f"line {driver.line} is in the design but not in BOARD_LINE_TABLE")
            continue
        for role, design_pin, header_pin in (
            ("high", _pin_for_package_pin(driver.in1_mcu_pin), row.high),
            ("low", _pin_for_package_pin(driver.in2_mcu_pin), row.low),
        ):
            if design_pin is None:
                problems.append(f"line {driver.line} {role} pin: design package pin is not an I/O pin of the pinout table")
            elif design_pin != header_pin:
                problems.append(f"line {driver.line} {role} pin: design {design_pin}, board.h {header_pin}")
    for name in header_by_name:
        problems.append(f"line {name} is in BOARD_LINE_TABLE but not in the design")
    order = [line.name for line in header.lines]
    expected_order = [f"L{index}" for index in range(constants.CHARLIEPLEX_LINE_COUNT)] + [
        f"P{index}" for index in range(constants.CHARLIEPLEX_LINE_COUNT)
    ]
    if order != expected_order:
        problems.append(f"BOARD_LINE_TABLE order is {order}, expected {expected_order}")
    return problems


def _mcu_pin_of_net(net: str) -> str | None:
    entries = [entry for entry in design.nets().get(net, []) if entry.startswith(f"{MCU_REFERENCE}.")]
    if len(entries) != 1:
        return None
    return entries[0].split(".", 1)[1]


def _check_signals(header: HeaderTables) -> list[str]:
    problems: list[str] = []
    for name, header_pin in header.signals.items():
        package_pin = _mcu_pin_of_net(name)
        if package_pin is None:
            problems.append(f"signal {name}: net not found with exactly one {MCU_REFERENCE} pin in the design")
        elif (design_pin := _pin_for_package_pin(package_pin)) is None:
            problems.append(f"signal {name}: design pin {package_pin} is not an I/O pin in the pinout table")
        elif design_pin != header_pin:
            problems.append(f"signal {name}: design {design_pin}, board.h {header_pin}")
    return problems


def _check_constants(header: HeaderTables) -> list[str]:
    expected = {
        "BOARD_I2C_ADDRESS_BASE": constants.I2C_ADDRESS_BASE,
        "BOARD_SLOTS_PER_BOARD": constants.SLOTS_PER_BOARD,
        "BOARD_SLOT_COUNT": constants.SLOTS_PER_ROW,
        "BOARD_LINES_PER_BOARD": constants.CHARLIEPLEX_LINE_COUNT,
        "BOARD_LED_BOARD_COUNT": constants.LED_BOARD_COUNT,
    }
    problems: list[str] = []
    for name, value in expected.items():
        actual = header.defines.get(name)
        if actual != value:
            problems.append(f"{name}: design {value}, board.h {actual}")
    return problems


if __name__ == "__main__":
    sys.exit(main())
