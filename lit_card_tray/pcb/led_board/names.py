"""Names, reference designators and library ids of the LED board shared by its schematic and board builders."""

from lit_card_tray import constants
from lit_card_tray.pcb import mounting

BOARD_NAME: str = "led_board"
"""Project file stem and output directory name."""

BOARD_REVISION: str = "A"
"""Revision letter of the board, printed on the silkscreen and in the title block of the schematic."""

LED_SYMBOL: str = "LED"
"""Project library symbol of the LEDs (copy of ``Device:LED``)."""

RESISTOR_SYMBOL: str = "R"
"""Project library symbol of the resistors (copy of ``Device:R``)."""

BACK_END_SYMBOL: str = "Conn_01x08"
"""Project library symbol of the back-end pad row (copy of ``Connector_Generic:Conn_01x08``)."""

FRONT_END_SYMBOL: str = "Conn_01x04"
"""Project library symbol of the front-end pad row (copy of ``Connector_Generic:Conn_01x04``)."""

LED_FOOTPRINT: str = "LED_0603_1608Metric"
"""Footprint of the LEDs (copy of ``LED_SMD:LED_0603_1608Metric``)."""

RESISTOR_FOOTPRINT: str = "R_0603_1608Metric"
"""Footprint of the resistors (copy of ``Resistor_SMD:R_0603_1608Metric``)."""

BACK_END_FOOTPRINT: str = "Edge_Pads_Back_End_1x08_P2.54mm"
"""Custom footprint of the back-end pad row (J1): eight pads on the back copper, placed on the back side."""

FRONT_END_FOOTPRINT: str = "Edge_Pads_Front_End_1x04_P2.54mm"
"""Custom footprint of the front-end pad row (J2): four pads on the back copper, placed on the back side."""

LED_ANODE_PIN: str = "2"
"""Pin and pad number of the LED anode."""

LED_CATHODE_PIN: str = "1"
"""Pin and pad number of the LED cathode."""

RESISTOR_INNER_PIN: str = "1"
"""Resistor pin toward the LED (the pad toward -y)."""

RESISTOR_OUTER_PIN: str = "2"
"""Resistor pin toward the cathode rail (the pad toward +y)."""

LED_PREFIX: str = "D"
"""Reference prefix of the LEDs."""

RESISTOR_PREFIX: str = "R"
"""Reference prefix of the resistors."""

BACK_END_CONNECTOR: str = "J1"
"""Reference of the back-end pad row (the driver end)."""

FRONT_END_CONNECTOR: str = "J2"
"""Reference of the front-end pad row (the seam end)."""

HOLE_PREFIX: str = mounting.REFERENCE_PREFIX
"""Reference prefix of the mounting holes."""


def lib_id(footprint_name: str) -> str:
    """Project library id (``lit_card_tray:name``) of a footprint."""
    return f"{constants.PCB_LIBRARY_NAME}:{footprint_name}"


def site_number(slot_index: int, led_index: int) -> int:
    """One-based running number of an LED site: slot_index * LEDS_PER_SLOT + led_index + 1."""
    return slot_index * constants.LEDS_PER_SLOT + led_index + 1


def led_reference(slot_index: int, led_index: int) -> str:
    """Reference designator of the LED at a slot and LED index (D1 to D36)."""
    return f"{LED_PREFIX}{site_number(slot_index, led_index)}"


def resistor_reference(slot_index: int, led_index: int) -> str:
    """Reference designator of the resistor at a slot and LED index (R1 to R36)."""
    return f"{RESISTOR_PREFIX}{site_number(slot_index, led_index)}"
