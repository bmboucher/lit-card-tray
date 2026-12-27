"""
The controller board design as data: parts and the netlist.

The netlist is written as tables of ``reference.pin`` strings per net. Both the schematic generator and the board
generator derive from these tables (the board takes its nets from the netlist KiCad exports from the schematic).
"""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import mounting
from lit_card_tray.pcb.controller_board import testpoints
from lit_card_tray.pcb.driver_board import design as driver_design
from lit_card_tray.pcb.driver_board import models as driver_models

BOARD_NAME: str = "controller_board"
"""Project file stem and output directory name."""

BOARD_REVISION: str = "A"
"""Revision letter of the board, printed on the silkscreen and in the title block of the schematic."""

MCU_REFERENCE: str = "U1"
MCU_DECOUPLING: tuple[tuple[str, str, str], ...] = (("C6", "28", "29"), ("C7", "18", "19"))
"""Each decoupling capacitor of U1 with the U1 supply pin and ground pin it serves (as on the driver board)."""

MCU_SUPPLY_PIN: str = "28"
MCU_ANALOG_SUPPLY_PIN: str = "18"
"""VDD and AVDD of the ATmega4808, tied together in the schematic."""

MCU_UNUSED_PINS: tuple[str, ...] = ("6", "7", "17", "21", "22", "25", "26")
"""Pins of U1 left unconnected: PC0, PC1, PD7, PF1, PF2, PF5 and PF6."""

COUNT_JUMPERS: tuple[tuple[str, str, int], ...] = (
    ("JP1", "30", 1),
    ("JP2", "31", 2),
    ("JP3", "32", 4),
    ("JP4", "1", 8),
    ("JP5", "2", 16),
    ("JP6", "3", 32),
    ("JP7", "4", 64),
    ("JP8", "5", 128),
)
"""Solder jumpers that set the number of card slots in binary: reference, U1 pin (PA0 to PA7) and the value a closed
jumper adds."""

HEADER_REFERENCE: str = "J2"
"""The pin header to the first driver board, the same part at the same place as J2 of a driver board."""

WIRE_HOLES_REFERENCE: str = "J4"
"""Row of eight wire holes along the bottom edge (the footprint and the place of J4 of the driver board)."""

POGO_REFERENCE: str = "J5"
"""UPDI pogo pads on the back (the footprint and the place of J5 of the driver board)."""

WIRE_HOLE_NETS: tuple[str, ...] = ("+5V", "GND", "USB_RAW", "BAT_RAW", "LIGHT_RAW", "GND", "BTN1_RAW", "GND")
"""Net of holes 1 to 8 of J4, from the left as seen from the front."""

POGO_PAD_NETS: tuple[str, ...] = ("UPDI", "GND", "+3V3")
"""Net of pads 1 to 3 of J5."""

HEADER_FOOTPRINT: str = driver_design.CHAIN_HEADER_FOOTPRINT
WIRE_HOLES_FOOTPRINT: str = driver_design.LINK_HOLES_FOOTPRINT
POGO_PADS_FOOTPRINT: str = driver_design.POGO_PADS_FOOTPRINT
CAN_FOOTPRINT: str = "CP_Elec_6.3x5.4"
JUMPER_FOOTPRINT: str = "SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm"

_CAN_NOMINAL_HEIGHT: float = 5.4
_CAN_HEIGHT_TOLERANCE: float = 0.3

BODY_HEIGHTS: dict[str, float | None] = {
    "TQFP-32_7x7mm_P0.8mm": 1.2,
    "SOT-23": 1.3,
    CAN_FOOTPRINT: _CAN_NOMINAL_HEIGHT + _CAN_HEIGHT_TOLERANCE,
    HEADER_FOOTPRINT: constants.CHAIN_BODY_HEIGHT,
    "C_0805_2012Metric": 1.45,
    "C_0603_1608Metric": 0.9,
    "R_0603_1608Metric": 0.55,
    "LED_0603_1608Metric": 0.8,
    WIRE_HOLES_FOOTPRINT: None,
    POGO_PADS_FOOTPRINT: None,
    JUMPER_FOOTPRINT: None,
    "TestPoint_Pad_D1.5mm": None,
    mounting.FOOTPRINT_NAME: None,
}
"""Height above the board of each footprint (``None`` for bare pads and holes). The can height is the nominal 5.4 mm of
the 6.3 x 5.4 mm size plus a tolerance of 0.3 mm."""

POWER_NETS: tuple[str, ...] = ("GND", "VBUS", "+3V3", "VIN_LDO")
"""Nets of the Power class."""

INPUT_NETS: tuple[str, ...] = ("+5V",)
"""Nets of the Input class: the unswitched 5 V input."""

_CAP_CAN = ("Device", "C_Polarized", "Capacitor_SMD", CAN_FOOTPRINT)
_CAP_0805 = ("Device", "C", "Capacitor_SMD", "C_0805_2012Metric")
_CAP_0603 = ("Device", "C", "Capacitor_SMD", "C_0603_1608Metric")
_RES_0603 = ("Device", "R", "Resistor_SMD", "R_0603_1608Metric")
_MCU = ("MCU_Microchip_ATmega", "ATmega4808-A", "Package_QFP", "TQFP-32_7x7mm_P0.8mm")
_REGULATOR = ("Regulator_Linear", "XC6206PxxxMR", "Package_TO_SOT_SMD", "SOT-23")
_PFET = ("Transistor_FET", "AO3401A", "Package_TO_SOT_SMD", "SOT-23")
_NFET = ("Transistor_FET", "2N7002", "Package_TO_SOT_SMD", "SOT-23")
_LED = ("Device", "LED", "LED_SMD", "LED_0603_1608Metric")
_PIN_HEADER = ("Connector_Generic", "Conn_01x06", "Connector_PinHeader_2.54mm", HEADER_FOOTPRINT)
_WIRE_HOLES = ("Connector_Generic", "Conn_01x08", "", WIRE_HOLES_FOOTPRINT)
_POGO_PADS = ("Connector_Generic", "Conn_01x03", "", POGO_PADS_FOOTPRINT)
_JUMPER = ("Jumper", "SolderJumper_2_Open", "Jumper", JUMPER_FOOTPRINT)
_TEST_POINT = ("Connector", "TestPoint", "TestPoint", "TestPoint_Pad_D1.5mm")


def parts() -> list[driver_models.PartSpec]:
    """Every part of the board in reference order."""
    result = [
        _part(MCU_REFERENCE, "ATmega4808-AFR", _MCU, "C2052755"),
        _part("U2", "XC6206P332MR", _REGULATOR, "C5446"),
        _part("Q1", "AO3401A", _PFET, "C15127"),
        _part("Q2", "2N7002", _NFET, "C8545"),
        _part("D1", "RED", _LED, "C2286"),
        *(_part(reference, "100uF 16V", _CAP_CAN, "C99838") for reference in ("C1", "C9")),
        *(_part(reference, "10uF 25V", _CAP_0805, "C15850") for reference in ("C2", "C3", "C8")),
        _part("C10", "1uF 50V", _CAP_0805, "C28323"),
        *(_part(reference, "1uF", _CAP_0603, "C15849") for reference in ("C4", "C6", "C7")),
        _part("C5", "100nF", _CAP_0603, "C14663"),
        *(_part(reference, "100nF", _CAP_0603, "C14663") for reference in ("C11", "C12", "C14")),
        _part("C13", "10nF 50V", _CAP_0603, "C57112"),
        _part("R1", "100R", _RES_0603, "C22775"),
        _part("R3", "100k", _RES_0603, "C25803"),
        _part("R4", "47k", _RES_0603, "C25819"),
        _part("R5", "10k", _RES_0603, "C25804"),
        _part("R6", "1k", _RES_0603, "C21190"),
        *(_part(reference, "1.5k", _RES_0603, "C22843") for reference in ("R7", "R8")),
        _part("R9", "1k", _RES_0603, "C21190"),
        _part("R10", "1M", _RES_0603, "C22935"),
        *(_part(reference, "100k", _RES_0603, "C25803") for reference in ("R11", "R12")),
        *(_part(reference, "1k", _RES_0603, "C21190") for reference in ("R13", "R15")),
        *(_part(reference, "100k", _RES_0603, "C25803") for reference in ("R14", "R16", "R17", "R18")),
        _part(HEADER_REFERENCE, "Pin header 1x06", _PIN_HEADER, assembled=False),
        _part(WIRE_HOLES_REFERENCE, "Wire holes", _WIRE_HOLES, assembled=False, side=base_models.BoardSide.BACK),
        _part(POGO_REFERENCE, "UPDI pogo", _POGO_PADS, assembled=False, side=base_models.BoardSide.BACK),
        *(_part(reference, f"Slots +{value}", _JUMPER, assembled=False) for reference, _, value in COUNT_JUMPERS),
        *(
            _part(point.reference, point.net, _TEST_POINT, assembled=False, side=base_models.BoardSide.BACK)
            for point in testpoints.test_points()
        ),
    ]
    return sorted(result, key=lambda part: driver_design.reference_sort_key(part.reference))


def nets() -> dict[str, list[str]]:
    """The netlist: net name to its ``reference.pin`` entries."""
    table: dict[str, list[str]] = {
        # Input, load switch and switched rail.
        "+5V": [*_hole_pins("+5V"), "C1.1", "C2.1", "Q1.2", "R3.1", "C10.1", "R1.1"],
        "GATE": ["Q1.1", "R3.2", "C10.2", "C5.1", "R4.1"],
        "GATE_DRV": ["R4.2", "Q2.3"],
        "SW_EN": ["U1.11", "Q2.1", "R5.1"],
        "VBUS": [*_header_pins("VBUS"), "Q1.3", "C5.2", "C8.1", "C9.1", "R6.1", "R11.1"],
        "VSENSE": ["R11.2", "R12.1", "U1.10"],
        # Logic supply.
        "VIN_LDO": ["R1.2", "C3.1", "U2.3"],
        "+3V3": ["U2.2", "C4.1", "U1.28", "U1.18", "C6.1", "C7.1", *_pogo_pins("+3V3")],
        # Bus.
        "SDA": [*_header_pins("SDA"), "U1.8", "R7.2"],
        "SCL": [*_header_pins("SCL"), "U1.9", "R8.2"],
        "I2C_PULLUP": ["U1.23", "R7.1", "R8.1"],
        # Deck inputs.
        "BTN1_RAW": [*_hole_pins("BTN1_RAW"), "R13.1"],
        "BTN1": ["R13.2", "C11.1", "U1.16"],
        "LIGHT_PWR": ["U1.15", "R10.1"],
        "LIGHT_RAW": [*_hole_pins("LIGHT_RAW"), "R10.2", "C13.1", "R15.1"],
        "LIGHT": ["R15.2", "U1.14"],
        # Charger and battery sense: each a divider by two with a filter capacitor.
        "USB_RAW": [*_hole_pins("USB_RAW"), "R14.1"],
        "USB_SENSE": ["R14.2", "C12.1", "R16.1", "U1.12"],
        "BAT_RAW": [*_hole_pins("BAT_RAW"), "R17.1"],
        "BAT_SENSE": ["R17.2", "R18.1", "C14.1", "U1.13"],
        # Status LED, programming and debug.
        "STATUS": ["U1.24", "R9.1"],
        "LED_A": ["R9.2", "D1.2"],
        "UPDI": ["U1.27", *_pogo_pins("UPDI")],
        "DBG_TX": ["U1.20"],
        "GND": [
            *_header_pins("GND"),
            *_hole_pins("GND"),
            *_pogo_pins("GND"),
            *(f"C{number}.2" for number in (1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 13, 14)),
            "U1.19", "U1.29", "U2.1", "Q2.2", "R5.2", "R6.2", "R12.2", "R16.2", "R18.2", "D1.1",
            *(f"{reference}.2" for reference, _, _ in COUNT_JUMPERS),
        ],
    }
    for point in testpoints.test_points():
        table[point.net].append(f"{point.reference}.1")
    for index, (reference, mcu_pin, _) in enumerate(COUNT_JUMPERS):
        table[f"COUNT{index}"] = [f"U1.{mcu_pin}", f"{reference}.1"]
    return table


def no_connects() -> list[str]:
    """Pins that carry a no-connect flag: ``reference.pin``."""
    return [f"{MCU_REFERENCE}.{pin}" for pin in MCU_UNUSED_PINS]


def net_of_pin() -> dict[str, str]:
    """Net of every connected ``reference.pin``."""
    return {pin: net for net, pins in nets().items() for pin in pins}


###### PRIVATE ######


def _part(
    reference: str,
    value: str,
    kind: tuple[str, str, str, str],
    lcsc: str = "",
    *,
    assembled: bool = True,
    side: base_models.BoardSide = base_models.BoardSide.FRONT,
) -> driver_models.PartSpec:
    symbol_library, symbol, footprint_library, footprint = kind
    return driver_models.PartSpec(
        reference=reference,
        value=value,
        symbol_library=symbol_library,
        symbol=symbol,
        footprint_library=footprint_library,
        footprint=footprint,
        lcsc=lcsc,
        assembled=assembled,
        side=side,
    )


def _header_pins(net: str) -> list[str]:
    return [f"{HEADER_REFERENCE}.{number}" for number, pin_net in enumerate(constants.CHAIN_PIN_NETS, start=1) if pin_net == net]


def _hole_pins(net: str) -> list[str]:
    return [f"{WIRE_HOLES_REFERENCE}.{number}" for number, pin_net in enumerate(WIRE_HOLE_NETS, start=1) if pin_net == net]


def _pogo_pins(net: str) -> list[str]:
    return [f"{POGO_REFERENCE}.{number}" for number, pin_net in enumerate(POGO_PAD_NETS, start=1) if pin_net == net]
