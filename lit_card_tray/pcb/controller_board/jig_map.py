"""
``jig_pinout.md`` of the controller board: what each pogo pin of the driver board's test jig touches on this board, for
the Pico software that programs and tests it on the unchanged jig.

The jig's side of every row (its pin places, what it connects to each pin and the ratio an ADC sees) is read from the jig
board's design; the controller board's side is read from the dump of the built board. Only the expected values are
written out here.
"""

from lit_card_tray import constants
from lit_card_tray.pcb import models
from lit_card_tray.pcb.controller_board import design, testpoints
from lit_card_tray.pcb.controller_board import models as controller_models
from lit_card_tray.pcb.driver_board import contact_table
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.driver_board import testpoints as driver_testpoints
from lit_card_tray.pcb.test_jig import design as jig_design
from lit_card_tray.pcb.test_jig import models as jig_models

PINOUT_NAME: str = "jig_pinout.md"
"""File name of the table, written next to ``test_points.csv``."""

_BUS_EXPECTED: str = "with the rail on, 3.3 V while the bus is idle; with it off, 0 V, held low by the firmware"

_EXPECTED: dict[str, str] = {
    "DBG_TX": "serial output of the board; 3.3 V while idle",
    "+5V": "4.3 to 4.6 V (the board's supply, behind R20)",
    "SDA": _BUS_EXPECTED,
    "SCL": _BUS_EXPECTED,
    "STATUS": "0 or 3.3 V, driven by the firmware",
    "SW_EN": "0 V with the rail off, 3.3 V with it on",
    "BTN1_RAW": "3.3 V; 0 V while the Pico pulls it low to press the button",
    "USB_SENSE": "0 V with hole 3 open (R16 holds it low), about 2.5 V with 5 V on it; GP2 high means a charger is "
    "present, only while the board is powered",
    "VBUS": "0 V with the rail off, about 4.5 V with it on",
    "VIN_LDO": "3.5 to 4.2 V (0.7 to 0.9 V at the ADC)",
    "LIGHT_RAW": "with no sensor: 0 V with LIGHT_PWR low, 1.085 V with it high (0.221 V at the ADC)",
    "UPDI": "3.3 V while idle; programming port",
    "+3V3": "3.3 V",
}
"""What the Pico software finds at each signal of a good board, by controller net."""

_GROUND_EXPECTED: str = "0 V"

_BARE_CONTACT: str = "no contact (solder mask)"
_BARE_MONITORED_EXPECTED: str = "follows BIAS (GP14): nothing is touched"
_BARE_DIVIDER_EXPECTED: str = "0 V: the jig's divider pulls its own pin to ground"
_BARE_FLOATING_EXPECTED: str = "floating: the ADC reads what the multiplexer capacitor held"

_RULES: tuple[str, ...] = (
    "Identify the board before every run. Power it, check 3.3 V on P32, and hold the microcontroller in reset over UPDI "
    "(P30), so that its pins float whatever firmware it has. A controller board is one where, with the Pico's pull-up "
    "switched on, P9 is still low after 100 us and high after 20 ms (C11), P1 is still low after 100 us (C12), P15 is at "
    "least 3.0 V with VBUS minus it -0.15 to 1.0 V (the regulator input behind R1), P9 does not return high by itself "
    "within 150 us of being pulled low and released, and VBUS minus P10 is not a steady 0.2 to 1.0 V. A driver board is "
    "one where P9 does return high within 150 us (R2), VBUS minus P10 is a steady 0.2 to 1.0 V (D1), P22 to P29 are not "
    "all low with BIAS (GP14) high, and neither P9 nor P1 rises slowly. Refuse anything else. An open contact is never "
    "evidence for a controller board, and GP2 is not driven for this. Derived from the netlists and data sheets, not "
    "measured.",
    "A pin without a contact presses on solder mask over the ground pour or bare laminate. Where the mask has worn "
    "through it reads ground; nothing depends on its reading.",
    "Do not put the wrong firmware on a board. Driver board firmware on a controller board drives port A, which is "
    "harmless only while the count jumpers are open. Controller board firmware on a driver board drives PF0 high into "
    "ADDR0, which is a short to ground if SJ1 is closed.",
    "The software in firmware/test_jig identifies the board and refuses a mismatch with its active selection.",
    "Never drive GP4 or GP5 high: use them as open-drain bus lines. The firmware holds SDA and SCL low while its rail is "
    "off, and R5 and R6 of the jig then draw about 0.7 mA each from the board's 3.3 V.",
    "The supply comes through R20, so the board sees about 4.3 to 4.6 V and its firmware takes the 300 ms timeout path. "
    "When the board turns its rail on, C8 and C9 charge through R20 (45 to 76 mA peak, below the 100 mA trip) and the "
    "input dips to about 3.3 to 3.5 V for 10 to 15 ms.",
    "The board has no serial input. GP2 drives the charger sense input (TP1): high means a charger is present. Drive it "
    "high only while the board is powered; otherwise hold it low or release it. GP3 receives the debug output of the board, with a PIO program (not verified).",
    "The jig cannot load the rail. Q1 under load, the copper drop and the current sharing of the J2 pins need the load "
    "test of the fabrication notes.",
)


def rows(dump: models.BoardDump) -> list[controller_models.JigRow]:
    """One row per pogo pin of the jig in pin order."""
    contacts = {(row.reference, row.pad): row for row in contact_table.surface_rows(dump)}
    return [_row(pogo, contacts) for pogo in jig_design.pogo_contacts()]


def pinout_markdown(dump: models.BoardDump) -> str:
    """The generated document: the pin table and the rules for the Pico software."""
    lines = [
        f"# Card row controller on the driver board test jig: pin table (revision {design.BOARD_REVISION})",
        "",
        "Generated by `python -m lit_card_tray.pcb.build controller_board`; do not edit.",
        "",
        f"The board goes on the jig of the driver board (revision {constants.TEST_JIG_REVISION}) as a driver board does: "
        "back down, J4 edge at the edge marked J4 EDGE, four screws. The Pico program is the same for both boards.",
        "",
        "Positions are in millimetres: in the jig frame, and in the board frame as seen from the front. The ratio is the "
        "voltage at the jig's ADC divided by the voltage at the pad.",
        "",
        "| Pin | Jig x, y | Board x, y | Contact | Controller net | Jig net | Jig circuit | Ratio | Expected |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        *(_table_line(row) for row in rows(dump)),
        "",
        "## Rules for the Pico software",
        "",
        *(f"{number}. {rule}" for number, rule in enumerate(_RULES, start=1)),
        "",
    ]
    return "\n".join(lines)


###### PRIVATE ######


def _row(
    pogo: jig_models.PogoContact, contacts: dict[tuple[str, str], driver_models.ContactRow]
) -> controller_models.JigRow:
    if pogo.contact in {place.reference for place in testpoints.bare_places()}:
        return _bare_row(pogo)
    reference, _, pad = pogo.contact.partition(".")
    contact = contacts[(reference, pad or "1")]
    expected = _GROUND_EXPECTED if contact.net == "GND" else _EXPECTED[contact.net]
    return controller_models.JigRow(
        pin=pogo.reference,
        jig_x=pogo.x,
        jig_y=pogo.y,
        board_x=contact.x,
        board_y=contact.y,
        contact=pogo.contact,
        net=contact.net,
        jig_net=pogo.net,
        circuit=_circuit(pogo.net),
        ratio=_ratio(pogo.net),
        expected=expected,
    )


def _bare_row(pogo: jig_models.PogoContact) -> controller_models.JigRow:
    """The row of a pin that presses on solder mask."""
    place = next(point for point in driver_testpoints.test_points() if point.reference == pogo.contact)
    if _monitor_links(pogo.net):
        expected = _BARE_MONITORED_EXPECTED
    elif any("/" in link for link in _mux_links(pogo.net)):
        expected = _BARE_DIVIDER_EXPECTED
    else:
        expected = _BARE_FLOATING_EXPECTED
    return controller_models.JigRow(
        pin=pogo.reference,
        jig_x=pogo.x,
        jig_y=pogo.y,
        board_x=place.x,
        board_y=place.y,
        contact=_BARE_CONTACT,
        net="-",
        jig_net=pogo.net,
        circuit=_circuit(pogo.net),
        ratio=_ratio(pogo.net),
        expected=expected,
    )


def _table_line(row: controller_models.JigRow) -> str:
    ratio = "-" if row.ratio is None else f"{row.ratio:.4f}"
    return (
        f"| {row.pin} | {row.jig_x:g}, {row.jig_y:g} | {row.board_x:g}, {row.board_y:g} | {row.contact} | {row.net} | "
        f"{row.jig_net} | {row.circuit} | {ratio} | {row.expected} |"
    )


#### The jig's circuit at one pin ####


def _circuit(jig_net: str) -> str:
    """Everything the jig connects to a pogo pin's net, from the jig's netlist."""
    if jig_net == jig_design.DUT_GROUND_NET:
        return "GND"
    links = [*_direct_links(jig_net), *_monitor_links(jig_net), *_mux_links(jig_net), *_resistor_links(jig_net)]
    return "; ".join(links) if links else "nothing"


def _direct_links(jig_net: str) -> list[str]:
    return [entry.name for entry in jig_design.PICO_PIN_MAP if entry.net == jig_net]


def _monitor_links(jig_net: str) -> list[str]:
    """The Pico pin that reads the net through the line monitor, if the net is one of the monitor's inputs."""
    jig_nets = jig_design.net_of_pin()
    pico_names = _pico_names()
    links: list[str] = []
    for input_pin, output_pin in zip(jig_design.MONITOR_INPUT_PINS, jig_design.MONITOR_OUTPUT_PINS, strict=True):
        if jig_nets.get(f"{jig_design.MONITOR}.{input_pin}") == jig_net:
            output_net = jig_nets[f"{jig_design.MONITOR}.{output_pin}"]
            links.append(f"{pico_names[output_net]} through {jig_design.MONITOR} (74AHC541)")
    return links


def _mux_links(jig_net: str) -> list[str]:
    letters = {jig_design.MUX_A: "A", jig_design.MUX_B: "B"}
    values = _jig_values()
    links: list[str] = []
    for channel in jig_design.mux_channels():
        if channel.measured.source_net != jig_net:
            continue
        resistors = f"{channel.measured.top} {values[channel.measured.top]}"
        if channel.measured.bottom is not None:
            resistors += f" / {channel.measured.bottom} {values[channel.measured.bottom]}"
        links.append(f"mux {letters[channel.mux]} channel {channel.channel} through {resistors}")
    return links


def _resistor_links(jig_net: str) -> list[str]:
    """The resistors of the net that lead to a Pico pin or to another pogo net (those into a multiplexer are in
    ``_mux_links``), and the sense resistor from the switched supply."""
    jig_nets = jig_design.net_of_pin()
    values = _jig_values()
    pico_names = _pico_names()
    links: list[str] = []
    for pin in jig_design.nets()[jig_net]:
        reference, number = pin.split(".")
        if not reference.startswith("R"):
            continue
        other = jig_nets[f"{reference}.{'2' if number == '1' else '1'}"]
        if other.startswith(jig_design.DUT_NET_PREFIX):
            links.append(f"{reference} {values[reference]} to {other}")
        elif other in pico_names:
            links.append(f"{pico_names[other]} through {reference} {values[reference]}")
        elif other == "V_SW":
            links.append(f"{reference} {values[reference]} from V_SW")
    return links


def _ratio(jig_net: str) -> float | None:
    """Ratio of the multiplexer channel or of the VBUS divider that measures the net; None when no ADC reads it."""
    if jig_net == jig_design.DUT_GROUND_NET:
        return None
    for channel in jig_design.mux_channels():
        if channel.measured.source_net == jig_net:
            return channel.measured.ratio
    if any(jig_design.VBUS_PICO_PIN_NAME in link for link in _resistor_links(jig_net)):
        return jig_design.VBUS_DIVIDER_OHMS / (2 * jig_design.VBUS_DIVIDER_OHMS)
    return None


def _pico_names() -> dict[str, str]:
    """Name of the Pico pin on each net of a signal."""
    return {entry.net: entry.name for entry in jig_design.PICO_PIN_MAP if entry.net not in ("", "GND", "+3V3", "+5V")}


def _jig_values() -> dict[str, str]:
    return {part.reference: part.value for part in jig_design.parts()}
