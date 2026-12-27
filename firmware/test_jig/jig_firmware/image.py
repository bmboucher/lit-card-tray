"""
The flash images of the two boards as stored on the Pico. Each image carries a text marker of its kind, which is
checked when the image is uploaded and again when it is loaded for programming.
"""

import binascii
import hashlib
import os

from jig_firmware import boards, storage

IMAGES_DIR = "images"
"""Folder of the image files on the Pico."""
MARKER_PREFIX = b"LCTFW:"
"""Start of the marker in an image; the kind follows."""
MARKER_END = b";"
"""End of the marker."""
MAX_SIZE = 48 * 1024
"""Flash size of the ATmega4808."""

_CHUNK = 1024
_KIND_MAX = 16

# Size, CRC32 and SHA-256 of each stored image, so that the status reads no file.
_cache: "dict[str, dict[str, int | str]]" = {}


class ImageError(Exception):
    """The image cannot be used."""


class Image:
    """The bytes to be programmed, with their CRC32."""

    def __init__(self, data: "bytes | memoryview") -> None:
        self.data = data
        """Flash contents from address 0."""
        self.crc32 = binascii.crc32(data) & 0xFFFFFFFF
        """CRC32 of the data, also printed by the PC tools."""


def path(board: str) -> str:
    """Name of the image file of a board."""
    return "{}/{}.bin".format(IMAGES_DIR, board)


def kind_of(data: "bytes | memoryview") -> str | None:
    """The kind named by the marker; None unless there is exactly one marker naming a known kind."""
    view = memoryview(data)
    found = _marker_positions(view)
    if len(found) != 1:
        return None
    start = found[0] + len(MARKER_PREFIX)
    tail = bytes(view[start:start + _KIND_MAX])
    end = tail.find(MARKER_END)
    for board in boards.KINDS:
        if end == len(board) and tail[:end] == board.encode():
            return board
    return None


def problem(data: "bytes | memoryview", board: str) -> str:
    """Why the data cannot be the image of a board; empty when it can."""
    if not len(data):
        return "the image is empty"
    if len(data) > MAX_SIZE:
        return "the image is larger than the {} byte flash".format(MAX_SIZE)
    markers = len(_marker_positions(memoryview(data)))
    if markers != 1:
        return "the image has {} firmware markers, not one".format(markers)
    kind = kind_of(data)
    if kind != board:
        named = "the {} board".format(kind) if kind else "an unknown board"
        return "the image is for {}, not the {} board".format(named, board)
    return ""


def load(board: str, buffer: bytearray) -> Image:
    """Read the stored image into ``buffer`` and check it. The image refers to the buffer."""
    name = path(board)
    size = _file_size(name)
    if size is None:
        raise ImageError("{} is missing: upload it or run tools/deploy.py".format(name))
    if size > len(buffer):
        raise ImageError("{} is larger than the {} byte flash".format(name, len(buffer)))
    view = memoryview(buffer)[:size]
    try:
        with open(name, "rb") as image_file:
            count = image_file.readinto(view)
    except OSError:
        raise ImageError("{} cannot be read".format(name))
    if count != size:
        raise ImageError("{} cannot be read".format(name))
    reason = problem(view, board)
    if reason:
        raise ImageError("{}: {}".format(name, reason))
    return Image(view)


def refresh() -> None:
    """Read the stored images and remember their size and checksums."""
    _cache.clear()
    for board in boards.KINDS:
        name = path(board)
        size = _file_size(name)
        digest = storage.sha256_of_file(name)
        if size is not None and digest is not None:
            _cache[board] = {"size": size, "crc32": _crc32_of_file(name), "sha256": digest}


def info(board: str) -> "dict[str, int | str] | None":
    """``size``, ``crc32`` and ``sha256`` of the stored image as remembered; None when there is none."""
    return _cache.get(board)


def store(board: str, view: "bytes | memoryview") -> str:
    """
    Check and store an image; returns ``stored`` or ``unchanged``. Raises ``ImageError`` for data that is not an image
    of this board and ``storage.StorageError`` when the write fails.
    """
    reason = problem(view, board)
    if reason:
        raise ImageError(reason)
    storage.make_dirs(IMAGES_DIR)
    written = storage.write_atomic(path(board), view)
    _cache[board] = {"size": len(view), "crc32": binascii.crc32(view) & 0xFFFFFFFF,
                     "sha256": binascii.hexlify(hashlib.sha256(view).digest()).decode()}
    return "stored" if written else "unchanged"


###### PRIVATE #######

def _marker_positions(view: memoryview) -> list[int]:
    # MicroPython's memoryview has no find, and a copy of the whole image would fragment the heap.
    found: list[int] = []
    overlap = len(MARKER_PREFIX) - 1
    for offset in range(0, len(view), _CHUNK):
        chunk = bytes(view[offset:offset + _CHUNK + overlap])
        index = chunk.find(MARKER_PREFIX)
        while index >= 0:
            found.append(offset + index)
            index = chunk.find(MARKER_PREFIX, index + 1)
    return found


def _file_size(name: str) -> int | None:
    try:
        return os.stat(name)[6]
    except OSError:
        return None


def _crc32_of_file(name: str) -> int:
    crc = 0
    with open(name, "rb") as image_file:
        while True:
            chunk = image_file.read(_CHUNK)
            if not chunk:
                return crc & 0xFFFFFFFF
            crc = binascii.crc32(chunk, crc)
