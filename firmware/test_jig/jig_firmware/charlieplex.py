"""Which two driver outputs light which of the 24 slots (the charlieplexing table of the README)."""

SLOT_COUNT = 24
"""Slots of one row: 0 to 11 on LED board A (lines L0 to L3), 12 to 23 on board B (P0 to P3)."""

_SLOTS_PER_BOARD = 12
_LINES_PER_BOARD = 4
_BOARD_PREFIXES = ("L", "P")


def lines_for_slot(slot: int) -> tuple[str, str]:
    """Names of the anode line (driven high) and the cathode line (driven low) of a slot."""
    board_slot = slot % _SLOTS_PER_BOARD
    anode = board_slot // (_LINES_PER_BOARD - 1)
    entry = board_slot % (_LINES_PER_BOARD - 1)
    cathode = entry if entry < anode else entry + 1
    prefix = _BOARD_PREFIXES[slot // _SLOTS_PER_BOARD]
    return prefix + str(anode), prefix + str(cathode)
