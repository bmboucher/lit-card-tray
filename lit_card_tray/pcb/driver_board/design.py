"""
The driver board design as data: parts, line drivers and the netlist.

The netlist is written as tables of ``reference.pin`` strings per net. Both the
schematic generator and the board generator derive from these tables (the board
takes its nets from the netlist KiCad exports from the schematic, so a mistake
in the schematic generator cannot hide).
"""

import itertools

from lit_card_tray import models as base_models
from lit_card_tray import constants
from lit_card_tray.pcb import mounting
from lit_card_tray.pcb.driver_board import models, testpoints

BOARD_NAME: str = "driver_board"
"""Project file stem and output directory name."""

BOARD_REVISION: str = "B"
"""Revision letter of the board, printed on the silkscreen and in the title block of the schematic."""

MCU_DECOUPLING: tuple[tuple[str, str, str], ...] = (("C6", "28", "29"), ("C7", "18", "19"))
"""Each decoupling capacitor of the ATmega4808 (U1) with the U1 supply pin and the U1 ground pin it serves. C6 serves VDD
(pin 28, ground pin 29). C7 serves AVDD (pin 18, ground pin 19), which also supplies PORTD (PD0-PD7), the pins that drive
U2 and U3. The capacitor sits beside its pin pair and fixed front tracks (``fixed_tracks``) join it to the pins.
Both are 1 uF, like C4 and C5. The impedance study of revision B found that a 100 nF C7 beside AVDD (pin 18), against the
roughly 31 nH +3V3 path to C6 and C5, gives an anti-resonance of about 7 ohm at 2.6 MHz, over the 3.3 ohm target. With C6
and C7 both 1 uF there is no anti-resonance, and |Z| at VDD and AVDD of U1 stays at or below about 1.35 ohm from 0.1 to
100 MHz."""

MCU_REFERENCE: str = "U1"
"""Reference of the microcontroller."""

LINK_REFERENCE: str = "J4"
"""Reference of the LED link holes."""

UPDI_HEADER_REFERENCE: str = "J3"
"""Reference of the UPDI programming header holes."""

POGO_REFERENCE: str = "J5"
"""Reference of the pogo-pin programming pads."""

LINK_HOLES_FOOTPRINT: str = "LinkHoles_1x08_P2.54mm"
"""Custom footprint of the LED link plated holes (J4)."""

POGO_PADS_FOOTPRINT: str = "PogoPads_1x03_P2.54mm"
"""Custom footprint of the pogo-pin programming pads (J5), defined on the front layers and placed flipped to the back."""

CHAIN_SOCKET_FOOTPRINT: str = "PinSocket_1x06_P2.54mm_Horizontal"
"""Standard footprint of J1, the right-angle socket at the left edge."""

CHAIN_HEADER_FOOTPRINT: str = "PinHeader_1x06_P2.54mm_Horizontal"
"""Standard footprint of J2, the right-angle pin header at the right edge."""

CHAIN_FOOTPRINTS: tuple[str, str] = (CHAIN_SOCKET_FOOTPRINT, CHAIN_HEADER_FOOTPRINT)
"""Footprints of the chain connectors. Their library copies have no silkscreen graphics: the stock ones lie beyond the board
edge and between the pins (the pin names are printed by the board's own silkscreen texts)."""

CHAIN_REFERENCES: tuple[str, str] = ("J1", "J2")
"""The chain connectors: the socket at the left edge and the pin header at the right edge."""

BODY_HEIGHTS: dict[str, float | None] = {
    "TQFP-32_7x7mm_P0.8mm": 1.2,
    "HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm": 1.2,
    "SOT-23": 1.3,
    CHAIN_SOCKET_FOOTPRINT: constants.CHAIN_BODY_HEIGHT,
    CHAIN_HEADER_FOOTPRINT: constants.CHAIN_BODY_HEIGHT,
    "D_SOD-123F": 1.35,
    "C_0805_2012Metric": 1.45,
    "C_0603_1608Metric": 0.9,
    "R_0603_1608Metric": 0.55,
    "LED_0603_1608Metric": 0.8,
    "PinHeader_1x03_P2.54mm_Vertical": None,
    mounting.FOOTPRINT_NAME: None,
}
"""Datasheet maximum height above the board of each front-side footprint. The UPDI header is left
unpopulated and the mounting holes are bare holes, so they have no body (``None``). The pogo pads (J5), the test points
and the other back-side parts are not listed: they are bare copper on the back."""


POWER_NETS: tuple[str, ...] = ("GND", "VBUS", "VM", "+3V3")
"""Nets of the Power class (those in ``rules.POUR_NETS`` are also plane nets)."""

DRIVE_NETS: tuple[str, ...] = constants.BACK_END_PAD_NAMES
"""Nets of the Drive class: the eight LED lines, in the order of the J4 pads (increasing board x). L0-L3 are the lines
of LED board A and P0-P3 pass through board A to LED board B."""

DRIVERS: tuple[str, ...] = ("U2", "U3", "U4", "U5")
"""The four DRV8833 drivers."""

MCU_SUPPLY_PIN: str = "28"
MCU_ANALOG_SUPPLY_PIN: str = "18"
"""VDD and AVDD of the ATmega4808, tied together in the schematic."""

DRIVER_PIN_AISEN: str = "3"
DRIVER_PIN_BISEN: str = "6"
DRIVER_PIN_VM: str = "12"
DRIVER_PIN_GND: str = "13"
DRIVER_PIN_VINT: str = "14"
DRIVER_PIN_VCP: str = "11"
DRIVER_PIN_NSLEEP: str = "1"
DRIVER_PIN_NFAULT: str = "8"
DRIVER_PIN_EXPOSED_PAD: str = "17"
DRIVER_GROUND_PINS: tuple[str, ...] = (DRIVER_PIN_AISEN, DRIVER_PIN_BISEN, DRIVER_PIN_GND, DRIVER_PIN_EXPOSED_PAD)
DRIVER_UNUSED_PINS: tuple[str, ...] = ("4", "5")
MCU_UNUSED_PINS: tuple[str, ...] = ("26",)

_HIGH_SUFFIX: str = "_H"
_LOW_SUFFIX: str = "_L"

LINE_DRIVERS: tuple[models.LineDriver, ...] = (
    models.LineDriver(line="L0", driver="U4", channel="A", out_pin="2", in1_pin="16", in1_mcu_pin="30", in2_pin="15", in2_mcu_pin="31"),
    models.LineDriver(line="P0", driver="U4", channel="B", out_pin="7", in1_pin="9", in1_mcu_pin="1", in2_pin="10", in2_mcu_pin="32"),
    models.LineDriver(line="L1", driver="U5", channel="A", out_pin="2", in1_pin="16", in1_mcu_pin="2", in2_pin="15", in2_mcu_pin="3"),
    models.LineDriver(line="P1", driver="U5", channel="B", out_pin="7", in1_pin="9", in1_mcu_pin="5", in2_pin="10", in2_mcu_pin="4"),
    models.LineDriver(line="L2", driver="U3", channel="A", out_pin="2", in1_pin="16", in1_mcu_pin="10", in2_pin="15", in2_mcu_pin="11"),
    models.LineDriver(line="P2", driver="U3", channel="B", out_pin="7", in1_pin="9", in1_mcu_pin="13", in2_pin="10", in2_mcu_pin="12"),
    models.LineDriver(line="L3", driver="U2", channel="A", out_pin="2", in1_pin="16", in1_mcu_pin="14", in2_pin="15", in2_mcu_pin="15"),
    models.LineDriver(line="P3", driver="U2", channel="B", out_pin="7", in1_pin="9", in1_mcu_pin="17", in2_pin="10", in2_mcu_pin="16"),
)
"""The line driver table: IN1 drives the line high, IN2 drives it low, both low is high impedance."""

DECOUPLING: dict[str, tuple[str, str, str]] = {
    "U2": ("C8", "C12", "C16"),
    "U3": ("C9", "C13", "C17"),
    "U4": ("C10", "C14", "C18"),
    "U5": ("C11", "C15", "C19"),
}
"""Per driver: VM bypass, VINT capacitor, charge pump capacitor."""

SWITCHED_JUMPERS: tuple[str, ...] = ("SJ1", "SJ2", "SJ3")
"""Address jumpers (back side); SJ4 is the VM bypass jumper."""

_PORT_J4_ORDER: tuple[str, ...] = constants.BACK_END_PAD_NAMES

_CAP_0805 = ("Device", "C", "Capacitor_SMD", "C_0805_2012Metric")
_CAP_0603 = ("Device", "C", "Capacitor_SMD", "C_0603_1608Metric")
_RES_0603 = ("Device", "R", "Resistor_SMD", "R_0603_1608Metric")
_JUMPER = ("Jumper", "SolderJumper_2_Open", "Jumper", "SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm")


def _part(
    reference: str,
    value: str,
    kind: tuple[str, str, str, str],
    lcsc: str = "",
    *,
    dnp: bool = False,
    assembled: bool = True,
    side: base_models.BoardSide = base_models.BoardSide.FRONT,
) -> models.PartSpec:
    symbol_library, symbol, footprint_library, footprint = kind
    return models.PartSpec(
        reference=reference,
        value=value,
        symbol_library=symbol_library,
        symbol=symbol,
        footprint_library=footprint_library,
        footprint=footprint,
        lcsc=lcsc,
        dnp=dnp,
        assembled=assembled,
        side=side,
    )


def parts() -> list[models.PartSpec]:
    """Every part of the board in reference order."""
    mcu = ("MCU_Microchip_ATmega", "ATmega4808-A", "Package_QFP", "TQFP-32_7x7mm_P0.8mm")
    driver = (
        "Driver_Motor",
        "DRV8833PWP",
        "Package_SO",
        "HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm",
    )
    regulator = ("Regulator_Linear", "XC6206PxxxMR", "Package_TO_SOT_SMD", "SOT-23")
    socket = ("Connector_Generic", "Conn_01x06", "Connector_PinSocket_2.54mm", CHAIN_SOCKET_FOOTPRINT)
    pin_header = ("Connector_Generic", "Conn_01x06", "Connector_PinHeader_2.54mm", CHAIN_HEADER_FOOTPRINT)
    header = ("Connector_Generic", "Conn_01x03", "Connector_PinHeader_2.54mm", "PinHeader_1x03_P2.54mm_Vertical")
    pogo_pads = ("Connector_Generic", "Conn_01x03", "", POGO_PADS_FOOTPRINT)
    link_holes = ("Connector_Generic", "Conn_01x08", "", LINK_HOLES_FOOTPRINT)
    test_point = ("Connector", "TestPoint", "TestPoint", "TestPoint_Pad_D1.5mm")
    back = base_models.BoardSide.BACK
    result = [
        _part(MCU_REFERENCE, "ATmega4808-AFR", mcu, "C2052755"),
        *(_part(reference, "DRV8833PWPR", driver, "C50506") for reference in DRIVERS),
        _part("U6", "XC6206P332MR", regulator, "C5446"),
        _part("J1", "Socket 1x06", socket, assembled=False),
        _part("J2", "Pin header 1x06", pin_header, assembled=False),
        _part("D1", "SM4007PL", ("Device", "D", "Diode_SMD", "D_SOD-123F"), "C64898"),
        _part("D2", "RED", ("Device", "LED", "LED_SMD", "LED_0603_1608Metric"), "C2286"),
        *(_part(f"C{number}", "10uF 25V", _CAP_0805, "C15850") for number in (1, 2, 3)),
        *(_part(f"C{number}", "1uF", _CAP_0603, "C15849") for number in (4, 5, 6, 7)),
        *(_part(f"C{number}", "100nF", _CAP_0603, "C14663") for number in range(8, 12)),
        *(_part(f"C{number}", "2.2uF 16V", _CAP_0603, "C23630") for number in range(12, 16)),
        *(_part(f"C{number}", "10nF 50V", _CAP_0603, "C57112") for number in range(16, 20)),
        _part("R1", "1k", _RES_0603, "C21190"),
        _part("R2", "10k", _RES_0603, "C25804"),
        *(_part(reference, "4.7k", _RES_0603, "C23162", dnp=True) for reference in ("R3", "R4")),
        _part(UPDI_HEADER_REFERENCE, "UPDI", header, assembled=False),
        _part(LINK_REFERENCE, "LED link", link_holes, assembled=False, side=back),
        _part(POGO_REFERENCE, "UPDI pogo", pogo_pads, assembled=False, side=back),
        *(_part(reference, "ADDR", _JUMPER, assembled=False, side=back) for reference in SWITCHED_JUMPERS),
        _part("SJ4", "VM bypass", _JUMPER, assembled=False, side=back),
        *(_part(point.reference, point.net, test_point, assembled=False, side=back) for point in testpoints.test_points()),
    ]
    return sorted(result, key=lambda part: reference_sort_key(part.reference))


def reference_sort_key(reference: str) -> tuple[str, int]:
    """Sort key: prefix letters, then the number."""
    prefix = reference.rstrip("0123456789")
    return prefix, int(reference[len(prefix) :])


def nets() -> dict[str, list[str]]:
    """The netlist: net name to its ``reference.pin`` entries, written out from the design tables."""
    table: dict[str, list[str]] = {}

    def connect(net: str, *pins: str) -> None:
        table.setdefault(net, []).extend(pins)

    for entry in LINE_DRIVERS:
        connect(entry.line, f"{entry.driver}.{entry.out_pin}", f"J4.{_PORT_J4_ORDER.index(entry.line) + 1}")
        connect(f"{entry.line}{_HIGH_SUFFIX}", f"{entry.driver}.{entry.in1_pin}", f"U1.{entry.in1_mcu_pin}")
        connect(f"{entry.line}{_LOW_SUFFIX}", f"{entry.driver}.{entry.in2_pin}", f"U1.{entry.in2_mcu_pin}")
    connect(
        "GND",
        *_chain_pins("GND"), "U1.19", "U1.29", "U6.1", "D2.1", "SJ1.2", "SJ2.2", "SJ3.2", "J3.2", "J5.2",
        *(f"{driver}.{pin}" for driver in DRIVERS for pin in DRIVER_GROUND_PINS),
        *(f"C{number}.2" for number in range(1, 16)),
    )
    connect("VBUS", *_chain_pins("VBUS"), "C1.1", "D1.2", "SJ4.1", "U6.3", "C4.1")
    connect(
        "VM",
        "D1.1", "SJ4.2", "C2.1", "C3.1",
        *(f"{driver}.{DRIVER_PIN_VM}" for driver in DRIVERS),
        *(f"{DECOUPLING[driver][0]}.1" for driver in DRIVERS),
        *(f"{DECOUPLING[driver][2]}.1" for driver in DRIVERS),
    )
    connect("+3V3", "U6.2", "C5.1", "U1.28", "U1.18", "C6.1", "C7.1", "R2.1", "R3.1", "R4.1", "J3.3", "J5.3")
    connect("SDA", *_chain_pins("SDA"), "U1.8", "R3.2")
    connect("SCL", *_chain_pins("SCL"), "U1.9", "R4.2")
    connect("NSLEEP", "U1.6", *(f"{driver}.{DRIVER_PIN_NSLEEP}" for driver in DRIVERS))
    connect("NFAULT", "U1.7", *(f"{driver}.{DRIVER_PIN_NFAULT}" for driver in DRIVERS), "R2.2")
    connect("UPDI", "U1.27", "J3.1", "J5.1")
    for index, (mcu_pin, jumper) in enumerate(zip(("20", "21", "22"), SWITCHED_JUMPERS, strict=True)):
        connect(f"ADDR{index}", f"U1.{mcu_pin}", f"{jumper}.1")
    connect("PF3", "U1.23")
    connect("PF4", "U1.24")
    connect("STATUS", "U1.25", "R1.1")
    connect("STATUS_LED", "R1.2", "D2.2")
    for driver in DRIVERS:
        _, vint_capacitor, pump_capacitor = DECOUPLING[driver]
        connect(f"VINT_{driver}", f"{driver}.{DRIVER_PIN_VINT}", f"{vint_capacitor}.1")
        connect(f"VCP_{driver}", f"{driver}.{DRIVER_PIN_VCP}", f"{pump_capacitor}.2")
    for point in testpoints.test_points():
        connect(point.net, f"{point.reference}.1")
    return table


def no_connects() -> list[str]:
    """Pins that carry a no-connect flag: ``reference.pin``."""
    return [f"U1.{pin}" for pin in MCU_UNUSED_PINS] + [
        f"{driver}.{pin}" for driver, pin in itertools.product(DRIVERS, DRIVER_UNUSED_PINS)
    ]


def net_of_pin() -> dict[str, str]:
    """Net of every connected ``reference.pin``."""
    return {pin: net for net, pins in nets().items() for pin in pins}


###### PRIVATE ######


def _chain_pins(net: str) -> list[str]:
    """The pins of J1 and J2 that carry ``net`` (pin k of both connectors has the net ``CHAIN_PIN_NETS[k - 1]``)."""
    return [
        f"{reference}.{number}"
        for number, pin_net in enumerate(constants.CHAIN_PIN_NETS, start=1)
        if pin_net == net
        for reference in CHAIN_REFERENCES
    ]
