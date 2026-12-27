"""
Run on the Pico by deploy.py (``mpremote run``) before the new files are copied: stops the watchdog of the running
program and removes the program and state of earlier installations. The images, the key, the WiFi settings and the
board selection stay.
"""
# pyright: reportMissingImports=false, reportUnknownMemberType=false

import os
import sys

import machine

# WATCHDOG CTRL of the RP2350 (0x400D8000) through its clear alias (+0x3000); bit 30 is ENABLE. Not verified on
# hardware. The other way out is to hold START while plugging in.
_WATCHDOG_CTRL_CLEAR = 0x400DB000
_WATCHDOG_ENABLE = 0x40000000
_DIRECTORY = 0x4000
# jig_firmware and driver_image.bin are the files of version 1.0.1.
_OBSOLETE = ("app_a", "app_b", "jig_firmware", "driver_image.bin",
             "boot_state.txt", "boot_state.txt.new")


def _remove(path: str) -> None:
    try:
        mode = os.stat(path)[0]
    except OSError:
        return
    if mode & _DIRECTORY:
        for name in os.listdir(path):
            _remove(path + "/" + name)
        os.rmdir(path)
    else:
        os.remove(path)


if "RP2350" in getattr(sys.implementation, "_machine", ""):
    machine.mem32[_WATCHDOG_CTRL_CLEAR] = _WATCHDOG_ENABLE
for _path in _OBSOLETE:
    _remove(_path)
