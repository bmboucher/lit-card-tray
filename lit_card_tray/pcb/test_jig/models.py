"""Pydantic models of the test jig PCB design: parts with their purchasing data, pogo pin contacts, multiplexer channels."""

import pydantic

from lit_card_tray.pcb.driver_board import models as driver_models


class PartSpec(driver_models.PartSpec):
    """One part of the jig PCB: its library parts (from the driver board's model) and its purchasing data."""

    manufacturer: str = ""
    mpn: str = ""
    """Manufacturer part number."""
    digikey: str = ""
    """Digi-Key part number (empty when not known)."""
    description: str = ""
    purchased: bool = True
    """Whether the part is on the Digi-Key order (False for the Pico, which the user already has)."""
    quantity_to_buy: int | None = None
    """Number to order when it differs from the number on the board (the pogo pins, with their spares)."""


class PartKind(pydantic.BaseModel):
    """The library symbol and footprint of a part."""

    symbol_library: str
    symbol: str
    footprint_library: str
    footprint: str


class ResistorFamily(pydantic.BaseModel):
    """The axial resistors of one value: their numbers and purchasing data."""

    value: str
    numbers: tuple[int, ...]
    """Numbers of the references (``R`` and the number)."""
    mpn: str
    digikey: str
    description: str


class BomRow(pydantic.BaseModel):
    """One row of the Digi-Key bill of materials."""

    quantity: int
    mpn: str
    manufacturer: str
    digikey: str
    description: str
    references: str
    customer_reference: str


class BomOnlyItem(pydantic.BaseModel):
    """A part that is bought for the jig but has no footprint on the PCB (sockets, feet)."""

    quantity: int
    manufacturer: str
    mpn: str
    digikey: str = ""
    description: str
    references: str
    """What the item is for, for the customer reference column (for example ``U1 sockets``)."""


class PogoContact(pydantic.BaseModel):
    """One pogo pin of the jig and the contact of the board under test it touches."""

    reference: str
    """Reference of the pogo pin on the jig PCB (``P1`` to ``P32``)."""
    contact: str
    """Name of the contact of the board under test (``TP3`` or ``J5.1``)."""
    dut_net: str
    """Net of the contact on the board under test."""
    net: str
    """Net of the pin's pad on the jig PCB."""
    x: float
    y: float
    """Centre of the pin in the jig frame."""


class MuxInput(pydantic.BaseModel):
    """What one input of a multiplexer measures: the net and the resistors between it and the multiplexer pin."""

    signal: str
    """Short name used by the test software (``3V3``, ``VM``, ``VINT_U4``)."""
    source_net: str
    """Net that is measured."""
    node_net: str
    """Net of the multiplexer pin."""
    top: str
    """Reference of the resistor from the source net to the node."""
    top_ohms: float
    bottom: str | None
    """Reference of the resistor from the node to ground (None for a series resistor only)."""
    bottom_ohms: float | None

    @property
    def ratio(self) -> float:
        """Voltage at the node divided by the voltage of the source (a series resistor into the high-impedance ADC input
        gives 1)."""
        if self.bottom_ohms is None:
            return 1.0
        return self.bottom_ohms / (self.top_ohms + self.bottom_ohms)


class MuxChannel(pydantic.BaseModel):
    """One channel of a 74HC4051: the select code, the multiplexer pin and what it measures."""

    mux: str
    """Reference of the multiplexer (``U2`` or ``U3``)."""
    channel: int
    """Channel number 0 to 7: the value of S2 S1 S0."""
    pin: str
    """Pin number of the channel's input on the multiplexer."""
    measured: MuxInput


class PicoPin(pydantic.BaseModel):
    """One pin of the Pico and the net it is on (an empty net is a pin left unconnected)."""

    pin: str
    name: str
    net: str
