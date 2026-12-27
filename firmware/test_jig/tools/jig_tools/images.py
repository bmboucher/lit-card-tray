"""AVR flash images: Intel HEX parsing, the embedded kind marker, building and loading."""

import pathlib
import subprocess
import sys

from jig_tools import constants, models

_RECORD_DATA = 0
_RECORD_END = 1
_RECORD_SEGMENT = 2
_RECORD_LINEAR = 4
_RECORD_START_ADDRESSES = (3, 5)
_RECORD_OVERHEAD = 5


class HexError(ValueError):
    """The Intel HEX text is malformed."""


class ImageError(Exception):
    """A build failed, or a file is not an image of the wanted kind."""


def build(layout: models.Layout, board: str) -> bytes:
    """
    Build the firmware of a board and return its checked image. Without the build script (an extracted release) the
    shipped image is returned. The build's output goes to stderr.
    """
    script = layout.build_script(board)
    if not script.is_file():
        return load(layout.prebuilt_image(board), board)
    completed = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, errors="replace")
    sys.stderr.write(completed.stdout + completed.stderr)
    if completed.returncode != 0:
        raise ImageError(f"the {board} firmware build failed")
    return load(layout.hex_file(board), board)


def load(path: pathlib.Path, board: str) -> bytes:
    """Read a ``.hex`` or binary file and check that it is an image for this board."""
    try:
        content = path.read_bytes()
        data = parse_intel_hex(content.decode("ascii")) if path.suffix.lower() == ".hex" else content
    except OSError as error:
        raise ImageError(f"cannot read {path}: {error.strerror}") from None
    except (HexError, UnicodeDecodeError) as error:
        raise ImageError(f"{path} is not an Intel HEX file: {error}") from None

    if not data or len(data) > constants.FLASH_SIZE:
        raise ImageError(f"{path} has {len(data)} bytes; an image has 1 to {constants.FLASH_SIZE}")
    found = kind_of(data)
    if found != board:
        meaning = f"the {found} board's firmware" if found else "no single known firmware marker"
        raise ImageError(f"{path} is not {board} firmware: it holds {meaning}")
    return data


def kind_of(data: bytes) -> str | None:
    """The board whose marker the image holds; None without exactly one known marker."""
    if data.count(constants.MARKER_PREFIX) != 1:
        return None
    start = data.index(constants.MARKER_PREFIX) + len(constants.MARKER_PREFIX)
    for board in constants.BOARDS:
        if data.startswith(board.encode() + b";", start):
            return board
    return None


def parse_intel_hex(text: str) -> bytes:
    """Flash contents from address 0, gaps filled with 0xFF. Records 00, 01, 02 and 04 are accepted."""
    memory: dict[int, int] = {}
    base = 0
    ended = False
    for number, line in enumerate(text.split(), start=1):
        if ended:
            raise HexError(f"line {number}: data after the end record")
        record = _decode_record(line, number)
        kind, offset, data = record[3], int.from_bytes(record[1:3], "big"), record[4:-1]
        if kind == _RECORD_DATA:
            for index, value in enumerate(data):
                address = base + offset + index
                if address >= constants.FLASH_SIZE:
                    raise HexError(
                        f"line {number}: address 0x{address:X} is beyond the {constants.FLASH_SIZE} byte flash")
                memory[address] = value
        elif kind == _RECORD_END:
            ended = True
        elif kind in (_RECORD_SEGMENT, _RECORD_LINEAR):
            base = int.from_bytes(data, "big") << (4 if kind == _RECORD_SEGMENT else 16)
        elif kind not in _RECORD_START_ADDRESSES:
            raise HexError(f"line {number}: record type {kind:02X} is not supported")
    if not ended:
        raise HexError("no end record")
    if 0 not in memory:
        raise HexError("the image does not start at address 0")
    return bytes(memory.get(address, 0xFF) for address in range(max(memory) + 1))


###### PRIVATE #######

def _decode_record(line: str, number: int) -> bytes:
    if not line.startswith(":"):
        raise HexError(f"line {number}: does not start with ':'")
    try:
        record = bytes.fromhex(line[1:])
    except ValueError:
        raise HexError(f"line {number}: not hexadecimal") from None
    if len(record) < _RECORD_OVERHEAD or len(record) != record[0] + _RECORD_OVERHEAD:
        raise HexError(f"line {number}: wrong length")
    if sum(record) & 0xFF:
        raise HexError(f"line {number}: checksum error")
    return record
