"""
Program update over the network: the files that differ from the jig's unused slot are sent, the slot is activated and
the jig is watched until the new program is confirmed or the old one is back. The status requests of that wait are
what confirms the new program.
"""

import collections.abc
import hashlib
import pathlib
import re
import time

import pydantic

from jig_tools import client, constants, models

_BOOT_STAGE_PATTERN = re.compile(r"^BOOT_STAGE_VERSION\s*=\s*(\d+)", re.MULTILINE)


class RolledBack(client.JigError):
    """The jig restarted into the old program."""


class NotActivated(client.JigError):
    """The activation did not reach the jig."""


def install(jig: client.JigClient, files: dict[str, bytes], changed: list[str], program_id: str, boot: int | str,
            say: collections.abc.Callable[[str], object]) -> None:
    """
    Send the ``changed`` files of the program, activate it and wait until it runs. ``boot`` is the jig's boot
    identifier before the update.
    """
    for number, path in enumerate(changed, start=1):
        say(f"sending {number} of {len(changed)}: {path}")
        jig.put_file(path, _sendable(path, files))

    hashes = {path: hashlib.sha256(content).hexdigest() for path, content in files.items()}
    say("activating; the jig restarts")
    answered = True
    try:
        jig.activate(models.Activation(id=program_id, files=hashes))
    except client.Unreachable:
        answered = False  # it may have arrived all the same
    wait_for_program(jig, program_id, boot, answered)


def changed_files(files: dict[str, bytes], listing: models.UpdateListing) -> list[str]:
    """Paths whose content differs from what the slot holds."""
    return [path for path, content in files.items()
            if listing.files.get(path) != hashlib.sha256(content).hexdigest()]


def wait_for_program(jig: client.JigClient, program_id: str, boot: int | str, answered: bool = True,
                     timeout_s: float = constants.UPDATE_WAIT_TIMEOUT_S) -> None:
    """Poll until the program ``program_id`` runs confirmed; raises when the old one is back or nothing happens."""
    started = time.monotonic()
    while True:
        try:
            status = jig.status()
        except (client.JigError, pydantic.ValidationError):
            pass  # restarting
        else:
            if status.program.id == program_id and not status.program.pending:
                return
            restarted = str(status.boot) != str(boot)
            if restarted and status.program.id != program_id and not status.program.pending:
                raise RolledBack(f"the new program {program_id} failed; the jig is back on {status.program.id}")
            if not answered and not restarted and time.monotonic() - started > constants.ACTIVATION_LOST_AFTER_S:
                raise NotActivated("the activation did not reach the jig; run update again")
        if time.monotonic() - started > timeout_s:
            raise client.TimedOut(f"program {program_id} was not confirmed within {timeout_s:.0f} s")
        time.sleep(constants.UPDATE_POLL_INTERVAL_S)


def boot_stage_version(layout: models.Layout) -> int | None:
    """``BOOT_STAGE_VERSION`` of the folder's main.py."""
    main_file: pathlib.Path = layout.jig_dir / constants.MAIN_NAME
    if not main_file.is_file():
        return None
    found = _BOOT_STAGE_PATTERN.search(main_file.read_text(encoding="utf-8"))
    return int(found.group(1)) if found else None


###### PRIVATE #######

def _sendable(path: str, files: dict[str, bytes]) -> bytes:
    """The content of a program file; refuses the names of private files, which staging never collects."""
    parts = pathlib.PurePosixPath(path).parts
    private = parts[-1].lower() in constants.NEVER_STAGED or constants.LOCAL_DIR in parts
    if private or parts[0] != constants.PACKAGE_NAME:
        raise ValueError(f"{path} is not part of the program and is not sent")
    return files[path]
