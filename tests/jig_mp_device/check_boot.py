# type: ignore  # runs under MicroPython, whose modules and built-ins differ from those the type checker knows
"""Device-side checks of the parts of main.py that a whole start-up does not reach."""

import sys

import codec
import fakes


class _Sys:
    path = []

    class implementation:
        _machine = "Raspberry Pi Pico 2 W with RP2350"

    def print_exception(self, error):
        pass


def _main():
    """main.py's names; START is held, so that loading it starts nothing."""
    fakes.BOARD.inputs[20] = 0
    names = {"__name__": "__main__"}
    with open("main.py") as source:
        exec(compile(source.read(), "main.py", "exec"), names)
    return names


def run():
    board = fakes.BOARD
    names = _main()

    # A button that reads released once during the reads does not count as held.
    machine = names["machine"]
    class Bouncing:
        IN, PULL_UP, OUT = "in", "up", "out"

        def __init__(self, *args, **settings):
            pass

        def value(self):
            return 1

    class Machine:
        Pin = Bouncing

    names["machine"] = Machine
    assert names["_start_held"]() is False
    names["machine"] = machine

    # A port that refuses the long watchdog period gets the shorter one.
    accepted = []

    def watchdog(timeout):
        if not accepted:
            accepted.append(None)
            raise ValueError("timeout too long")
        accepted.append(timeout)

    machine.WDT = watchdog
    names["_start_watchdog"]()
    assert accepted[1] == names["_FALLBACK_WATCHDOG_MS"]

    # A state file that cannot be replaced.
    import os
    os.mkdir("boot_state.txt.new")
    assert names["_write_state"]("a", None, 0) is False
    os.rmdir("boot_state.txt.new")

    # A confirmed program that fails pauses and resets; an interrupt stops the watchdog first.
    names["sys"] = _Sys()
    names["_start_held"] = lambda: False
    import jig_firmware.app as app

    def failing(*args):
        raise ImportError("broken")

    app.run = failing
    try:
        names["_boot"]()
    except codec.Reset:
        pass
    assert ("sleep", names["_FAILURE_PAUSE_S"], None) in board.log

    def interrupted():
        raise KeyboardInterrupt

    with open("main.py") as source:
        text = source.read()
    sys.modules["sys"] = _Sys()
    app.run = lambda *args: interrupted()
    board.inputs[20] = 1
    try:
        exec(compile(text, "main.py", "exec"), {"__name__": "__main__"})
    except KeyboardInterrupt:
        pass
    else:
        raise AssertionError("not interrupted")
    finally:
        del sys.modules["sys"]
    assert ("mem32", names["_WATCHDOG_CTRL_CLEAR"], names["_WATCHDOG_ENABLE"]) in board.log
    return "done"
