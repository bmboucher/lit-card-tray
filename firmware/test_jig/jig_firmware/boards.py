"""The two kinds of board the jig handles, and the selection of the active one, which is stored in flash."""

from jig_firmware import storage

DRIVER = "driver"
"""The driver board."""
CONTROLLER = "controller"
"""The card row controller board."""
UNKNOWN = "unknown"
"""A board that could not be identified, or no selection."""
KINDS = (DRIVER, CONTROLLER)
"""The boards that can be selected, programmed and tested."""
TITLES = {
    DRIVER: "Card tray driver board test jig",
    CONTROLLER: "Card tray controller board test jig",
    UNKNOWN: "Card tray board test jig",
}
"""First line of a report, by board; UNKNOWN is for a run refused because no board is selected."""
SELECTION_FILE = "board.txt"
"""File that holds the selection: the name of the kind and nothing else."""


def load_selection() -> str | None:
    """The selected kind; None when the file is missing or holds anything else."""
    try:
        with open(SELECTION_FILE, "rb") as selection_file:
            content = selection_file.read()
    except OSError:
        return None
    for board in KINDS:
        if content == board.encode():
            return board
    return None


def store_selection(board: str) -> bool:
    """Store the selection; False, without writing, when it is already stored."""
    if board not in KINDS:
        raise ValueError("unknown board: " + board)
    if load_selection() == board:
        return False
    storage.write_atomic(SELECTION_FILE, board.encode())
    return True
