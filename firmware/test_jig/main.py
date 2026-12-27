"""
Boot stage of the test jig: MicroPython runs this file at power-up. It chooses the program slot, starts its program
and returns to the old slot when an updated program fails. It is installed over USB only and imports nothing of the
program before the slot is chosen.

``boot_state.txt`` exists only after an update and holds lines ``name=value``: ``active`` (the slot that is known to
work, ``a`` or ``b``), ``pending`` (an updated slot that is not yet confirmed) and ``tries`` (starts left for it).
``jig_firmware/update.py`` writes the same file.
"""

import os
import sys
import time

import machine

BOOT_STAGE_VERSION = 1
"""Reported in the jig's status."""

_STATE_FILE = "boot_state.txt"
_SLOTS = ("a", "b")
_PENDING_WATCHDOG_MS = 16000
# MicroPython 1.26 to 1.28 refuse more than 8388 ms on the RP2350.
_FALLBACK_WATCHDOG_MS = 8300
_FAILURE_PAUSE_S = 10
_START_PIN, _LED_PASS_PIN, _LED_FAIL_PIN = 20, 21, 22
_START_READS = 3
_START_READ_PERIOD_MS = 10
# WATCHDOG CTRL of the RP2350 (0x400D8000) through its clear alias (+0x3000); bit 30 is ENABLE. MicroPython cannot
# stop a watchdog. Not verified on hardware; the other way out is to hold START while plugging in.
_WATCHDOG_CTRL_CLEAR = 0x400DB000
_WATCHDOG_ENABLE = 0x40000000


def _start_held():
    button = machine.Pin(_START_PIN, machine.Pin.IN, machine.Pin.PULL_UP)
    for _ in range(_START_READS):
        time.sleep_ms(_START_READ_PERIOD_MS)
        if button.value():
            return False
    return True


def _read_state():
    """(active, pending or None, tries); slot a with nothing pending when the file is missing or unreadable."""
    try:
        with open(_STATE_FILE, "r") as state_file:
            lines = state_file.read().split("\n")
        values = dict(line.strip().split("=", 1) for line in lines if line.strip())
        active, pending = values["active"], values.get("pending")
        tries = int(values.get("tries", "0"))
    except (OSError, ValueError, KeyError):
        return _SLOTS[0], None, 0
    if active not in _SLOTS:
        return _SLOTS[0], None, 0
    if pending not in _SLOTS or pending == active:
        pending = None
    return active, pending, tries


def _write_state(active, pending, tries):
    """Replace the state file; False when that fails, which leaves the old one."""
    text = "active={}\n".format(active)
    if pending is not None:
        text += "pending={}\ntries={}\n".format(pending, tries)
    try:
        with open(_STATE_FILE + ".new", "w") as state_file:
            state_file.write(text)
        # MicroPython has no os.replace; its rename replaces an existing file.
        getattr(os, "replace", os.rename)(_STATE_FILE + ".new", _STATE_FILE)
    except OSError:
        return False
    return True


def _choose():
    """
    (slot to start, whether it is pending, active slot). A start of a pending slot is counted before it is made; when
    it cannot be counted, the slot is not started.
    """
    active, pending, tries = _read_state()
    if pending is not None:
        if tries > 0:
            if _write_state(active, pending, tries - 1):
                return pending, True, active
        else:
            _write_state(active, None, 0)
    return active, False, active


def _stop_watchdog():
    if "RP2350" in getattr(sys.implementation, "_machine", ""):
        machine.mem32[_WATCHDOG_CTRL_CLEAR] = _WATCHDOG_ENABLE


def _start_watchdog():
    try:
        machine.WDT(timeout=_PENDING_WATCHDOG_MS)
    except ValueError:
        machine.WDT(timeout=_FALLBACK_WATCHDOG_MS)


def _boot():
    if _start_held():
        for number in (_LED_PASS_PIN, _LED_FAIL_PIN):
            machine.Pin(number, machine.Pin.OUT, value=1)
        print("START was held: maintenance mode. No program is running.")
        return
    slot, pending, active = _choose()
    sys.path.insert(0, "/app_" + slot)
    try:
        # A program that hangs while loading is reset and counted. A confirmed program loads without a time limit, so
        # that a slow start cannot become a restart loop.
        if pending:
            _start_watchdog()
        from jig_firmware import app

        app.run(slot, pending, BOOT_STAGE_VERSION)
    except KeyboardInterrupt:
        raise
    except BaseException as error:
        sys.print_exception(error)
        # A program that was confirmed since it started is no longer pending in the file, and is kept.
        if pending and _read_state()[1] == slot:
            _write_state(active, None, 0)
        else:
            time.sleep(_FAILURE_PAUSE_S)
        machine.reset()


try:
    _boot()
except KeyboardInterrupt:
    # mpremote interrupts the program; a running watchdog would reset the Pico while files are copied.
    _stop_watchdog()
    raise
