"""
Program update over the network. The program lives in one of two slot folders, ``app_a`` and ``app_b``; files are only
ever written to and removed from the slot that is not running. Activation marks that slot as pending in
``boot_state.txt``, which the boot stage (``main.py``, installed over USB only) reads at the next start. The key, the
WiFi settings, the images and the board selection lie outside the slots.
"""

from jig_firmware import limits, storage

STATE_FILE = "boot_state.txt"
"""Which slot works and which one is waiting for its confirmation; the format is described in main.py."""
SLOTS = ("a", "b")
"""The program slots."""
PACKAGE = "jig_firmware"
"""The only folder of a slot that holds files."""
REQUIRED_FILES = (PACKAGE + "/__init__.py", PACKAGE + "/app.py", PACKAGE + "/version.py")
"""Files without which a program cannot be activated."""

_NAME_CHARACTERS = "abcdefghijklmnopqrstuvwxyz0123456789_"
_SUFFIX = ".py"
_MAX_PARTS = 3
_FORBIDDEN_FILES = ("wifi_config.py",)
_FORBIDDEN_FOLDERS = ("local",)


class UpdateError(Exception):
    """The update does not describe the files that are there, or is not a program."""


def other_slot(slot: str) -> str:
    """The slot that is not ``slot``."""
    return SLOTS[1] if slot == SLOTS[0] else SLOTS[0]


def slot_folder(slot: str) -> str:
    """Folder of a slot."""
    return "app_" + slot


def path_problem(path: str) -> str:
    """Why a file of this name cannot be part of a program; empty when it can."""
    parts = path.split("/")
    if not 2 <= len(parts) <= _MAX_PARTS or parts[0] != PACKAGE or not path.endswith(_SUFFIX):
        return "only {}/*.py, at most one folder deeper, can be written".format(PACKAGE)
    names = parts[1:-1] + [parts[-1][:-len(_SUFFIX)]]
    for name in names:
        if not name or not all(char in _NAME_CHARACTERS for char in name):
            return "names may hold only a to z, 0 to 9 and _"
    if parts[-1] in _FORBIDDEN_FILES or any(folder in _FORBIDDEN_FOLDERS for folder in parts[:-1]):
        return "this name is reserved for private files"
    return ""


def listing(slot: str) -> "dict[str, str | None]":
    """SHA-256 of every file in a slot, by its path within the slot."""
    folder = slot_folder(slot)
    files, _ = storage.walk(folder)
    return {path[len(folder) + 1:]: storage.sha256_of_file(path) for path in files}


def put_file(slot: str, path: str, data: "bytes | memoryview") -> bool:
    """Write one file of a slot; False, without writing, when it is already there. The path must have been checked."""
    name = slot_folder(slot) + "/" + path
    storage.make_dirs(name.rsplit("/", 1)[0])
    return storage.write_atomic(name, data)


def activate(running_slot: str, files: "dict[str, str]", program_id: str) -> None:
    """
    Check that the other slot holds exactly these files (path to SHA-256), remove every other file from it and mark it
    as pending. Nothing is changed when a check fails.
    """
    folder = slot_folder(other_slot(running_slot))
    _check(folder, files, program_id)

    # Whatever is not listed goes, and then the folders that this leaves empty: MicroPython would import an empty
    # folder in place of a module of the same name.
    wanted = {folder + "/" + path for path in files}
    present, folders = storage.walk(folder)
    for name in present:
        if name not in wanted:
            storage.remove(name)
    for name in folders:
        storage.remove_empty_dir(name)

    state = "active={}\npending={}\ntries={}\n".format(running_slot, other_slot(running_slot), limits.UPDATE_TRIES)
    storage.write_atomic(STATE_FILE, state.encode())


def confirm(running_slot: str) -> None:
    """Make the running slot the one to start."""
    storage.write_atomic(STATE_FILE, "active={}\n".format(running_slot).encode())


###### PRIVATE #######

def _check(folder: str, files: "dict[str, str]", program_id: str) -> None:
    for required in REQUIRED_FILES:
        if required not in files:
            raise UpdateError("{} is not listed".format(required))
    for path, digest in files.items():
        problem = path_problem(path)
        if problem:
            raise UpdateError("{}: {}".format(path, problem))
        if storage.sha256_of_file(folder + "/" + path) != digest:
            raise UpdateError("{} is missing or differs from the listed file".format(path))
    with open(folder + "/" + PACKAGE + "/version.py", "r") as version_file:
        # The client waits for the new program by this identifier.
        if 'ID = "{}"'.format(program_id) not in version_file.read():
            raise UpdateError("version.py does not name the program {}".format(program_id))
