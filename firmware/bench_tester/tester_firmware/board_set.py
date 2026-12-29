"""
What each board should show and what it was last sent: the selected board, writing changed frames, and the periodic
read-back. No bus error leaves this module.
"""

from tester_firmware import config, trays

TYPE_CHECKING = False
if TYPE_CHECKING:
    from tester_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]

OK = "OK"
"""The board answers and holds what it was sent."""
NO_ANSWER = "NO ANSWER"
"""The last transfer failed."""
MISMATCH = "MISMATCH"
"""The registers differed from what was sent, as after a restart of the board."""


class Board:
    """State of one driver board."""

    def __init__(self, address: int) -> None:
        self.address = address
        """I2C address."""
        self.frame = bytearray(config.REGISTER_COUNT)
        """What the board should show; filled by the app."""
        self.sent = bytearray(config.REGISTER_COUNT)
        """The bytes last acknowledged by the board."""
        self.is_sent_valid = False
        """False until a write has succeeded, and after one has failed."""
        self.is_held = False
        """True after a failed transfer: nothing is written until a read-back succeeds."""
        self.status = OK
        """``OK``, ``NO_ANSWER`` or ``MISMATCH``."""


class BoardSet:
    """The boards found on the bus, one of them selected."""

    def __init__(self, bus: "interfaces.I2cBus") -> None:
        self.boards: list[Board] = []
        """In ascending address order."""
        self.selected_address = config.ADDRESSES[0]
        """Address of the board that the SLOTS screen controls."""
        self._trays = trays.Trays(bus)

    def rescan(self) -> None:
        """Scan again, keeping the state of boards that are still there; a board that had failed is tried again."""
        known = {board.address: board for board in self.boards}
        found: list[Board] = []
        for address in self._trays.scan():
            board = known.get(address) or Board(address)
            if board.status == NO_ANSWER:
                board.status, board.is_held, board.is_sent_valid = OK, False, False
            found.append(board)
        self.boards = found
        if found and self.selected_address not in self._trays.addresses:
            self.selected_address = found[0].address

    def rescan_and_select_next(self) -> None:
        """Scan again; with more than one board, select the one after the selected one."""
        previous = self.selected_address
        self.rescan()
        addresses = self._trays.addresses
        if len(addresses) > 1 and previous in addresses:
            self.selected_address = addresses[(addresses.index(previous) + 1) % len(addresses)]

    def blank_all(self) -> None:
        """Switch every board off, as far as the bus allows."""
        try:
            self._trays.blank_all()
        except OSError:
            return
        for board in self.boards:
            board.is_sent_valid = False

    def send_changed(self) -> None:
        """Write the frame of each board that differs from what it was last sent."""
        for index, board in enumerate(self.boards):
            if not board.is_held and (not board.is_sent_valid or board.frame != board.sent):
                self._send(index, board)

    def check(self) -> None:
        """Read every board back and write it again where needed; with no board, scan for one."""
        if not self.boards:
            self.rescan()
            return
        for index, board in enumerate(self.boards):
            self._check_board(index, board)

    def status_label(self) -> str:
        """The selected board and its state, such as ``0x21 OK 2/3``; two lines when one is too long for the button."""
        addresses = [board.address for board in self.boards]
        if self.selected_address not in addresses:
            return "NO BOARD"
        position = addresses.index(self.selected_address)
        label = "0x{:02X} {}".format(self.selected_address, self.boards[position].status)
        if len(addresses) == 1:
            return label
        count = "{}/{}".format(position + 1, len(addresses))
        fits = (len(label) + 1 + len(count)) * config.GLYPH_PX * config.TEXT_SCALE <= config.STATUS_RECT[2]
        return label + (" " if fits else "\n") + count

    ###### PRIVATE #######

    def _send(self, index: int, board: Board) -> None:
        try:
            self._trays.write_frame(index, board.frame)
        except OSError:
            board.status, board.is_held, board.is_sent_valid = NO_ANSWER, True, False
            return
        board.sent[:] = board.frame
        board.is_sent_valid = True

    def _check_board(self, index: int, board: Board) -> None:
        try:
            registers = self._trays.read_registers(index)
        except OSError:
            board.status, board.is_held = NO_ANSWER, True
            return
        board.is_held = False
        if board.is_sent_valid and registers != bytes(board.sent):
            board.status = MISMATCH
            self._send(index, board)
            return
        board.status = OK
        if not board.is_sent_valid:
            self._send(index, board)
