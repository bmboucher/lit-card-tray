"""
Every write to the Pico's flash goes through this module, which counts them. Paths are relative to the root of the
Pico (the working directory).
"""

import binascii
import hashlib
import os

TYPE_CHECKING = False
if TYPE_CHECKING:
    import collections.abc

write_count: int = 0
"""Files and folders written or removed since power-up."""
on_chunk: "collections.abc.Callable[[], object] | None" = None
"""Called after each chunk written; the app feeds the watchdog with it."""

_CHUNK = 1024
_TEMPORARY_SUFFIX = ".new"
_FOLDER_MODE = 0x4000


class StorageError(Exception):
    """A file could not be written; the old file is kept."""


def sha256_of_file(path: str) -> str | None:
    """SHA-256 of a file as hex, read in 1 KB chunks; None when it cannot be read."""
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as source:
            while True:
                chunk = source.read(_CHUNK)
                if not chunk:
                    break
                digest.update(chunk)
    except OSError:
        return None
    return binascii.hexlify(digest.digest()).decode()


def write_atomic(path: str, view: bytes | memoryview) -> bool:
    """
    Write ``<path>.new``, read it back, compare and rename it over ``path``. False, without writing, when the file
    already holds these bytes; raises ``StorageError`` and keeps the old file when anything fails.
    """
    global write_count
    data = memoryview(view)
    if _holds(path, data):
        return False
    temporary = path + _TEMPORARY_SUFFIX
    write_count += 1
    try:
        with open(temporary, "wb") as target:
            for offset in range(0, len(data), _CHUNK):
                target.write(data[offset:offset + _CHUNK])
                if on_chunk is not None:
                    on_chunk()
        if sha256_of_file(temporary) != binascii.hexlify(hashlib.sha256(data).digest()).decode():
            raise StorageError("could not write {}: it reads back differently".format(path))
        # MicroPython has no os.replace; its rename replaces an existing file.
        getattr(os, "replace", os.rename)(temporary, path)
    except OSError as error:
        raise StorageError("could not write {}: {}".format(path, error))
    return True


def remove(path: str) -> None:
    """Remove a file."""
    global write_count
    try:
        os.remove(path)
    except OSError as error:
        raise StorageError("could not remove {}: {}".format(path, error))
    write_count += 1


def walk(folder: str) -> "tuple[list[str], list[str]]":
    """
    The files and the folders below ``folder``, the deepest folders first; both empty when ``folder`` does not exist.
    """
    files: list[str] = []
    folders: list[str] = []
    try:
        names = os.listdir(folder)
    except OSError:
        return files, folders
    for name in names:
        path = folder + "/" + name
        if os.stat(path)[0] & _FOLDER_MODE:
            below_files, below_folders = walk(path)
            files.extend(below_files)
            folders.extend(below_folders)
            folders.append(path)
        else:
            files.append(path)
    return files, folders


def remove_empty_dir(path: str) -> None:
    """Remove a folder if it is empty."""
    global write_count
    try:
        if os.listdir(path):
            return
        os.rmdir(path)
    except OSError as error:
        raise StorageError("could not remove {}: {}".format(path, error))
    write_count += 1


def make_dirs(path: str) -> None:
    """Create a folder and its missing parents."""
    global write_count
    parts = path.split("/")
    for count in range(1, len(parts) + 1):
        folder = "/".join(parts[:count])
        if not folder or _exists(folder):
            continue
        try:
            os.mkdir(folder)
        except OSError as error:
            raise StorageError("could not create {}: {}".format(folder, error))
        write_count += 1


###### PRIVATE #######

def _exists(path: str) -> bool:
    try:
        os.stat(path)
    except OSError:
        return False
    return True


def _holds(path: str, data: memoryview) -> bool:
    try:
        if os.stat(path)[6] != len(data):
            return False
        with open(path, "rb") as source:
            for offset in range(0, len(data), _CHUNK):
                if source.read(_CHUNK) != bytes(data[offset:offset + _CHUNK]):
                    return False
    except OSError:
        return False
    return True
