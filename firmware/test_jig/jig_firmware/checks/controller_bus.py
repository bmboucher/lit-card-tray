"""
Controller board: what it writes to the driver boards. The Pico answers as one driver board at a time, at each of the
six addresses in turn, during the draw animation and then while the picked slots are shown.
"""

from jig_firmware import controller_debug, limits
from jig_firmware.checks import controller_power

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]

_ADDRESSES = tuple(range(0x20, 0x26))
_REGISTERS = 24
# One byte, as bytes: MicroPython cannot search a bytearray for an int, or multiply a bytearray.
_UNWRITTEN = b"\xee"
_ANIMATION_VALUES = (0, 90, limits.CTRL_PICK_BRIGHTNESS)


def check_frames(jig: "interfaces.Jig", report: "report_module.Report", monitor: "controller_debug.Monitor") -> None:
    """
    Frames during the draw and after it. Waits for the end of the draw in any case, since a press does nothing
    before that.
    """
    report.heading("Bus frames")
    animation: list[bytes | None] | None = []
    if not limits.CONTROLLER_BUS_CHECK:
        report.note("Frame checks skipped: CONTROLLER_BUS_CHECK is off.")
    else:
        controller_power.wait_bus_high(jig, limits.CTRL_STATUS_ON_TIMEOUT_MS)
        animation = _capture_all(jig, limits.CTRL_FRAME_DWELL_MS)
    shown_state = monitor.wait_for(controller_debug.STATE, limits.CTRL_DRAW_TIMEOUT_MS, controller_power.STATE_SHOW)
    shown: list[bytes | None] | None = None
    if limits.CONTROLLER_BUS_CHECK and animation is not None and shown_state is not None:
        shown = _capture_all(jig, limits.CTRL_REFRESH_WAIT_MS)

    if animation is None:
        report.check("Bus frames", False, "this MicroPython has no machine.I2CTarget")
    else:
        for address, frame in zip(_ADDRESSES, animation):
            _report_frame(report, address, frame)
    report.check("Draw ends in SHOW", shown_state is not None)
    if limits.CONTROLLER_BUS_CHECK and animation is not None:
        slots = shown_state.second if shown_state is not None else 0
        problem = _show_problem(shown, slots)
        report.check("SHOW lights the picked slots", not problem, problem)


###### PRIVATE #######

def _capture_all(jig: "interfaces.Jig", wait_ms: int) -> "list[bytes | None] | None":
    """One frame per address, None for an address that got none; None altogether without I2C target support."""
    frames: list[bytes | None] = []
    for address in _ADDRESSES:
        memory = bytearray(_UNWRITTEN * _REGISTERS)
        try:
            if not jig.open_i2c_target(address, memory):
                return None
            started = jig.ticks_ms()
            while _UNWRITTEN in memory and jig.ticks_diff(jig.ticks_ms(), started) < wait_ms:
                jig.check_current()
                jig.sleep_ms(1)
            frames.append(None if _UNWRITTEN in memory else bytes(memory))
        finally:
            jig.close_i2c_target()
    return frames


def _report_frame(report: "report_module.Report", address: int, frame: "bytes | None") -> None:
    name = "Frame at 0x{:02X}".format(address)
    if frame is None:
        report.check(name, False, "no complete frame")
        return
    wrong = [(register, value) for register, value in enumerate(frame) if value not in _ANIMATION_VALUES]
    detail = "register {} holds {}".format(*wrong[0]) if wrong else ""
    report.check(name, not wrong, detail)


def _show_problem(frames: "list[bytes | None] | None", slots: int) -> str:
    """Empty when exactly the right number of slots in use are lit, all at the pick brightness."""
    if frames is None:
        return "the draw did not end"
    lit: list[int] = []
    for board, frame in enumerate(frames):
        if frame is None:
            return "no complete frame at 0x{:02X}".format(_ADDRESSES[board])
        for register, value in enumerate(frame):
            slot = board * _REGISTERS + register
            if not value:
                continue
            if value != limits.CTRL_PICK_BRIGHTNESS:
                return "slot {} is at {}".format(slot, value)
            if slot >= slots:
                return "slot {} is lit, only {} are in use".format(slot, slots)
            lit.append(slot)
    wanted = min(limits.CTRL_PICK_COUNT, slots)
    return "" if len(lit) == wanted else "{} slots lit, expected {}".format(len(lit), wanted)
