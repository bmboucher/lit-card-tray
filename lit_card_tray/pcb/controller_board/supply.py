"""
DC resistance of the supply copper of the controller board: the 5 V input, the switched rail to the pin header and the
ground return.

Every resistance is computed by ``lit_card_tray.pcb.resistance`` on a 0.1 mm grid of the copper of the saved board. The
paths hold the copper only: the on resistance of Q1 and the wires are not in them.
"""

import math

from lit_card_tray import constants
from lit_card_tray.pcb import models, resistance
from lit_card_tray.pcb.controller_board import design, models as controller_models

REPORT_NAME: str = "supply_resistance.txt"
"""File name of the report of every path, written next to the DRC and ERC reports."""

_MILLIOHM_PER_OHM: float = 1e3
_PASS_PFET: str = "Q1"


def supply_paths(dump: models.BoardDump) -> list[controller_models.SupplyPath]:
    """The paths: hole 1 of J4 to the source of Q1, the drain of Q1 to each 5 V pin of J2, and each ground pin of J2 to
    hole 2 of J4."""
    kind = controller_models.SupplyPathKind
    header = design.HEADER_REFERENCE
    holes = design.WIRE_HOLES_REFERENCE
    paths = [_path(dump, kind.INPUT, f"{holes} to {_PASS_PFET}", f"{holes}.1", f"{_PASS_PFET}.2")]
    for number, net in enumerate(constants.CHAIN_PIN_NETS, start=1):
        if net == "VBUS":
            label = f"{_PASS_PFET} to {header} pin {number}"
            paths.append(_path(dump, kind.SWITCHED_RAIL, label, f"{_PASS_PFET}.3", f"{header}.{number}"))
        elif net == "GND":
            label = f"{header} pin {number} to {holes}"
            paths.append(_path(dump, kind.GROUND_RETURN, label, f"{header}.{number}", f"{holes}.2"))
    return paths


def measure(dump: models.BoardDump) -> list[controller_models.SupplyResult]:
    """The resistance of every supply path of the board. The copper of each net is rasterised once."""
    grids: dict[str, resistance.NetGrid] = {}
    results: list[controller_models.SupplyResult] = []
    for path in supply_paths(dump):
        if path.net not in grids:
            grids[path.net] = resistance.NetGrid(resistance.net_copper(dump, path.net))
        ohm = grids[path.net].resistance(path.sources, path.sinks)
        results.append(controller_models.SupplyResult(path=path, milliohm=_MILLIOHM_PER_OHM * ohm))
    return results


def describe(result: controller_models.SupplyResult) -> str:
    """The resistance of a result for a message."""
    return "not connected" if math.isinf(result.milliohm) else f"{result.milliohm:.2f} milliohm"


def report_text(results: list[controller_models.SupplyResult]) -> str:
    """The text of the report file: a header and one line per path with its value and limit."""
    lines = [
        "Supply path resistance of the controller board",
        "",
        "DC resistance of the copper of one net between two pads, from a resistor grid laid over the copper of the saved",
        f"board ({resistance.DEFAULT_GRID_MM} mm cells, copper {constants.PCB_COPPER_THICKNESS} mm thick). Values and limits in milliohm.",
        "",
    ]
    lines += [
        f"{result.path.description} ({result.path.net}): {describe(result)}, limit {result.path.limit_milliohm:.1f} milliohm"
        f"{'' if result.within_limit else '  EXCEEDED'}"
        for result in results
    ]
    return "\n".join(lines) + "\n"


###### PRIVATE ######


def _path(
    dump: models.BoardDump, kind: controller_models.SupplyPathKind, description: str, source: str, sink: str
) -> controller_models.SupplyPath:
    reference, pad = source.split(".")
    net = next(
        item.net for footprint in dump.footprints if footprint.reference == reference for item in footprint.pads if item.name == pad
    )
    return controller_models.SupplyPath(
        kind=kind, description=description, net=net, sources=[source], sinks=[sink], limit_milliohm=_limit(kind, sink)
    )


def _limit(kind: controller_models.SupplyPathKind, sink: str) -> float:
    """The limit of a path: by its kind, and on the switched rail by the pin of J2 it ends at."""
    match kind:
        case controller_models.SupplyPathKind.INPUT:
            return constants.CONTROLLER_BOARD_INPUT_LIMIT_MILLIOHM
        case controller_models.SupplyPathKind.SWITCHED_RAIL:
            return constants.CONTROLLER_BOARD_RAIL_LIMITS_MILLIOHM[int(sink.split(".")[1])]
        case controller_models.SupplyPathKind.GROUND_RETURN:
            return constants.CONTROLLER_BOARD_GROUND_LIMIT_MILLIOHM
