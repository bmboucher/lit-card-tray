"""DC resistance of the supply copper of the driver board: the rails through the chain connectors and the decoupling
loops of each motor driver.

The paths follow from the design tables. Every resistance is computed by ``lit_card_tray.pcb.resistance`` on a 0.1 mm grid
of the copper of the saved board (1 oz copper, plated barrels of 20 um, each pad one potential). The limits catch a cut pour
or a detour, which the design rule check does not report. Narrow tracks are read with the error band of
``resistance.NARROW_TRACK_ERROR_LOW`` to ``resistance.NARROW_TRACK_ERROR_HIGH``.
"""

import math

from lit_card_tray import constants
from lit_card_tray.pcb import models, resistance
from lit_card_tray.pcb.driver_board import design, rules
from lit_card_tray.pcb.driver_board import models as driver_models

SUPPLY_LIMITS_MILLIOHM: dict[driver_models.SupplyPathKind, float] = {
    driver_models.SupplyPathKind.VBUS_RAIL: 10.5,
    driver_models.SupplyPathKind.GND_RAIL: 5.0,
    driver_models.SupplyPathKind.VM_TO_VM_CAPACITOR: 4.5,
    driver_models.SupplyPathKind.GND_TO_VM_CAPACITOR: 13.5,
    driver_models.SupplyPathKind.VINT_TO_VINT_CAPACITOR: 10.0,
    driver_models.SupplyPathKind.GND_TO_VINT_CAPACITOR: 17.5,
    driver_models.SupplyPathKind.VCP_TO_VCP_CAPACITOR: 10.0,
    driver_models.SupplyPathKind.VM_TO_VCP_CAPACITOR: 10.5,
}
"""Largest resistance of each kind of path, in milliohm.

Rule: a rail is 1.25 times its value on revision B (the saved board), rounded up to the next 0.5 milliohm; a driver path
kind is 2 times the largest of the four drivers' values on revision A (the board as released, the first commit), rounded
up to the next 0.5 milliohm. The reason: the rails were redesigned in revision B, since the front 5 V pour now passes J2,
so only revision B values describe them. The driver paths are the decoupling loops that the impedance study found
adequate on revision A. The limits allow for the error of the grid (see ``resistance.NARROW_TRACK_ERROR_LOW``) and for
changes of routing, and catch gross faults such as the reroute that once raised a ground path from 7 to 36 milliohm
without any DRC finding.

Values in milliohm, for the drivers in the order U4, U5, U3, U2 where they differ.
Revision A: 5 V rail 12.26, ground rail 3.67, VM pin to VM capacitor 2.22 (all four), ground pins to VM capacitor 5.71,
6.55, 6.70, 5.48, VINT pin to VINT capacitor 4.26, 4.79, 4.79, 4.79, ground pins to VINT capacitor 3.70, 8.72, 4.69, 3.47,
VCP pin to charge pump capacitor 4.92 (all four), VM pin to charge pump capacitor 5.25 (all four).
Revision B: 5 V rail 8.06, ground rail 3.94, ground pins to VM capacitor 5.64, 7.08, 4.84, 5.49, VINT pin to VINT capacitor
4.26, 4.79, 5.29, 4.79, ground pins to VINT capacitor 3.63, 5.07, 7.06, 3.48; the other kinds are as on revision A."""

MILLIOHM_PER_OHM: float = 1e3
"""Milliohm in one ohm."""

_PERCENT: float = 100.0
_METRES_PER_MM: float = 1e-3
_MICROMETRES_PER_MM: float = 1e3

REPORT_NAME: str = "supply_resistance.txt"
"""File name of the report of every path, written next to the DRC and ERC reports."""


def supply_paths(dump: models.BoardDump) -> list[driver_models.SupplyPath]:
    """Every supply path of the board: the two rails, then for each driver of ``design.DECOUPLING`` the paths to its
    three capacitors. Nets come from the pads of the dump; capacitor pads are found by net, not by number."""
    kind = driver_models.SupplyPathKind
    first, second = design.CHAIN_REFERENCES
    paths = [
        _path(dump, kind.VBUS_RAIL, f"5 V rail {first} to {second}", chain_pads(first, rules.SUPPLY_NET), chain_pads(second, rules.SUPPLY_NET)),
        _path(dump, kind.GND_RAIL, f"ground rail {first} to {second}", chain_pads(first, rules.GROUND_NET), chain_pads(second, rules.GROUND_NET)),
    ]
    for driver in constants.DRIVER_BOARD_DRIVER_REFERENCES:
        vm_capacitor, vint_capacitor, pump_capacitor = design.DECOUPLING[driver]
        vm_pin = [f"{driver}.{design.DRIVER_PIN_VM}"]
        ground_pins = [f"{driver}.{design.DRIVER_PIN_GND}", f"{driver}.{design.DRIVER_PIN_EXPOSED_PAD}"]
        vint_pin = [f"{driver}.{design.DRIVER_PIN_VINT}"]
        pump_pin = [f"{driver}.{design.DRIVER_PIN_VCP}"]
        vm_net, ground_net = _net_of(dump, vm_pin[0]), _net_of(dump, ground_pins[0])
        vint_net, pump_net = _net_of(dump, vint_pin[0]), _net_of(dump, pump_pin[0])
        paths += [
            _path(dump, kind.VM_TO_VM_CAPACITOR, f"{driver} VM pin to {vm_capacitor}", vm_pin, _capacitor_pads(dump, vm_capacitor, vm_net)),
            _path(dump, kind.GND_TO_VM_CAPACITOR, f"{driver} ground pins to {vm_capacitor}", ground_pins, _capacitor_pads(dump, vm_capacitor, ground_net)),
            _path(dump, kind.VINT_TO_VINT_CAPACITOR, f"{driver} VINT pin to {vint_capacitor}", vint_pin, _capacitor_pads(dump, vint_capacitor, vint_net)),
            _path(dump, kind.GND_TO_VINT_CAPACITOR, f"{driver} ground pins to {vint_capacitor}", ground_pins, _capacitor_pads(dump, vint_capacitor, ground_net)),
            _path(dump, kind.VCP_TO_VCP_CAPACITOR, f"{driver} VCP pin to {pump_capacitor}", pump_pin, _capacitor_pads(dump, pump_capacitor, pump_net)),
            _path(dump, kind.VM_TO_VCP_CAPACITOR, f"{driver} VM pin to {pump_capacitor}", vm_pin, _capacitor_pads(dump, pump_capacitor, vm_net)),
        ]
    return paths


def measure(dump: models.BoardDump) -> list[driver_models.SupplyResult]:
    """The resistance of every supply path of the board. The copper of each net is rasterised once. A path with no pad at
    one end (for example a capacitor pad missing from the board) is not measured and gets ``math.inf``."""
    grids: dict[str, resistance.NetGrid] = {}
    results: list[driver_models.SupplyResult] = []
    for path in supply_paths(dump):
        if not path.sources or not path.sinks:
            results.append(driver_models.SupplyResult(path=path, milliohm=math.inf))
            continue
        if path.net not in grids:
            grids[path.net] = resistance.NetGrid(resistance.net_copper(dump, path.net))
        ohm = grids[path.net].resistance(path.sources, path.sinks)
        results.append(driver_models.SupplyResult(path=path, milliohm=MILLIOHM_PER_OHM * ohm))
    return results


def describe(result: driver_models.SupplyResult) -> str:
    """The resistance of a result for a message: milliohm to two decimals, ``no pad at one end`` for a path that has none
    at one end, or ``not connected``."""
    if not result.has_pads_at_both_ends:
        return "no pad of the expected net at one end"
    return "not connected" if math.isinf(result.milliohm) else f"{result.milliohm:.2f} milliohm"


def report_text(results: list[driver_models.SupplyResult]) -> str:
    """The text of the report file: a header and one line per path with its value and limit."""
    lines = [
        "Supply path resistance of the driver board",
        "",
        "DC resistance of the copper of one net between two groups of pads, from a resistor grid laid over the copper of the",
        f"saved board: {resistance.DEFAULT_GRID_MM} mm cells, copper {constants.PCB_COPPER_THICKNESS} mm thick, resistivity "
        f"{resistance.COPPER_RESISTIVITY_OHM_MM * _METRES_PER_MM:.2e} ohm m, front and back layers joined by the plated walls",
        f"of vias and holes (plating {resistance.BARREL_PLATING_THICKNESS_MM * _MICROMETRES_PER_MM:.0f} um, an assumption), each pad one potential.",
        f"Grid error: the value of a 0.25 mm track is off by {resistance.NARROW_TRACK_ERROR_LOW * _PERCENT:.0f} to "
        f"+{resistance.NARROW_TRACK_ERROR_HIGH * _PERCENT:.0f} percent of its true resistance; wide copper is within a few percent.",
        "Values and limits in milliohm.",
        "",
    ]
    lines += [
        f"{result.path.description}: {describe(result)}, limit {result.path.limit_milliohm:.1f} milliohm"
        f"{'' if result.within_limit else '  EXCEEDED'}"
        for result in results
    ]
    return "\n".join(lines) + "\n"


def chain_pads(reference: str, net: str) -> list[str]:
    """Terminal names of the pads of a chain connector (``design.CHAIN_REFERENCES``) that are on a supply net, from
    ``constants.CHAIN_PIN_NETS``, for example ``J1.2`` and ``J1.5`` for the 5 V net."""
    return [
        resistance.pad_name(reference, str(number))
        for number, pin_net in enumerate(constants.CHAIN_PIN_NETS, start=1)
        if pin_net == net
    ]


###### PRIVATE ######


def _net_of(dump: models.BoardDump, pad: str) -> str:
    for footprint in dump.footprints:
        for dumped in footprint.pads:
            if resistance.pad_name(footprint.reference, dumped.name) == pad:
                return dumped.net
    raise KeyError(f"the board has no pad {pad}")


def _capacitor_pads(dump: models.BoardDump, capacitor: str, net: str) -> list[str]:
    return resistance.pads_of(dump, capacitor, net)


def _path(
    dump: models.BoardDump, kind: driver_models.SupplyPathKind, description: str, sources: list[str], sinks: list[str]
) -> driver_models.SupplyPath:
    return driver_models.SupplyPath(
        kind=kind,
        description=description,
        net=_net_of(dump, sources[0]),
        sources=sources,
        sinks=sinks,
        limit_milliohm=SUPPLY_LIMITS_MILLIOHM[kind],
    )
