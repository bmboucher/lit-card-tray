"""
The test jig PCB design as data: parts, pogo pins, the netlist, the Pico pin map and the multiplexer channel tables.

The netlist is written as tables of ``reference.pin`` strings per net. Both the schematic generator and the board generator
derive from these tables (the board takes its nets from the netlist KiCad exports from the schematic).
"""

import collections.abc

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import geometry
from lit_card_tray.pcb import mounting
from lit_card_tray.pcb.test_jig import models

BOARD_NAME: str = constants.TEST_JIG_BOARD_NAME
"""Project file stem and output directory name."""

BOARD_REVISION: str = constants.TEST_JIG_REVISION
"""Revision letter of the board."""

POGO_COUNT: int = 32
"""Number of pogo pins: TP1 to TP29 and the three pads of J5."""

DUT_GROUND_NET: str = "GND"
"""Net of the pogo pins that touch a ground contact of the board under test."""

DUT_NET_PREFIX: str = "DUT_"
"""Prefix of the jig net of a pogo pin."""

PICO: str = "U1"
MUX_A: str = "U2"
MUX_B: str = "U3"
MONITOR: str = "U4"
"""References of the Pico, the two multiplexers and the line monitor."""

MUX_SELECT_PINS: tuple[str, str, str] = ("11", "10", "9")
"""Pins S0, S1, S2 of a 74HC4051."""

MUX_COMMON_PIN: str = "3"
MUX_CHANNEL_PINS: tuple[str, ...] = ("13", "14", "15", "12", "1", "5", "2", "4")
"""Pin of the channel 0 to 7 input of a 74HC4051 (X0 to X7)."""

MUX_GROUND_PINS: tuple[str, ...] = ("6", "7", "8")
"""Enable (active low), VEE and GND of a 74HC4051, all tied to ground."""

MUX_SUPPLY_PIN: str = "16"

MONITOR_INPUT_PINS: tuple[str, ...] = ("2", "3", "4", "5", "6", "7", "8", "9")
MONITOR_OUTPUT_PINS: tuple[str, ...] = ("18", "17", "16", "15", "14", "13", "12", "11")
"""Pins A0 to A7 and Y0 to Y7 of the 74AHC541 (input k drives output k)."""

MONITOR_GROUND_PINS: tuple[str, ...] = ("1", "10", "19")
MONITOR_SUPPLY_PIN: str = "20"

LINES: tuple[str, ...] = constants.BACK_END_PAD_NAMES
"""The eight output lines of the board under test: L0 P0 L1 P1 L2 P2 L3 P3."""

PICO_PIN_MAP: tuple[models.PicoPin, ...] = (
    models.PicoPin(pin="1", name="GP0", net="UPDI_TX"),
    models.PicoPin(pin="2", name="GP1", net="UPDI_RX"),
    models.PicoPin(pin="3", name="GND", net="GND"),
    models.PicoPin(pin="4", name="GP2", net="PF3_IN"),
    models.PicoPin(pin="5", name="GP3", net="PF4_IN"),
    models.PicoPin(pin="6", name="GP4", net="DUT_SDA"),
    models.PicoPin(pin="7", name="GP5", net="DUT_SCL"),
    models.PicoPin(pin="8", name="GND", net="GND"),
    models.PicoPin(pin="9", name="GP6", net="MON_L0"),
    models.PicoPin(pin="10", name="GP7", net="MON_P0"),
    models.PicoPin(pin="11", name="GP8", net="MON_L1"),
    models.PicoPin(pin="12", name="GP9", net="MON_P1"),
    models.PicoPin(pin="13", name="GND", net="GND"),
    models.PicoPin(pin="14", name="GP10", net="MON_L2"),
    models.PicoPin(pin="15", name="GP11", net="MON_P2"),
    models.PicoPin(pin="16", name="GP12", net="MON_L3"),
    models.PicoPin(pin="17", name="GP13", net="MON_P3"),
    models.PicoPin(pin="18", name="GND", net="GND"),
    models.PicoPin(pin="19", name="GP14", net="BIAS"),
    models.PicoPin(pin="20", name="GP15", net="NFAULT_IO"),
    models.PicoPin(pin="21", name="GP16", net="PWR_EN"),
    models.PicoPin(pin="22", name="GP17", net="MUX_S0"),
    models.PicoPin(pin="23", name="GND", net="GND"),
    models.PicoPin(pin="24", name="GP18", net="MUX_S1"),
    models.PicoPin(pin="25", name="GP19", net="MUX_S2"),
    models.PicoPin(pin="26", name="GP20", net="START"),
    models.PicoPin(pin="27", name="GP21", net="LED_PASS"),
    models.PicoPin(pin="28", name="GND", net="GND"),
    models.PicoPin(pin="29", name="GP22", net="LED_FAIL"),
    models.PicoPin(pin="30", name="RUN", net=""),
    models.PicoPin(pin="31", name="GP26/ADC0", net="MUXA_COM"),
    models.PicoPin(pin="32", name="GP27/ADC1", net="MUXB_COM"),
    models.PicoPin(pin="33", name="AGND", net="GND"),
    models.PicoPin(pin="34", name="GP28/ADC2", net="VBUS_SENSE"),
    models.PicoPin(pin="35", name="ADC_VREF", net=""),
    models.PicoPin(pin="36", name="3V3", net="+3V3"),
    models.PicoPin(pin="37", name="3V3_EN", net=""),
    models.PicoPin(pin="38", name="GND", net="GND"),
    models.PicoPin(pin="39", name="VSYS", net="+5V"),
    models.PicoPin(pin="40", name="VBUS", net=""),
)
"""The Pico pin map: pin number, pin name and net of each pin; an empty net is a pin left unconnected. The Pico pads of the
netlist are made from it, and ``jig_pinout.md`` lists it."""

PICO_PASSIVE_PINS: tuple[str, ...] = ("33",)
"""Pico pins whose electrical type is made passive in the project copy of the symbol (AGND is a power output like GND, and
ERC reports two power outputs on one net)."""

MUX_A_ORDER: tuple[str, ...] = ("VSW_SENSE", "3V3", "VM", "STATUS", "NSLEEP", "ADDR0", "ADDR1", "ADDR2")
"""Signal of channel 0 to 7 of multiplexer A."""

MUX_B_ORDER: tuple[str, ...] = (
    "VINT_U4",
    "VCP_U4",
    "VINT_U5",
    "VCP_U5",
    "VINT_U3",
    "VCP_U3",
    "VINT_U2",
    "VCP_U2",
)
"""Signal of channel 0 to 7 of multiplexer B."""

SENSE_RESISTOR: str = "R20"
"""Reference of the resistor between the switched supply V_SW and the VBUS of the board under test."""

SENSE_OHMS: float = 22.0
"""Resistance of the sense resistor."""

SENSE_WATTS: float = 1.0
"""Power rating of the sense resistor."""

VBUS_DIVIDER_OHMS: float = 100e3
"""R23 (from DUT_VBUS) and R24 (to ground) of the VBUS divider are both this value; the ratio is 0.5."""

VBUS_PICO_PIN_NAME: str = "GP28"
"""Pico pin that reads the divided VBUS."""

POWER_NETS: tuple[str, ...] = ("+5V_IN", "+5V", "V_SW", "DUT_VBUS", "GND")
"""Nets of the Power class, routed with ``TEST_JIG_POWER_TRACK_WIDTH``."""

RAIL_3V3_NETS: tuple[str, ...] = ("+3V3", "DUT_3V3")
"""Nets of the 3.3 V class."""

FLAGGED_NETS: tuple[str, ...] = ("+5V",)
"""Nets that no power output pin drives; each gets a power flag in the schematic."""

RESISTOR_FOOTPRINT: str = "R_Axial_P10.16mm_Open"
LED_FOOTPRINT: str = "LED_D5.0mm"
GREEN_LED_FOOTPRINT: str = "LED_D5.0mm_Green"
"""Copy of the standard LED footprint with the model of a green LED (D2); the pads are the same."""
"""Custom footprint of the axial resistors (no silkscreen body, so the label fits between the pads)."""

BODY_HEIGHTS: dict[str, float | None] = {
    "RaspberryPi_Pico_Common_THT": 8.5,
    "DIP-16_W7.62mm": 9.2,
    "DIP-20_W7.62mm": 9.2,
    "TO-92_Inline": 5.0,
    "D_DO-41_SOD81_P10.16mm_Horizontal": 2.7,
    "LED_D5.0mm": 8.7,
    GREEN_LED_FOOTPRINT: 8.7,
    "SW_PUSH_6mm": 4.3,
    "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal": 10.0,
    "CP_Radial_D6.3mm_P2.50mm": 12.7,
    "C_Rect_L4.6mm_W3.8mm_P2.50mm_MKS02_FKP02": 7.4,
    "C_Rect_L4.0mm_W2.5mm_P2.50mm": 4.7,
    RESISTOR_FOOTPRINT: 2.5,
    "R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal": 4.5,
    "PogoPin_MillMax_7939": constants.POGO_FREE_HEIGHT,
    mounting.FOOTPRINT_NAME: None,
}
"""Height of the body above the board of each footprint (datasheet maximum, rounded up; a DIP includes its socket)."""

BOM_ONLY_ITEMS: tuple[models.BomOnlyItem, ...] = (
    models.BomOnlyItem(
        quantity=2, manufacturer="Sullins Connector Solutions", mpn="PPTC201LFBN-RC", digikey="S7018-ND",
        description="1x20 female header, 2.54 mm pitch, for the Pico", references="U1 sockets",
    ),
    models.BomOnlyItem(
        quantity=2, manufacturer="Sullins Connector Solutions", mpn="PRPC020SAAN-RC", digikey="S1011EC-20-ND",
        description="1x20 male header, 2.54 mm, for the Pico (not needed for a Pico 2 WH)", references="U1 headers",
    ),
    models.BomOnlyItem(
        quantity=2, manufacturer="On Shore Technology", mpn="ED16DT", digikey="ED3046-5-ND",
        description="DIP socket, 16 positions", references="U2 U3 sockets",
    ),
    models.BomOnlyItem(
        quantity=1, manufacturer="On Shore Technology", mpn="ED20DT", digikey="ED3054-5-ND",
        description="DIP socket, 20 positions", references="U4 socket",
    ),
    models.BomOnlyItem(
        quantity=4, manufacturer="3M", mpn="SJ-5003", digikey="SJ5003-0-ND",
        description="Adhesive rubber foot, black, 11.18 mm diameter, 5.0 mm tall", references="feet",
    ),
)
"""Parts that are bought for the jig and have no footprint on the PCB."""

POGO_FOOTPRINT: str = "PogoPin_MillMax_7939"
"""Custom footprint of a pogo pin: one plated hole with a round pad on both layers."""

type _Connect = collections.abc.Callable[..., None]

_RESISTOR = models.PartKind(symbol_library="Device", symbol="R", footprint_library="", footprint=RESISTOR_FOOTPRINT)
_POWER_RESISTOR = models.PartKind(
    symbol_library="Device", symbol="R", footprint_library="Resistor_THT",
    footprint="R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal",
)
_CAP_SMALL = models.PartKind(
    symbol_library="Device", symbol="C", footprint_library="Capacitor_THT", footprint="C_Rect_L4.0mm_W2.5mm_P2.50mm"
)
_CAP_LARGE = models.PartKind(
    symbol_library="Device", symbol="C", footprint_library="Capacitor_THT",
    footprint="C_Rect_L4.6mm_W3.8mm_P2.50mm_MKS02_FKP02",
)

_YAGEO = "Yageo"
_RESISTOR_FAMILIES: tuple[models.ResistorFamily, ...] = (
    models.ResistorFamily(
        value="1k", numbers=(1, 2, 3, 4, 7), mpn="MFR-25FBF52-1K", digikey="1.00KXBK-ND", description="1 kohm 1 % 0.25 W axial"
    ),
    models.ResistorFamily(
        value="4.7k", numbers=(5, 6, 16), mpn="MFR-25FRF52-4K7", digikey="13-MFR-25FRF52-4K7CT-ND",
        description="4.7 kohm 1 % 0.25 W axial",
    ),
    models.ResistorFamily(
        value="10k", numbers=(*range(8, 16), 19, *range(29, 34)), mpn="MFR-25FBF52-10K", digikey="10.0KXBK-ND",
        description="10 kohm 1 % 0.25 W axial",
    ),
    models.ResistorFamily(
        value="100k", numbers=(17, 25, 26, 27, 28, *range(42, 50)), mpn="MFR-25FRF52-100K",
        digikey="13-MFR-25FRF52-100KCT-ND", description="100 kohm 1 % 0.25 W axial",
    ),
    models.ResistorFamily(
        value="2.2k", numbers=(18,), mpn="MFR-25FBF52-2K2", digikey="MFR-25FBF52-2K2-ND", description="2.2 kohm 1 % 0.25 W axial"
    ),
    models.ResistorFamily(
        value="390k", numbers=tuple(range(34, 42)), mpn="MFR-25FBF52-390K", digikey="13-MFR-25FBF52-390K-ND",
        description="390 kohm 1 % 0.25 W axial",
    ),
    models.ResistorFamily(
        value="330R", numbers=(50, 51), mpn="MFR-25FBF52-330R", digikey="MFR-25FBF52-330R-ND",
        description="330 ohm 1 % 0.25 W axial",
    ),
)


def parts() -> list[models.PartSpec]:
    """Every part of the board in reference order (the mounting holes are board-only and not parts)."""
    result = [
        *_pogo_parts(),
        *_resistor_parts(),
        *_capacitor_parts(),
        *_active_parts(),
        *_misc_parts(),
    ]
    return sorted(result, key=lambda part: reference_sort_key(part.reference))


def reference_sort_key(reference: str) -> tuple[str, int]:
    """Sort key: prefix letters, then the number."""
    prefix = reference.rstrip("0123456789")
    return prefix, int(reference[len(prefix) :])


def jig_net(dut_net: str) -> str:
    """Net of a pogo pad on the jig for a contact of the board under test: ``DUT_`` and the net, ground unchanged."""
    if dut_net == DUT_GROUND_NET:
        return DUT_GROUND_NET
    return f"{DUT_NET_PREFIX}{dut_net.lstrip('+')}"


def pogo_contacts() -> list[models.PogoContact]:
    """The 32 pogo pins in the order of the contact table: P1 to P29 touch TP1 to TP29, P30 to P32 the pads of J5."""
    pins = geometry.pogo_pins()
    return [
        models.PogoContact(
            reference=f"P{number}",
            contact=pin.name,
            dut_net=pin.net,
            net=jig_net(pin.net),
            x=pin.position.x,
            y=pin.position.y,
        )
        for number, pin in enumerate(pins, start=1)
    ]


def mux_inputs_a() -> list[models.MuxInput]:
    """The eight signals of multiplexer A in channel order (channel k is entry k)."""
    return [_MUX_A_SIGNALS[name] for name in MUX_A_ORDER]


def mux_inputs_b() -> list[models.MuxInput]:
    """The eight signals of multiplexer B in channel order."""
    return [_mux_b_signals()[name] for name in MUX_B_ORDER]


def mux_channels() -> list[models.MuxChannel]:
    """The channel tables of both multiplexers: U2 (A) then U3 (B), channel 0 to 7."""
    return [
        models.MuxChannel(mux=mux, channel=channel, pin=MUX_CHANNEL_PINS[channel], measured=signal)
        for mux, signals in ((MUX_A, mux_inputs_a()), (MUX_B, mux_inputs_b()))
        for channel, signal in enumerate(signals)
    ]


def nets() -> dict[str, list[str]]:
    """The netlist: net name to its ``reference.pin`` entries, written out from the design tables."""
    table: dict[str, list[str]] = {}

    def connect(net: str, *pins: str) -> None:
        table.setdefault(net, []).extend(pins)

    _pico_pin_nets(connect)
    _power_nets(connect)
    _pico_nets(connect)
    _dut_interface_nets(connect)
    _monitor_nets(connect)
    _mux_nets(connect)
    for contact in pogo_contacts():
        connect(contact.net, f"{contact.reference}.1")
    return table


def no_connects() -> list[str]:
    """Pins that carry a no-connect flag: ``reference.pin``."""
    return [f"{PICO}.{entry.pin}" for entry in PICO_PIN_MAP if not entry.net]


def net_of_pin() -> dict[str, str]:
    """Net of every connected ``reference.pin``."""
    return {pin: net for net, pins in nets().items() for pin in pins}


###### PRIVATE ######

#### Signals of the multiplexers ####

_MUX_A_SIGNALS: dict[str, models.MuxInput] = {
    "VSW_SENSE": models.MuxInput(
        signal="VSW_SENSE", source_net="V_SW", node_net="VSW_SENSE", top="R21", top_ohms=100e3, bottom="R22", bottom_ohms=100e3
    ),
    "3V3": models.MuxInput(
        signal="3V3", source_net="DUT_3V3", node_net="MUXA_3V3", top="R25", top_ohms=100e3, bottom="R26", bottom_ohms=100e3
    ),
    "VM": models.MuxInput(
        signal="VM", source_net="DUT_VM", node_net="MUXA_VM", top="R27", top_ohms=100e3, bottom="R28", bottom_ohms=100e3
    ),
    "STATUS": models.MuxInput(
        signal="STATUS", source_net="DUT_STATUS", node_net="MUXA_STATUS", top="R29", top_ohms=10e3, bottom=None, bottom_ohms=None
    ),
    "NSLEEP": models.MuxInput(
        signal="NSLEEP", source_net="DUT_NSLEEP", node_net="MUXA_NSLEEP", top="R30", top_ohms=10e3, bottom=None, bottom_ohms=None
    ),
    "ADDR0": models.MuxInput(
        signal="ADDR0", source_net="DUT_ADDR0", node_net="MUXA_ADDR0", top="R31", top_ohms=10e3, bottom=None, bottom_ohms=None
    ),
    "ADDR1": models.MuxInput(
        signal="ADDR1", source_net="DUT_ADDR1", node_net="MUXA_ADDR1", top="R32", top_ohms=10e3, bottom=None, bottom_ohms=None
    ),
    "ADDR2": models.MuxInput(
        signal="ADDR2", source_net="DUT_ADDR2", node_net="MUXA_ADDR2", top="R33", top_ohms=10e3, bottom=None, bottom_ohms=None
    ),
}

_MUX_B_SIGNAL_ORDER: tuple[str, ...] = (
    "VINT_U4", "VCP_U4", "VINT_U5", "VCP_U5", "VINT_U3", "VCP_U3", "VINT_U2", "VCP_U2",
)
"""Signal of each divider pair of multiplexer B: the tops are R34 to R41 and the bottoms R42 to R49 in this order."""

_BIAS_FIRST: int = 8
"""Number of the first bias resistor (R8 to R15, one per output line)."""
_MUX_B_TOP_FIRST: int = 34
_MUX_B_BOTTOM_FIRST: int = 42
_MUX_B_TOP_OHMS: float = 390e3
_MUX_B_BOTTOM_OHMS: float = 100e3


def _mux_b_signals() -> dict[str, models.MuxInput]:
    result: dict[str, models.MuxInput] = {}
    for index, signal in enumerate(_MUX_B_SIGNAL_ORDER):
        result[signal] = models.MuxInput(
            signal=signal,
            source_net=f"{DUT_NET_PREFIX}{signal}",
            node_net=f"MUXB_{signal}",
            top=f"R{_MUX_B_TOP_FIRST + index}",
            top_ohms=_MUX_B_TOP_OHMS,
            bottom=f"R{_MUX_B_BOTTOM_FIRST + index}",
            bottom_ohms=_MUX_B_BOTTOM_OHMS,
        )
    return result


#### Parts ####


def _kind(symbol_library: str, symbol: str, footprint_library: str, footprint: str) -> models.PartKind:
    return models.PartKind(
        symbol_library=symbol_library, symbol=symbol, footprint_library=footprint_library, footprint=footprint
    )


def _part(
    reference: str,
    value: str,
    kind: models.PartKind,
    *,
    manufacturer: str,
    mpn: str,
    digikey: str = "",
    description: str,
    purchased: bool = True,
    quantity_to_buy: int | None = None,
) -> models.PartSpec:
    return models.PartSpec(
        reference=reference,
        value=value,
        symbol_library=kind.symbol_library,
        symbol=kind.symbol,
        footprint_library=kind.footprint_library,
        footprint=kind.footprint,
        manufacturer=manufacturer,
        mpn=mpn,
        digikey=digikey,
        description=description,
        purchased=purchased,
        quantity_to_buy=quantity_to_buy,
        side=base_models.BoardSide.FRONT,
    )


def _pogo_parts() -> list[models.PartSpec]:
    kind = _kind("Connector_Generic", "Conn_01x01", "", POGO_FOOTPRINT)
    return [
        _part(
            contact.reference,
            f"{contact.contact} {contact.dut_net}",
            kind,
            manufacturer=constants.POGO_MANUFACTURER,
            mpn=constants.POGO_PART_NUMBER,
            digikey="54-7939-1-15-20-89-14-11-0-ND",
            description="Pogo pin, round plunger, solder tail",
            quantity_to_buy=POGO_COUNT + constants.TEST_JIG_POGO_SPARES,
        )
        for contact in pogo_contacts()
    ]


def _resistor_parts() -> list[models.PartSpec]:
    result: list[models.PartSpec] = []
    for family in _RESISTOR_FAMILIES:
        result += [
            _part(
                f"R{number}", family.value, _RESISTOR, manufacturer=_YAGEO, mpn=family.mpn, digikey=family.digikey,
                description=family.description,
            )
            for number in family.numbers
        ]
    result.append(
        _part(
            "R20",
            "22R 1W",
            _POWER_RESISTOR,
            manufacturer="Vishay",
            mpn="MBE04140C2209FC100",
            digikey="BC4531CT-ND",
            description="22 ohm 1 % 1 W axial",
        )
    )
    result += [
        _part(
            f"R{number}",
            "100k 0.1%",
            _RESISTOR,
            manufacturer="TE Connectivity",
            mpn="YR1B100KCC",
            digikey="A105968CT-ND",
            description="100 kohm 0.1 % 0.25 W axial, 15 ppm/K",
        )
        for number in range(21, 25)
    ]
    return result


def _capacitor_parts() -> list[models.PartSpec]:
    return [
        _part(
            "C1",
            "100uF 25V",
            _kind("Device", "C_Polarized", "Capacitor_THT", "CP_Radial_D6.3mm_P2.50mm"),
            manufacturer="Panasonic",
            mpn="EEU-FM1E101",
            digikey="P12924-ND",
            description="100 uF 25 V aluminium electrolytic, 6.3 mm, 2.5 mm pitch",
        ),
        *(
            _part(
                f"C{number}",
                "100nF",
                _CAP_LARGE,
                manufacturer="KEMET",
                mpn="C320C104K5R5TA",
                digikey="399-4264-ND",
                description="100 nF 50 V radial ceramic, 2.54 mm pitch",
            )
            for number in (2, 3, 4)
        ),
        *(
            _part(
                f"C{number}",
                "10nF",
                _CAP_SMALL,
                manufacturer="KEMET",
                mpn="C315C103K5R5TA",
                digikey="399-4148-ND",
                description="10 nF 50 V radial ceramic, 2.54 mm pitch",
            )
            for number in (5, 6, 7)
        ),
    ]


def _active_parts() -> list[models.PartSpec]:
    mux = _kind("74xx", "74HC4051", "Package_DIP", "DIP-16_W7.62mm")
    led = _kind("Device", "LED", "LED_THT", LED_FOOTPRINT)
    green_led = _kind("Device", "LED", "LED_THT", GREEN_LED_FOOTPRINT)
    to92 = "Package_TO_SOT_THT"
    return [
        _part(
            "U1",
            "Pico 2 W",
            _kind("MCU_Module", "RaspberryPi_Pico", "Module", "RaspberryPi_Pico_Common_THT"),
            manufacturer="Raspberry Pi",
            mpn="Pico 2 W",
            description="Raspberry Pi Pico 2 W (the user has one), plugs into two 1x20 sockets",
            purchased=False,
        ),
        _part(
            MUX_A, "74HC4051", mux, manufacturer="Texas Instruments", mpn="CD74HC4051E", digikey="296-12810-5-ND",
            description="8-channel analog multiplexer, DIP-16",
        ),
        _part(
            MUX_B, "74HC4051", mux, manufacturer="Texas Instruments", mpn="CD74HC4051E", digikey="296-12810-5-ND",
            description="8-channel analog multiplexer, DIP-16",
        ),
        _part(
            MONITOR, "74AHC541", _kind("74xx", "74AHC541", "Package_DIP", "DIP-20_W7.62mm"),
            manufacturer="Texas Instruments", mpn="SN74AHC541N", digikey="296-4610-5-ND",
            description="Octal buffer, 5.5 V tolerant inputs, DIP-20",
        ),
        _part(
            "Q1", "2N3906", _kind("Transistor_BJT", "2N3906", to92, "TO-92_Inline"),
            manufacturer="onsemi", mpn="2N3906BU", digikey="2N3906FS-ND", description="PNP transistor, TO-92, E-B-C",
        ),
        _part(
            "Q2", "2N3904", _kind("Transistor_BJT", "2N3904", to92, "TO-92_Inline"),
            manufacturer="onsemi", mpn="2N3904BU", digikey="2N3904FS-ND", description="NPN transistor, TO-92, E-B-C",
        ),
        _part(
            "D1", "1N5817", _kind("Diode", "1N5817", "Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal"),
            manufacturer="onsemi", mpn="1N5817G", digikey="1N5817GOS-ND", description="1 A 20 V Schottky diode, DO-41",
        ),
        _part(
            "D2", "PASS", green_led, manufacturer="Kingbright", mpn="WP7113GD", digikey="754-1263-ND",
            description="Green LED, 5 mm",
        ),
        _part(
            "D3", "FAIL", led, manufacturer="Kingbright", mpn="WP7113ID", digikey="754-1264-ND", description="Red LED, 5 mm"
        ),
    ]


def _misc_parts() -> list[models.PartSpec]:
    return [
        _part(
            "SW1", "START", _kind("Switch", "SW_Push", "Button_Switch_THT", "SW_PUSH_6mm"),
            manufacturer="Omron", mpn="B3F-1000", digikey="SW400-ND", description="6 mm tactile switch",
        ),
        _part(
            "J1", "5V IN",
            _kind(
                "Connector", "Screw_Terminal_01x02", "TerminalBlock_Phoenix",
                "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
            ),
            manufacturer="Phoenix Contact", mpn="1715721", digikey="277-1263-ND",
            description="2-position screw terminal, 5.08 mm pitch, wire entry from the side",
        ),
    ]


#### Nets ####


def _power_nets(connect: _Connect) -> None:
    connect("+5V_IN", "J1.1", "D1.2")
    connect("GND", "J1.2", "C1.2", "R17.2", "R24.2", "C7.2", "SW1.2", "D2.1", "D3.1", "C2.2", "C3.2", "C4.2", "C5.2", "C6.2")
    connect("GND", *(f"{reference}.{pin}" for reference in (MUX_A, MUX_B) for pin in MUX_GROUND_PINS))
    connect("GND", *(f"{MONITOR}.{pin}" for pin in MONITOR_GROUND_PINS))
    connect("GND", *(f"{mux_input.bottom}.2" for mux_input in (*mux_inputs_a(), *mux_inputs_b()) if mux_input.bottom))
    connect("+5V", "D1.1", "C1.1", "Q1.1", "R19.1")
    connect("Q1_B", "Q1.2", "R19.2", "R18.2")
    connect("Q2_C", "Q2.3", "R18.1")
    connect("Q2_B", "Q2.2", "R16.2", "R17.1")
    connect("PWR_EN", "R16.1")
    connect("GND", "Q2.1")
    connect("V_SW", "Q1.3", "R20.1", "R21.1")
    connect("DUT_VBUS", "R20.2", "R23.1")
    connect("VBUS_SENSE", "R23.2", "R24.1", "C7.1")
    connect(
        "+3V3", f"{MUX_A}.{MUX_SUPPLY_PIN}", f"{MUX_B}.{MUX_SUPPLY_PIN}", f"{MONITOR}.{MONITOR_SUPPLY_PIN}", "C2.1", "C3.1", "C4.1"
    )


def _pico_pin_nets(connect: _Connect) -> None:
    """Every connected pin of the Pico on its net, as the pin map says."""
    for entry in PICO_PIN_MAP:
        if entry.net:
            connect(entry.net, f"{PICO}.{entry.pin}")


def _pico_nets(connect: _Connect) -> None:
    """The parts on the Pico nets that are not set elsewhere: UPDI, logic inputs, selects, analog commons, user interface."""
    connect("UPDI_TX", "R1.1")
    connect("UPDI_RX", "R2.1")
    connect("PF3_IN", "R3.1")
    connect("PF4_IN", "R4.1")
    connect("NFAULT_IO", "R7.1")
    connect("MUX_S0", *(f"{mux}.{MUX_SELECT_PINS[0]}" for mux in (MUX_A, MUX_B)))
    connect("MUX_S1", *(f"{mux}.{MUX_SELECT_PINS[1]}" for mux in (MUX_A, MUX_B)))
    connect("MUX_S2", *(f"{mux}.{MUX_SELECT_PINS[2]}" for mux in (MUX_A, MUX_B)))
    connect("MUXA_COM", f"{MUX_A}.{MUX_COMMON_PIN}", "C5.1")
    connect("MUXB_COM", f"{MUX_B}.{MUX_COMMON_PIN}", "C6.1")
    connect("START", "SW1.1")
    connect("LED_PASS", "R50.1")
    connect("LED_PASS_A", "R50.2", "D2.2")
    connect("LED_FAIL", "R51.1")
    connect("LED_FAIL_A", "R51.2", "D3.2")


def _dut_interface_nets(connect: _Connect) -> None:
    """Resistors between the Pico and the pogo nets, the I2C pull-ups."""
    connect("DUT_UPDI", "R1.2", "R2.2")
    connect("DUT_PF3", "R3.2")
    connect("DUT_PF4", "R4.2")
    connect("DUT_NFAULT", "R7.2")
    connect("DUT_SDA", "R5.1")
    connect("DUT_SCL", "R6.1")
    connect("DUT_3V3", "R5.2", "R6.2")


def _monitor_nets(connect: _Connect) -> None:
    """The output line monitor U4 and the bias resistors R8 to R15 (to the pogo nets in ``nets``)."""
    for index, line in enumerate(LINES):
        connect(f"{DUT_NET_PREFIX}{line}", f"{MONITOR}.{MONITOR_INPUT_PINS[index]}", f"R{_BIAS_FIRST + index}.1")
        connect(f"MON_{line}", f"{MONITOR}.{MONITOR_OUTPUT_PINS[index]}")
        connect("BIAS", f"R{_BIAS_FIRST + index}.2")


def _mux_nets(connect: _Connect) -> None:
    """Channel nodes and resistors of both multiplexers."""
    for mux, inputs in ((MUX_A, mux_inputs_a()), (MUX_B, mux_inputs_b())):
        for channel, measured in enumerate(inputs):
            connect(measured.node_net, f"{mux}.{MUX_CHANNEL_PINS[channel]}", f"{measured.top}.2")
            if measured.bottom is not None:
                connect(measured.node_net, f"{measured.bottom}.1")
            if measured.source_net != "V_SW":
                connect(measured.source_net, f"{measured.top}.1")
