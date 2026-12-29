# type: ignore  # runs under MicroPython, whose modules and built-ins differ from those the type checker knows
"""Device-side checks of hardware.py with the fake machine and rp2: every method, on real arrays and bytes."""

import array

import fakes
from jig_firmware import checks, hardware, limits, pins


def _raises(kind, function, *args):
    try:
        function(*args)
    except kind:
        return
    raise AssertionError("nothing raised")


def run():
    board = fakes.BOARD
    jig = hardware.JigHardware()
    assert len(jig._samples) == limits.SAMPLE_COUNT and len(jig._debug_words) == limits.DEBUG_BUFFER_CHARS
    assert board.levels[pins.PWR_EN] == 0
    jig.sleep_ms(1)
    jig.start_watchdog()
    jig.sleep_ms(1)
    assert board.wdt_timeout == limits.WATCHDOG_MS and board.wdt_feeds == 1
    assert jig.ticks_diff(jig.ticks_ms(), 0) == board.now
    assert jig.restarted_by_reset() is False
    jig.check_current()
    assert jig.read_debug() == b""
    for method in (jig.open_updi_serial, jig.open_i2c, jig.pull_nfault_low, jig.release_bias):
        if method != jig.release_bias:
            _raises(RuntimeError, method)
    for probe in (jig.button_input_rise, jig.charger_input_rise):
        _raises(RuntimeError, probe)

    trace = jig.power_on()
    assert trace == [] and board.levels[pins.PWR_EN] == 1
    assert abs(jig.read_voltage("V_SW") - 4.75) < 0.01 and abs(jig.read_voltage("VBUS") - 4.7) < 0.01
    jig.read_voltage("3V3")
    jig.read_voltage("VCP_U4")
    assert 0 < jig.supply_current() < 0.01
    trace = jig.power_on(vsw_reference=4.75)
    assert trace and trace[0][0] == 0

    jig.open_updi_serial()
    jig.close_updi_serial()
    bus = jig.open_i2c()
    assert bus.writeto(0x20, b"\x00\x01") == 2
    assert bus.readfrom(0x20, 1) == b"\x00" and bus.readfrom_mem(0x20, 0, 2) == b"\x00\x00"
    # A NACK of the last byte: TX_ABRT pending with ABRT_TXDATA_NOACK.
    board.registers.update({0x40090034: 0x40, 0x40090080: 0x08})
    assert bus.writeto(0x20, b"\x00\x01") == 1
    board.registers.clear()
    jig.close_i2c()
    jig.set_bias(True)
    jig.release_bias()
    jig.pull_nfault_low()
    assert board.modes[pins.NFAULT] == "open_drain" and board.levels[pins.NFAULT] == 0
    jig.release_nfault()
    board.inputs[pins.NFAULT] = 1
    assert jig.read_nfault() is True and jig.nfault_recovers() is True
    board.sleep_us_overhead = 1000
    assert jig.nfault_recovers() is None and board.irq
    board.sleep_us_overhead = 0
    board.inputs[pins.MONITOR_FIRST] = 1
    board.inputs[pins.MONITOR_FIRST + 7] = 1
    assert jig.read_lines() == 0x81
    # The two timed reads with a pull-up: GP15 is pulled low open drain first, GP2 is never driven.
    for number, probe in ((pins.NFAULT, jig.button_input_rise), (pins.CHARGER, jig.charger_input_rise)):
        start = len(board.log)
        board.inputs[number] = 0
        assert probe() == (False, False)
        assert ("in", number, "up") in board.log[start:] and board.modes[number] == "in"
        assert board.log[-1] == ("in", number, None) and board.irq
        assert not any(entry[0] == "out" and entry[1] == number for entry in board.log[start:])
        board.sleep_us_overhead = 1000
        board.inputs[number] = 1
        assert probe() is None and board.irq and board.log[-1] == ("in", number, None)
        board.sleep_us_overhead = 0
    start = len(board.log)
    board.inputs[pins.CHARGER] = 1
    jig.charger_input_rise()
    assert not any(entry[0] in ("open_drain", "out", "value") and entry[1] == pins.CHARGER
                   for entry in board.log[start:])
    board.inputs.pop(pins.CHARGER)
    jig.press_button()
    jig.release_button()
    _raises(RuntimeError, jig.set_charger, True)
    jig.mark_controller()
    jig.set_charger(True)
    assert board.modes[pins.CHARGER] == "out" and board.levels[pins.CHARGER] == 1
    jig.set_charger(False)
    assert board.modes[pins.CHARGER] == "out" and board.levels[pins.CHARGER] == 0
    jig.set_charger(True)
    jig.power_off()
    assert board.modes[pins.CHARGER] == "in" and board.levels[pins.CHARGER] == 0
    jig.set_charger(False)
    _raises(RuntimeError, jig.set_charger, True)
    jig.power_on()
    _raises(RuntimeError, jig.set_charger, False)
    assert jig.read_bus_lines() == (False, False)

    memory = bytearray(24)
    assert jig.open_i2c_target(0x20, memory) is True
    assert jig.open_i2c_target(0x21, memory) is True
    jig.close_i2c_target()
    import machine
    saved, machine.I2CTarget = machine.I2CTarget, None
    assert jig.open_i2c_target(0x20, memory) is False
    machine.I2CTarget = saved

    board.sample = 0x1234
    board.claimed.append(0)
    samples = jig.capture_outputs()
    assert isinstance(samples, array.array) and len(samples) == limits.SAMPLE_COUNT
    assert samples[0] == 0x1234 and samples[-1] == 0x1234 and len(samples[10:20]) == 10
    assert jig.capture_outputs() is samples
    board.capture_hangs = True
    _raises(RuntimeError, jig.capture_outputs)
    board.capture_hangs = False

    jig.power_on(capture_debug=True)
    _raises(RuntimeError, jig.capture_outputs)
    fakes.receive_debug(b"S=1 N=144\r\n")
    assert jig.read_debug() == b"S=1 N=144\r\n" and jig.read_debug() == b""
    fakes.receive_debug(b"x")
    assert jig.read_debug() == b"x"

    jig.set_leds(True, False)
    assert board.levels[pins.LED_PASS] == 1 and board.levels[pins.LED_FAIL] == 0
    board.inputs[pins.START] = 0
    assert jig.start_pressed() is True

    # Over-current in the guard time and afterwards.
    board.vbus = 1.0
    _raises(checks.OverCurrentError, jig.power_on)
    assert board.levels[pins.PWR_EN] == 0
    board.vbus = 4.7
    jig.power_on()
    board.vbus = 1.0
    _raises(checks.OverCurrentError, jig.check_current)
    assert board.levels[pins.PWR_EN] == 0

    import machine
    class Refusing:
        def __init__(self, timeout):
            if timeout == limits.WATCHDOG_MS:
                raise ValueError("too long")
            board.wdt_timeout = timeout
    watchdog, machine.WDT = machine.WDT, Refusing
    jig.start_watchdog()
    assert board.wdt_timeout == limits.WATCHDOG_FALLBACK_MS
    machine.WDT = watchdog
    # Debug capture on a jig that has not sampled outputs yet.
    board.vbus = 4.7
    fresh = hardware.JigHardware()
    fresh.power_on(capture_debug=True)
    fresh.power_off()

    board.claimed = list(range(12))
    other = hardware.JigHardware()
    _raises(RuntimeError, other.capture_outputs)
    board.reset_cause = 3
    assert jig.restarted_by_reset() is True
    _raises(codec_reset(), jig.restart)
    return "done"


def codec_reset():
    import codec
    return codec.Reset
