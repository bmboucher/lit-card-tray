"""``hardware.py`` and ``app.py`` of the jig firmware against fake ``machine``, ``rp2`` and ``network`` modules."""

import collections.abc
import importlib
import typing

import pytest

from jig_firmware import checks, limits
from tests import jig_fakes

_PWR_EN = jig_fakes.PWR_EN
_GUARDED_PINS = (0, 1, 2, 3, 4, 5, 14, 15)
_INPUTS_OFF_PINS = set(_GUARDED_PINS)


@pytest.fixture
def board(monkeypatch: pytest.MonkeyPatch) -> collections.abc.Iterator[jig_fakes.Board]:
    """Install the fake modules and MicroPython's time functions, and import the device modules anew."""
    with jig_fakes.installed(monkeypatch) as state:
        yield state


def _new_jig(board: jig_fakes.Board) -> typing.Any:
    return importlib.import_module("jig_firmware.hardware").JigHardware()


def test_construction_is_safe(board: jig_fakes.Board) -> None:
    _new_jig(board)
    for number in _GUARDED_PINS:
        assert board.modes[number] == "in"
        assert ("in", number, None) in board.log
    assert board.levels[_PWR_EN] == 0
    assert not any(entry[0] in ("uart", "i2c") for entry in board.log)
    # The pins are released before anything else happens.
    switched = board.log.index(("out", _PWR_EN, 0))
    assert [entry[1] for entry in board.log[:len(_GUARDED_PINS)]] == list(_GUARDED_PINS)
    assert all(entry[0] == "in" and entry[1] in _GUARDED_PINS for entry in board.log[:switched])


def test_signals_cannot_be_driven_while_off(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    for call in (jig.open_updi_serial, jig.open_i2c, lambda: jig.set_bias(True), jig.pull_nfault_low):
        with pytest.raises(RuntimeError):
            call()


def test_power_off_releases_every_pin_before_switching(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    jig.power_on()
    jig.open_updi_serial()
    jig.open_i2c()
    jig.set_bias(True)
    jig.pull_nfault_low()
    assert board.modes[14] == "out" and board.levels[15] == 0
    start = len(board.log)

    jig.power_off()

    log = board.log[start:]
    switched = log.index(("out", _PWR_EN, 0))
    released = {entry[1] for entry in log[:switched] if entry[0] == "in" and entry[2] is None}
    assert released == set(_GUARDED_PINS)
    assert all(board.modes[number] == "in" for number in _GUARDED_PINS)
    assert ("uart_deinit", 0, None) in log[:switched]


def test_inputs_to_the_board_are_disabled_while_it_is_off(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    assert not board.inputs_on & _INPUTS_OFF_PINS
    jig.power_on()
    assert _INPUTS_OFF_PINS <= board.inputs_on
    jig.open_i2c()
    jig.power_off()
    assert not board.inputs_on & _INPUTS_OFF_PINS
    # The outputs are monitored through the buffer U4, which drives these pins all the time.
    assert set(range(6, 14)) <= board.inputs_on
    # Pins are disconnected only after the supply is off.
    log = board.log
    last_switch = len(log) - 1 - log[::-1].index(("out", _PWR_EN, 0))
    assert {entry[1] for entry in log[last_switch + 1:]} == _INPUTS_OFF_PINS


def test_nfault_is_open_drain(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    jig.power_on()
    jig.pull_nfault_low()
    jig.release_nfault()
    assert ("open_drain", 15, 1) in board.log
    assert not any(entry == ("out", 15, 1) for entry in board.log)


@pytest.mark.parametrize(("probe", "waits"), [
    ("button_input_rise", [("ms", "IDENTIFY_BUTTON_DISCHARGE_MS"), ("us", "IDENTIFY_RISE_EARLY_US"),
                           ("ms", "IDENTIFY_RISE_LATE_MS")]),
    ("charger_input_rise", [("ms", "IDENTIFY_CHARGER_SETTLE_MS"), ("us", "IDENTIFY_RISE_EARLY_US"),
                            ("ms", "IDENTIFY_RISE_LATE_MS")]),
    ("nfault_recovers", [("ms", "NFAULT_DISCHARGE_MS"), ("us", "NFAULT_RECOVERY_US")]),
])
def test_identification_probes_wait_the_times_of_limits(
        board: jig_fakes.Board, monkeypatch: pytest.MonkeyPatch, probe: str, waits: list[tuple[str, str]]) -> None:
    jig = _new_jig(board)
    jig.power_on()
    values = {name: 11 + index for index, (_, name) in enumerate(waits)}
    for name, value in values.items():
        monkeypatch.setattr(limits, name, value)
    waited: list[tuple[str, int]] = []
    device_time = importlib.import_module("jig_firmware.hardware").time

    def sleep_ms(duration: int) -> None:
        waited.append(("ms", duration))

    def sleep_us(duration: int) -> None:
        waited.append(("us", duration))

    monkeypatch.setattr(jig, "sleep_ms", sleep_ms)
    monkeypatch.setattr(device_time, "sleep_us", sleep_us)

    assert getattr(jig, probe)() is not None

    assert waited == [(unit, values[name]) for unit, name in waits]


@pytest.mark.parametrize(("probe", "number", "pulls_low"), [
    ("button_input_rise", 15, True), ("charger_input_rise", 2, False),
])
def test_timed_input_probes_release_on_every_path(
        board: jig_fakes.Board, monkeypatch: pytest.MonkeyPatch, probe: str, number: int, pulls_low: bool) -> None:
    jig = _new_jig(board)
    with pytest.raises(RuntimeError):
        getattr(jig, probe)()
    jig.power_on()
    start = len(board.log)
    assert getattr(jig, probe)() is not None
    log = board.log[start:]
    assert ("in", number, "up") in log and log[-1] == ("in", number, None)
    assert any(entry[0] == "open_drain" and entry[1] == number for entry in log) == pulls_low
    assert not any(entry[0] == "out" and entry[1] == number for entry in log)

    def fail(duration: int) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(importlib.import_module("jig_firmware.hardware").time, "sleep_us", fail)
    with pytest.raises(KeyboardInterrupt):
        getattr(jig, probe)()
    assert board.log[-1] == ("in", number, None) and board.modes[number] == "in"


def test_short_circuit_trips_after_the_blanking_time(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    board.vbus = 0.0
    started = board.now
    with pytest.raises(checks.OverCurrentError):
        jig.power_on()
    assert board.levels[_PWR_EN] == 0
    # 8 ms to select the multiplexer channel, then 10 ms of blanking.
    assert 18 <= board.now - started <= 20


def test_current_check_after_power_on(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    assert jig.power_on() == []
    assert abs(jig.supply_current() - 0.05 / 22) < 0.001
    board.vbus = 2.0
    with pytest.raises(checks.OverCurrentError):
        jig.check_current()
    assert board.levels[_PWR_EN] == 0


def test_status_trace_uses_the_reference(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    jig.read_voltage("STATUS")
    trace = jig.power_on(vsw_reference=4.75)
    assert len(trace) >= 90 and trace[0][0] == 0


def test_capture_takes_a_free_state_machine(board: jig_fakes.Board) -> None:
    board.status_claimed = {0, 1}
    jig = _new_jig(board)
    assert len(jig.capture_outputs()) == 3000
    assert len(jig.capture_outputs()) == 3000
    assert board.machines == [2]
    settings = [entry[2] for entry in board.log if entry[0] == "dma"]
    assert len(settings) == 2
    first = typing.cast("dict[str, typing.Any]", settings[0])
    # State machine 2 of PIO 0: its receive data request is 4 + 2.
    assert first["count"] == 1500 and first["ctrl"]["treq_sel"] == 6 and first["ctrl"]["size"] == 2


def test_capture_time_out(board: jig_fakes.Board) -> None:
    board.capture_hangs = True
    jig = _new_jig(board)
    with pytest.raises(RuntimeError, match="timed out"):
        jig.capture_outputs()


def test_start_button_is_debounced(board: jig_fakes.Board) -> None:
    app = importlib.import_module("jig_firmware.app")
    jig = _new_jig(board)
    button = app.Button(jig)
    presses: list[bool] = []

    def hold(pin_level: int, duration_ms: int) -> None:
        board.levels[20] = pin_level
        for _ in range(duration_ms // 10):
            presses.append(button.was_pressed())
            board.now += 10

    hold(1, 100)
    hold(0, 20)
    hold(1, 100)
    assert sum(presses) == 0
    hold(0, 500)
    assert sum(presses) == 1
    hold(1, 100)
    hold(0, 100)
    assert sum(presses) == 2


def test_wifi_retries_without_blocking(board: jig_fakes.Board, monkeypatch: pytest.MonkeyPatch) -> None:
    network_link = importlib.import_module("jig_firmware.network_link")
    monkeypatch.setattr(network_link.wifi, "SSID", "test network")
    jig = _new_jig(board)
    link = network_link.NetworkLink(jig)
    for _ in range(31):
        link.poll()
        board.now += 1000
    names = [entry[0] for entry in board.log]
    assert names.count("connect") == 3
    assert names.index("hostname") < names.index("wlan_active")


def _outputs_driven_high(board: jig_fakes.Board) -> set[int]:
    """GPIOs that were ever configured as, or set on, a push-pull output at level 1."""
    push_pull: set[int] = set()
    driven: set[int] = set()
    for operation, number, value in board.log:
        if operation in ("in", "open_drain", "uart", "i2c", "i2c_target"):
            push_pull.discard(number)
        if operation == "out":
            push_pull.add(number)
        if operation in ("out", "value") and number in push_pull and value == 1:
            driven.add(number)
    return driven


def _exercise(jig: typing.Any, board: jig_fakes.Board) -> None:
    jig.start_watchdog()
    jig.power_on(capture_debug=True)
    board.receive_debug(b"F=4 N=144 R=1\r\n")
    jig.read_debug()
    jig.press_button()
    jig.release_button()
    jig.read_bus_lines()
    jig.open_i2c_target(0x20, bytearray(24))
    jig.close_i2c_target()
    jig.nfault_recovers()
    jig.read_lines()
    jig.set_bias(True)
    jig.release_bias()
    jig.power_off()
    jig.power_on()
    jig.open_i2c()
    jig.capture_outputs()
    jig.pull_nfault_low()
    jig.power_off()


def test_no_guarded_signal_is_driven_high_without_the_charger_call(board: jig_fakes.Board) -> None:
    """GP3, 4, 5 and 15 are never push-pull outputs, and GP2 only through ``set_charger``, not used here."""
    jig = _new_jig(board)
    _exercise(jig, board)
    assert not _outputs_driven_high(board) & {2, 3, 4, 5, 15}
    assert not any(operation == "out" and number in (2, 3, 4, 5, 15) for operation, number, _ in board.log)


def test_charger_drive_touches_only_gp2(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    jig.power_on(capture_debug=True)
    jig.mark_controller()
    for present in (True, False, True):
        jig.set_charger(present)
        assert board.modes[2] == "out" and board.levels[2] == int(present)
    _exercise(jig, board)
    assert _outputs_driven_high(board) & {2, 3, 4, 5, 15} == {2}
    assert not any(operation == "out" and number in (3, 4, 5, 15) for operation, number, _ in board.log)


def test_charger_needs_a_powered_board_marked_as_controller(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    for call in (lambda: jig.set_charger(True), jig.mark_controller):
        with pytest.raises(RuntimeError):
            call()
    jig.set_charger(False)
    jig.power_on()
    for present in (True, False):
        with pytest.raises(RuntimeError, match="not identified"):
            jig.set_charger(present)
    # Switching off forgets the mark.
    jig.mark_controller()
    jig.power_off()
    jig.power_on()
    with pytest.raises(RuntimeError, match="not identified"):
        jig.set_charger(True)
    assert not any(operation == "out" and number == 2 for operation, number, _ in board.log)


def _power_off(jig: typing.Any, board: jig_fakes.Board) -> None:
    del board
    jig.power_off()


def _over_current(jig: typing.Any, board: jig_fakes.Board) -> None:
    board.vbus = 2.0
    with pytest.raises(checks.OverCurrentError):
        jig.check_current()


def _over_current_at_power_on(jig: typing.Any, board: jig_fakes.Board) -> None:
    board.vbus = 0.0
    with pytest.raises(checks.OverCurrentError):
        jig.power_on()


def _restart(jig: typing.Any, board: jig_fakes.Board) -> None:
    del board
    with pytest.raises(jig_fakes.Reset):
        jig.restart()


@pytest.mark.parametrize("switch_off", [_power_off, _over_current, _over_current_at_power_on, _restart])
def test_charger_pin_is_released_before_the_board_is_switched_off(
        board: jig_fakes.Board, switch_off: collections.abc.Callable[[typing.Any, jig_fakes.Board], None]) -> None:
    jig = _new_jig(board)
    jig.power_on()
    jig.mark_controller()
    jig.set_charger(True)
    start = len(board.log)

    switch_off(jig, board)

    log = board.log[start:]
    switched = log.index(("out", _PWR_EN, 0))
    on_gp2 = [(operation, value) for operation, number, value in log[:switched] if number == 2]
    # Driven low first, then released without a pull.
    assert on_gp2[-1] == ("in", None) and ("out", 0) in on_gp2
    assert board.modes[2] == "in" and 2 not in board.inputs_on and board.levels[_PWR_EN] == 0


def test_button_is_open_drain_and_needs_power(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    with pytest.raises(RuntimeError):
        jig.press_button()
    jig.release_button()
    jig.power_on()
    jig.press_button()
    assert board.modes[15] == "open_drain" and board.levels[15] == 0
    jig.power_off()
    assert board.modes[15] == "in"


def test_pullup_probe_reads_with_interrupts_off(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    with pytest.raises(RuntimeError):
        jig.nfault_recovers()
    jig.power_on()
    for level in (1, 0):
        board.input_levels[15] = level
        start = len(board.log)
        assert jig.nfault_recovers() is bool(level)
        operations = [(entry[0], entry[1]) for entry in board.log[start:]]
        off = operations.index(("disable_irq", 0))
        assert operations[off + 1:off + 3] == [("in", 15), ("enable_irq", 0)]
    assert board.irq_enabled


def test_pullup_probe_gives_no_answer_when_it_is_slow(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    jig.power_on()
    board.sleep_us_overhead = 1000
    assert jig.nfault_recovers() is None
    assert [entry[0] for entry in board.log].count("disable_irq") == 3
    assert board.irq_enabled


def test_debug_capture_starts_before_the_guard_time_and_stops_with_the_power(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    started = board.now
    jig.power_on(capture_debug=True)
    activated = next(index for index, entry in enumerate(board.log) if entry[0] == "sm_active")
    assert ("in", 3, "up") in board.log[:activated]
    assert board.now - started >= 100
    board.receive_debug(b"S=1 N=144\r\n")
    assert jig.read_debug() == b"S=1 N=144\r\n"
    assert jig.read_debug() == b""
    board.receive_debug(b"x")
    assert jig.read_debug() == b"x"
    with pytest.raises(RuntimeError):
        jig.capture_outputs()
    jig.power_off()
    assert jig.read_debug() == b"" and ("sm_active", 0, None) in board.log
    assert board.modes[3] == "in" and 3 not in board.inputs_on
    # The sampler has the state machine back.
    jig.power_on()
    assert len(jig.capture_outputs()) == 3000
    assert len(board.machines) == 1


def _open_i2c(board: jig_fakes.Board) -> typing.Any:
    jig = _new_jig(board)
    jig.power_on()
    return jig.open_i2c()


def _assert_no_abort_left(board: jig_fakes.Board) -> None:
    assert not board.i2c_raw_intr & 0x40 and board.i2c_abort_source == 0


def test_i2c_write_returns_the_length_when_every_byte_is_acknowledged(board: jig_fakes.Board) -> None:
    bus = _open_i2c(board)
    assert bus.writeto(0x20, bytes((0, 1, 2))) == 3
    _assert_no_abort_left(board)
    assert not any(entry[0] == "i2c_clear_abort" for entry in board.log)


@pytest.mark.parametrize(("data", "returned", "flushed", "acknowledged"), [
    ((24, 0), 1, 1, 0),
    ((23, 1, 2, 3), 3, 1, 2),
    # Bit 31 of the source register is set.
    ((23, 1, 2, 3), 1, 256, 0),
])
def test_i2c_write_subtracts_the_flushed_bytes(
        board: jig_fakes.Board, data: tuple[int, ...], returned: int, flushed: int, acknowledged: int) -> None:
    bus = _open_i2c(board)
    board.i2c_count = returned
    board.i2c_left_abort_source = flushed << 23
    assert bus.writeto(0x20, bytes(data)) == acknowledged


@pytest.mark.parametrize("data", [(24,), (23, 1, 2)])
def test_i2c_write_notices_a_nack_of_the_last_byte(board: jig_fakes.Board, data: tuple[int, ...]) -> None:
    bus = _open_i2c(board)
    board.i2c_left_raw_intr, board.i2c_left_abort_source = 0x40, 0x08
    assert bus.writeto(0x20, bytes(data)) == len(data) - 1
    _assert_no_abort_left(board)


def test_i2c_abort_is_cleared_when_a_write_raises(board: jig_fakes.Board) -> None:
    bus = _open_i2c(board)
    board.i2c_left_raw_intr, board.i2c_left_abort_source = 0x40, 0x08
    board.i2c_error = OSError(110)
    with pytest.raises(OSError):
        bus.writeto(0x20, bytes((0, 1)))
    _assert_no_abort_left(board)


@pytest.mark.parametrize("error", [None, OSError(5)])
@pytest.mark.parametrize(("method", "arguments"), [("readfrom", (0x20, 1)), ("readfrom_mem", (0x20, 0, 1))])
def test_i2c_abort_is_cleared_after_a_read(
        board: jig_fakes.Board, method: str, arguments: tuple[int, ...], error: OSError | None) -> None:
    bus = _open_i2c(board)
    board.i2c_left_raw_intr, board.i2c_left_abort_source = 0x40, 0x08
    board.i2c_error = error
    if error is None:
        assert getattr(bus, method)(*arguments) == bytes(1)
    else:
        with pytest.raises(OSError):
            getattr(bus, method)(*arguments)
    _assert_no_abort_left(board)


def test_i2c_target_is_closed_by_power_off(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    with pytest.raises(RuntimeError):
        jig.open_i2c_target(0x20, bytearray(24))
    jig.power_on()
    assert jig.open_i2c_target(0x21, bytearray(24))
    jig.power_off()
    names = [entry[0] for entry in board.log]
    assert names.count("i2c_target") == names.count("i2c_target_deinit") == 1
    assert board.modes[4] == board.modes[5] == "in"


def test_missing_i2c_target_is_reported(board: jig_fakes.Board, monkeypatch: pytest.MonkeyPatch) -> None:
    jig = _new_jig(board)
    jig.power_on()
    monkeypatch.delattr("machine.I2CTarget")
    assert not jig.open_i2c_target(0x20, bytearray(24))


def test_watchdog_is_fed_by_every_wait(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    jig.sleep_ms(10)
    jig.feed_watchdog()
    assert board.watchdog_timeout is None and board.watchdog_feeds == 0
    jig.start_watchdog()
    jig.sleep_ms(10)
    jig.feed_watchdog()
    assert board.watchdog_timeout == limits.WATCHDOG_MS
    assert board.watchdog_feeds == 2


@pytest.mark.parametrize(("limit_ms", "expected"), [(16777, 16000), (8388, 8300)])
def test_watchdog_time_fits_the_micropython_version(board: jig_fakes.Board, limit_ms: int, expected: int) -> None:
    board.watchdog_limit_ms = limit_ms
    jig = _new_jig(board)
    jig.start_watchdog()
    jig.feed_watchdog()
    assert board.watchdog_timeout == expected and board.watchdog_feeds == 1


def test_restart_switches_off_first(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    jig.power_on()
    with pytest.raises(jig_fakes.Reset):
        jig.restart()
    assert board.levels[_PWR_EN] == 0 and board.log[-1][0] == "reset"
    assert not jig.restarted_by_reset()
    board.reset_cause = 3
    assert jig.restarted_by_reset()


def test_read_lines_maps_gp6_to_gp13(board: jig_fakes.Board) -> None:
    jig = _new_jig(board)
    board.input_levels.update({6: 1, 9: 1, 13: 1})
    assert jig.read_lines() == 0b10001001
