"""The key file. The key itself never appears in a message, a return value meant for printing or an exception."""

import os
import pathlib
import re
import secrets

from jig_tools import models

_KEY_BYTES = 32
_KEY_PATTERN = re.compile(r"[0-9a-fA-F]{64}")


class KeyFileError(Exception):
    """The key file is missing or unusable."""


def pending_path(path: pathlib.Path) -> pathlib.Path:
    """Where a new key waits until the Pico has it."""
    return path.with_name(path.name + ".new")


def ensure_key(path: pathlib.Path, rotate: bool = False) -> models.KeyAction:
    """
    Create the key file when there is none; an existing good key is kept. ``rotate`` leaves the old key in place and
    writes the new one beside it, where it stays until ``commit_key``. A new key that an earlier call left there is
    used again, rotating or not, because the Pico may already have it.
    """
    pending = pending_path(path)
    if pending.exists():
        try:
            read_key(pending)
        except KeyFileError:
            pending.unlink()  # a half-written file, which was never copied anywhere
        else:
            return models.KeyAction.ROTATED
    existed = path.exists()
    if existed and not rotate:
        read_key(path)
        return models.KeyAction.KEPT

    path.parent.mkdir(parents=True, exist_ok=True)
    # No line end: the Pico accepts exactly 64 characters.
    (pending if existed else path).write_bytes(secrets.token_hex(_KEY_BYTES).encode("ascii"))
    return models.KeyAction.ROTATED if existed else models.KeyAction.CREATED


def key_to_install(path: pathlib.Path) -> pathlib.Path:
    """The file to copy to the Pico: a new key when one is waiting."""
    pending = pending_path(path)
    return pending if pending.exists() else path


def commit_key(path: pathlib.Path) -> None:
    """The Pico has the key of ``key_to_install``: a waiting new key takes the old one's place."""
    pending = pending_path(path)
    if pending.exists():
        os.replace(pending, path)


def read_key(path: pathlib.Path) -> bytes:
    """The 32 key bytes."""
    try:
        text = path.read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        raise KeyFileError(f"no key file at {path}; deploy.py creates it (USB)") from None
    if not _KEY_PATTERN.fullmatch(text):
        raise KeyFileError(f"{path} does not hold 64 hexadecimal characters; deploy.py --rotate-key replaces it")
    return bytes.fromhex(text)
