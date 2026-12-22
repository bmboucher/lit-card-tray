"""``hardware.py`` and ``app.py`` of the jig firmware against fake ``machine``, ``rp2`` and ``network`` modules."""

import collections.abc
import importlib
import sys
import types
import typing

import pytest

from jig_firmware import checks

_PWR_EN = 16
_GUARDED_PINS = (0, 1, 4, 5, 14, 15)
_INPUTS_OFF_PINS = {*_GUARDED_PINS, 2, 3}
_INPUT_ENABLE_CLEAR_GPIO0 = 0x4003B004


class Board:
    """Shared state of the fakes: a log of pin and peripheral operations, a clock and ADC voltages."""

    def __init__(self) -> None:
        self.log: list[tuple[str, int, object]] = []
        self.modes: dict[int, str] = {}
        self.levels: dict[int, int] = {}
        self.now = 0
        self.inputs_on: set[int] = set()
        self.vbus = 4.7
        self.vsw = 4.75
        self.status_claimed: set[int] = set()
        self.capture_hangs = False
        self.machines: list[int] = []

    def powered(self) -> bool:
        return self.levels.get(_PWR_EN) == 1


def _build_fakes(board: Board) -> dict[str, types.ModuleType]:
    class Pin:
        IN, OUT, OPEN_DRAIN, PULL_UP = "in", "out", "open_drain", "up"

        def __init__(self, number: int, mode: str | None = None, pull: str | None = None,
                     value: int | None = None) -> None:
            self.number = number
            if mode is not None:
                self.init(mode, pull, value=value)

        def init(self, mode: str, pull: str | None = None, value: int | None = None) -> None:
            board.modes[self.number] = mode
            board.inputs_on.add(self.number)
            if value is not None:
                board.levels[self.number] = value
            board.log.append((mode, self.number, pull if mode == self.IN else value))

        def value(self, level: int | None = None) -> int:
            if level is None:
                return board.levels.get(self.number, 0)
            board.levels[self.number] = level
            board.log.append(("value", self.number, level))
            return level

    class ADC:
        def __init__(self, pin: Pin) -> None:
            self.number = pin.number

        def read_u16(self) -> int:
            if not board.powered():
                volts = 0.0
            elif self.number == 28:
                volts = board.vbus / 2
            else:
                volts = board.vsw / 2
            return round(volts / 3.3 * 65535)

    class UART:
        def __init__(self, number: int, **settings: object) -> None:
            board.log.append(("uart", number, settings))
            board.modes[0] = board.modes[1] = "uart"

        def deinit(self) -> None:
            board.log.append(("uart_deinit", 0, None))

    class I2C:
        def __init__(self, number: int, **settings: object) -> None:
            board.log.append(("i2c", number, settings))
            board.modes[4] = board.modes[5] = "i2c"

    class StateMachine:
        def __init__(self, number: int) -> None:
            if number in board.status_claimed:
                raise ValueError("StateMachine claimed by external resource")
            board.machines.append(number)

        def init(self, program: object, **settings: object) -> None:
            board.log.append(("sm_init", 0, settings))

        def active(self, on: int) -> None:
            board.log.append(("sm_active", on, None))

    class DMA:
        def pack_ctrl(self, **fields: object) -> dict[str, object]:
            return fields

        def config(self, **settings: object) -> None:
            board.log.append(("dma", 0, settings))

        def active(self, on: int | None = None) -> bool:
            return board.capture_hangs

    class WLAN:
        def __init__(self, interface: int) -> None:
            self.attempts = 0

        def active(self, on: bool) -> None:
            board.log.append(("wlan_active", 0, on))

        def isconnected(self) -> bool:
            return False

        def connect(self, ssid: str, password: str) -> None:
            board.log.append(("connect", 0, ssid))

    class Memory:
        def __setitem__(self, address: int, value: int) -> None:
            assert value == 0x40
            number, remainder = divmod(address - _INPUT_ENABLE_CLEAR_GPIO0, 4)
            assert remainder == 0 and 0 <= number < 30
            board.inputs_on.discard(number)
            board.log.append(("input_off", number, None))

    machine = types.ModuleType("machine")
    vars(machine).update(Pin=Pin, ADC=ADC, UART=UART, I2C=I2C, mem32=Memory())
    rp2 = types.ModuleType("rp2")

    def asm_pio(**settings: object) -> collections.abc.Callable[[object], object]:
        return lambda program: program

    vars(rp2).update(asm_pio=asm_pio, PIO=types.SimpleNamespace(SHIFT_RIGHT=1), StateMachine=StateMachine, DMA=DMA)
    network = types.ModuleType("network")
    def hostname(name: str) -> None:
        board.log.append(("hostname", 0, name))

    vars(network).update(STA_IF=0, WLAN=WLAN, hostname=hostname)
    return {"machine": machine, "rp2": rp2, "network": network}


@pytest.fixture
def board(monkeypatch: pytest.MonkeyPatch) -> collections.abc.Iterator[Board]:
    """Install the fake modules and MicroPython's time functions, and import the device modules anew."""
    state = Board()
    for name, module in _build_fakes(state).items():
        monkeypatch.setitem(sys.modules, name, module)

    def sleep_ms(duration: int) -> None:
        state.now += duration

    def ticks_ms() -> int:
        return state.now

    def ticks_diff(later: int, earlier: int) -> int:
        return later - earlier

    monkeypatch.setattr("time.sleep_ms", sleep_ms, raising=False)
    monkeypatch.setattr("time.ticks_ms", ticks_ms, raising=False)
    monkeypatch.setattr("time.ticks_diff", ticks_diff, raising=False)
    names = ("jig_firmware.hardware", "jig_firmware.network_link", "jig_firmware.app")
    for name in names:
        sys.modules.pop(name, None)
    yield state
    for name in names:
        sys.modules.pop(name, None)


def _new_jig(board: Board) -> typing.Any:
    return importlib.import_module("jig_firmware.hardware").JigHardware()


def test_construction_is_safe(board: Board) -> None:
    _new_jig(board)
    for number in _GUARDED_PINS:
        assert board.modes[number] == "in"
        assert ("in", number, None) in board.log
    assert board.levels[_PWR_EN] == 0
    assert not any(entry[0] in ("uart", "i2c") for entry in board.log)
    # The pins are released before anything else happens.
    switched = board.log.index(("out", _PWR_EN, 0))
    assert [entry[1] for entry in board.log[:6]] == list(_GUARDED_PINS)
    assert all(entry[0] == "in" and entry[1] in _GUARDED_PINS for entry in board.log[:switched])


def test_signals_cannot_be_driven_while_off(board: Board) -> None:
    jig = _new_jig(board)
    for call in (jig.open_updi_serial, jig.open_i2c, lambda: jig.set_bias(True), jig.pull_nfault_low):
        with pytest.raises(RuntimeError):
            call()


def test_power_off_releases_every_pin_before_switching(board: Board) -> None:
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


def test_inputs_to_the_board_are_disabled_while_it_is_off(board: Board) -> None:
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


def test_nfault_is_open_drain(board: Board) -> None:
    jig = _new_jig(board)
    jig.power_on()
    jig.pull_nfault_low()
    jig.release_nfault()
    assert ("open_drain", 15, 1) in board.log
    assert not any(entry == ("out", 15, 1) for entry in board.log)


def test_short_circuit_trips_after_the_blanking_time(board: Board) -> None:
    jig = _new_jig(board)
    board.vbus = 0.0
    started = board.now
    with pytest.raises(checks.OverCurrentError):
        jig.power_on()
    assert board.levels[_PWR_EN] == 0
    # 8 ms to select the multiplexer channel, then 10 ms of blanking.
    assert 18 <= board.now - started <= 20


def test_current_check_after_power_on(board: Board) -> None:
    jig = _new_jig(board)
    assert jig.power_on() == []
    assert abs(jig.supply_current() - 0.05 / 22) < 0.001
    board.vbus = 2.0
    with pytest.raises(checks.OverCurrentError):
        jig.check_current()
    assert board.levels[_PWR_EN] == 0


def test_status_trace_uses_the_reference(board: Board) -> None:
    jig = _new_jig(board)
    jig.read_voltage("STATUS")
    trace = jig.power_on(vsw_reference=4.75)
    assert len(trace) >= 90 and trace[0][0] == 0


def test_capture_takes_a_free_state_machine(board: Board) -> None:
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


def test_capture_time_out(board: Board) -> None:
    board.capture_hangs = True
    jig = _new_jig(board)
    with pytest.raises(RuntimeError, match="timed out"):
        jig.capture_outputs()


def test_start_button_is_debounced(board: Board) -> None:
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


def test_wifi_retries_without_blocking(board: Board, monkeypatch: pytest.MonkeyPatch) -> None:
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
