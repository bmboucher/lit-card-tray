"""
The two inputs of the board that identification times: a capacitance behind a series resistor, with whatever the board
connects to it, charged by the pull-up of the Pico. The values come from the netlists and the data sheet tolerances,
not from the firmware under test.
"""

import math

import pydantic

SUPPLY_V = 3.3
DRIVEN_OHM = 25.0
"""Output resistance of a pin that drives a node, or of a short."""
STRAY_F = 20e-12
"""Capacitance of a pin with its track, or of a pogo pin that touches nothing."""


class Corner(pydantic.BaseModel):
    """The tolerances of one simulated board and Pico."""

    pico_pullup_ohm: float = 60_000.0
    capacitance_factor: float = 1.0
    """Of C11 and C12, 100 nF nominal."""
    threshold_v: float = 1.4
    """Level above which the Pico reads high; the data sheet only promises low below 0.8 V and high above 2.0 V."""


class Source(pydantic.BaseModel):
    """A voltage behind a resistance, seen from the node."""

    ohm: float
    volts: float


class Node(pydantic.BaseModel):
    """What hangs on one of the two pins."""

    series_ohm: float = 1000.0
    """Between the Pico's pin and the capacitance."""
    capacitance_f: float = STRAY_F
    sources: list[Source] = pydantic.Field(default_factory=list[Source])

    def volts_after_discharge(self, seconds: float, driven_low: bool) -> float:
        """
        The capacitance, full before, ``seconds`` later: discharged by what the board connects and, with
        ``driven_low``, by the Pico. Nothing is known of a node without either, which is taken as empty.
        """
        sources = [*self.sources, *([Source(ohm=self.series_ohm, volts=0.0)] if driven_low else [])]
        if not sources:
            return 0.0
        return _charged(sources, self.capacitance_f, seconds, SUPPLY_V)

    def rise_is_high(self, corner: Corner, seconds: float, start_v: float = 0.0) -> bool:
        """The pin ``seconds`` after the pull-up was switched on, with the capacitance at ``start_v`` before."""
        pull = Source(ohm=corner.pico_pullup_ohm + self.series_ohm, volts=SUPPLY_V)
        volts = _charged([*self.sources, pull], self.capacitance_f, seconds, start_v)
        pin = volts + (SUPPLY_V - volts) * self.series_ohm / pull.ohm
        return pin > corner.threshold_v

    def released_is_high(self, corner: Corner, seconds: float) -> bool:
        """The pin ``seconds`` after it stopped being pulled low, without a pull-up."""
        if not self.sources:
            return False
        return _charged(self.sources, self.capacitance_f, seconds, 0.0) > corner.threshold_v


def _charged(sources: list[Source], capacitance_f: float, seconds: float, start_v: float) -> float:
    conductance = sum(1 / source.ohm for source in sources)
    final = sum(source.volts / source.ohm for source in sources) / conductance
    return final + (start_v - final) * math.exp(-seconds * conductance / capacitance_f)
