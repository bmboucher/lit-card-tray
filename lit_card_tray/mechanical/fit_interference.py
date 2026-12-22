"""Pairwise interference volumes between assembly parts; each must equal its expected value (zero)."""

from lit_card_tray import models
from lit_card_tray.mechanical import fit_assembly, parts, solids
from lit_card_tray.mechanical import models as mech_models


def measure(assembly: fit_assembly.Assembly) -> list[mech_models.Interference]:
    """Overlap volume of every pair of part groups that must not overlap, and of every pair of card stacks."""
    results: list[mech_models.Interference] = []
    for pair in _pairs(assembly):
        results.append(
            mech_models.Interference(
                first_label=pair.first_label,
                second_label=pair.second_label,
                volume_mm3=solids.overlap_volume(assembly.union(pair.first_names), assembly.union(pair.second_names)),
                expected_mm3=pair.expected_mm3,
            )
        )
    results.append(_card_stacks(assembly))
    return results


###### PRIVATE ######


def _card_stacks(assembly: fit_assembly.Assembly) -> mech_models.Interference:
    """The largest overlap between two card stacks (bounding boxes that do not meet are skipped)."""
    names = assembly.card_names()
    worst = 0.0
    for index, first in enumerate(names):
        first_bounds = assembly.part_bounds(first)
        for second in names[index + 1 :]:
            second_bounds = assembly.part_bounds(second)
            if all(first_bounds.low[axis] < second_bounds.high[axis] and second_bounds.low[axis] < first_bounds.high[axis] for axis in range(3)):
                worst = max(worst, solids.overlap_volume(assembly.solid(first), assembly.solid(second)))
    return mech_models.Interference(
        first_label="card stack", second_label="every other card stack (largest of all pairs)", volume_mm3=worst
    )


def _board_names(assembly: fit_assembly.Assembly) -> list[str]:
    return [
        assembly.board_name(kind, board)
        for board in parts.boards()
        for kind in (mech_models.PartKind.LED_BOARD, mech_models.PartKind.LED, mech_models.PartKind.RESISTOR, mech_models.PartKind.PAD)
    ]


def _fastener_names(assembly: fit_assembly.Assembly) -> list[str]:
    return assembly.names_of_kind(mech_models.PartKind.SCREW, mech_models.PartKind.INSERT)


def _box_names(assembly: fit_assembly.Assembly) -> list[str]:
    return assembly.names_of_kind(mech_models.PartKind.BOX, mech_models.PartKind.LID)


def _pair(first_label: str, first: list[str], second_label: str, second: list[str]) -> mech_models.InterferencePair:
    return mech_models.InterferencePair(first_label=first_label, first_names=first, second_label=second_label, second_names=second)


def _pairs(assembly: fit_assembly.Assembly) -> list[mech_models.InterferencePair]:
    tray = assembly.tray_names()
    chain = [parts.PART_CHAIN_SOCKET, parts.PART_CHAIN_HEADER, parts.PART_CHAIN_JOINTS]
    driver_board = [parts.PART_DRIVER_BOARD, parts.PART_DRIVER_COMPONENTS, parts.PART_DRIVER_LINK_PADS]
    boards = _board_names(assembly)
    driver = list(parts.DRIVER_PART_NAMES)
    extras = [parts.PART_SEAM_LINKS, parts.PART_DRIVER_WIRES]
    fasteners = _fastener_names(assembly)
    cards = assembly.card_names()
    result = [
        _pair("tray (bodies and light pipes)", tray, "LED boards with LEDs, resistors and pads", boards),
        _pair("tray (bodies and light pipes)", tray, "driver board, components, link pads and chain connectors (socket, pin header, solder joints)", driver),
        _pair("tray (bodies and light pipes)", tray, "seam links and driver wires", extras),
        _pair("tray (bodies and light pipes)", tray, "screws and inserts of the LED boards", fasteners),
        _pair("card stacks", cards, "tray (bodies and light pipes)", tray),
        _pair("card stacks", cards, "LED boards, driver board, wires, links, screws and inserts", [*boards, *driver, *extras, *fasteners]),
        _pair("box floor, end walls and lid", _box_names(assembly), "tray, boards, driver parts, wires, links and cards", [*tray, *boards, *driver, *extras, *cards]),
        _pair("LED board A with its parts", _board_names_of(assembly, models.LedBoardId.A), "LED board B with its parts", _board_names_of(assembly, models.LedBoardId.B)),
        _pair("driver board, components and link pads", [parts.PART_DRIVER_BOARD, parts.PART_DRIVER_COMPONENTS, parts.PART_DRIVER_LINK_PADS], "LED boards with their parts", boards),
        _pair("driver wires", [parts.PART_DRIVER_WIRES], "LED boards with LEDs, resistors and pads", boards),
        _pair("driver wires", [parts.PART_DRIVER_WIRES], "driver board, components and link pads", [parts.PART_DRIVER_BOARD, parts.PART_DRIVER_COMPONENTS, parts.PART_DRIVER_LINK_PADS]),
        _pair("seam links", [parts.PART_SEAM_LINKS], "LED boards with LEDs, resistors and pads", boards),
        _pair("screws", assembly.names_of_kind(mech_models.PartKind.SCREW), "LED boards and driver board", [*boards, parts.PART_DRIVER_BOARD, parts.PART_DRIVER_COMPONENTS]),
        _pair("chain connectors and their solder joints", chain, "driver board, components and link pads", driver_board),
        _pair("chain connectors and their solder joints", chain, "screws, inserts, driver wires and seam links", [*fasteners, *extras]),
        _pair("chain connectors and their solder joints", chain, "LED boards with their parts", boards),
        _pair("chain socket", [parts.PART_CHAIN_SOCKET], "chain pin header", [parts.PART_CHAIN_HEADER]),
        _pair("screws", assembly.names_of_kind(mech_models.PartKind.SCREW), "inserts", assembly.names_of_kind(mech_models.PartKind.INSERT)),
    ]
    result += _piece_pairs()
    return result


def _board_names_of(assembly: fit_assembly.Assembly, board: models.LedBoardId) -> list[str]:
    return [
        assembly.board_name(kind, board)
        for kind in (mech_models.PartKind.LED_BOARD, mech_models.PartKind.LED, mech_models.PartKind.RESISTOR, mech_models.PartKind.PAD)
    ]


def _piece_pairs() -> list[mech_models.InterferencePair]:
    back, front = parts.pieces()
    result: list[mech_models.InterferencePair] = []
    for selector in mech_models.TraySelector:
        result.append(
            _pair(
                f"tray {back.value} {selector.value}",
                [parts.tray_part_name(back, selector)],
                f"tray {front.value} {selector.value}",
                [parts.tray_part_name(front, selector)],
            )
        )
    return result
