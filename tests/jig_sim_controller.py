"""
A simulated test jig with a controller board in it, for the tests of the jig firmware. The behaviour of the board is
written from firmware/controller/README.md, src/config.h and pcb/controller_board (netlist and jig_pinout.md), not by
calling the code under test. It advances in steps of 1 ms inside ``sleep_ms``.

The chip, the UPDI UART, the multiplexer model and the common parts of the jig come from ``jig_sim``.
"""

from tests import jig_sim

_VSW_V = 4.75
_SHUNT_OHM = 22.0
_BOOT_MS = 70
_DEBOUNCE_MS = 30
_LONG_PRESS_MS = 800
_RAIL_UP_TIMEOUT_MS = 300
_BOOT_TIMEOUT_MS = 600
_BOOT_POLL_MS = 20
_BLANK_MS = 20
_FRAME_MS = 20
_SHOW_REFRESH_MS = 1000
_WAKE_TIMEOUT_MS = 8000
_SHOW_TIMEOUT_MS = 600_000
_DRAW_MS = 3600
_SHUFFLE_MS = 1800
_REVEAL_STEP_MS = 150
_LIGHT_SETTLE_MS = 100
_LIGHT_INTERVAL_MS = {0: 500, 2: 1000}
_DARK_READING = 460
_LIGHT_READING = 297
_RAIL_RISE_V_PER_MS = 0.15
_RAIL_FALL_V_PER_MS = 0.012
_LIGHT_PULSE_V = 3.3 * 490 / 1490
_SHOW_BRIGHTNESS = 180
_SHUFFLE_BRIGHTNESS = 90
_PICKS = (3, 17, 30, 44, 61, 77, 92, 108, 121, 139)
_SLOTS_PER_DRIVER = 24
_LINE_PINS = ("P22", "P23", "P24", "P25", "P26", "P27", "P28", "P29")

CLOSED, WAKE, IDLE, DRAW, SHOW = range(5)


class ControllerFaults(jig_sim.Faults):
    """What is wrong with the simulated controller board, besides the faults common to both boards."""

    def __init__(self) -> None:
        super().__init__()
        self.firmware = "blank"
        self.no_debug = False
        self.restarts = False
        """A second boot line appears."""
        self.garbage = False
        """An unreadable line appears."""
        self.sw_en_stuck: float | None = None
        self.rail_stuck_off = False
        self.rail_stuck_on = False
        self.status_stuck: float | None = None
        self.button1_open = False
        self.button2_open = False
        self.button2_acts = False
        """Button 2 behaves like button 1."""
        self.light_open = False
        self.light_reading: int | None = None
        self.sda_stuck_low = False
        self.silent_address: int | None = None
        self.bad_frame: int | None = None
        """Address whose frames hold one wrong byte."""
        self.no_i2c_target = False
        self.supply_v = _VSW_V
        """V_SW of the jig."""
        self.ldo_drop_v = 0.5
        """+5V less VIN_LDO, across R1."""
        self.discharge_3v3_ms = 0
        """Time the 3.3 V rail takes to fall after switching off."""
        self.surge_press: int | None = None
        """The board draws too much from ``surge_after_ms`` after the start of this press (counted from 1)."""
        self.surge_after_ms = 0
        self.surge_on_target = False
        """The board draws too much once the jig answers on the bus."""


class _Button:
    def __init__(self) -> None:
        self.raw = False
        self.raw_since = 0
        self.pressed = False
        self.pressed_since = 0
        self.long_reported = False


class SimulatedControllerJig(jig_sim.SimulatedJig):
    """Implements the ``Jig`` interface of the firmware around a simulated controller board."""

    def __init__(self, faults: ControllerFaults | None = None, jumpers: int = 0) -> None:
        self.settings = faults or ControllerFaults()
        super().__init__(self.settings, jumpers)
        self.held: set[int] = set()
        """Buttons the jig is pulling low."""
        self.presses: list[int] = []
        self.capture_on = False
        self.target: tuple[int, bytearray] | None = None
        self._debug = bytearray()
        self._surge_at: int | None = None
        self._off_at: int | None = None
        self._reset_board()

    ###### Time ######

    def sleep_ms(self, duration_ms: int) -> None:
        for _ in range(duration_ms):
            self.now += 1
            if self.powered:
                self._tick()

    ###### Supply ######

    def current(self) -> float:
        if not self.powered or not self.present():
            return 0.0
        if self.faults.short_circuit or self._surge_at is not None and self.now >= self._surge_at:
            return 0.227
        if not self.booted:
            return 0.006 if self._chip_holds(jig_sim.IMAGE) else 0.003
        return 0.0018 if self.phase in ("off", "discharging") else 0.012

    def power_on(self, vsw_reference: float | None = None,
                 capture_debug: bool = False) -> list[tuple[int, float]]:
        assert vsw_reference is None, "the controller test times no STATUS pulse"
        self.events.append("power_on")
        self._reset_board()
        self.powered = True
        self.powered_at = self.now
        self.chip.power_cycle()
        self.capture_on = capture_debug
        self._debug.clear()
        for elapsed in range(100):
            if elapsed == 10:
                self.check_current()
            self.sleep_ms(1)
        return []

    def power_off(self) -> None:
        if self.powered:
            self._off_at = self.now
        self._surge_at = None
        super().power_off()
        self.held.clear()
        self.capture_on = False
        self.target = None
        self._reset_board()

    ###### Signals ######

    def read_voltage(self, signal: str) -> float:
        return self.mux.read(signal, self._controller_voltage(signal), self.faults.open_pins)

    def read_lines(self) -> int:
        word = 0
        for bit, pin in enumerate(_LINE_PINS):
            if self.bias and (pin in self.faults.open_pins or not self.present()):
                word |= 1 << bit
        return word

    def nfault_recovers(self) -> bool | None:
        assert self.powered, "GP15 driven while the board is off"
        # BTN1_RAW has 100 nF on it and at most the pull-up inside the microcontroller, or does not touch.
        return False

    def read_nfault(self) -> bool:
        return False

    def press_button(self, number: int) -> None:
        assert self.powered, "button pulled while the board is off"
        self.held.add(number)
        self.presses.append(number)
        if len(self.presses) == self.settings.surge_press:
            self._surge_at = self.now + self.settings.surge_after_ms

    def release_button(self, number: int) -> None:
        self.held.discard(number)

    def read_bus_lines(self) -> tuple[bool, bool]:
        if not self.powered:
            return False, False
        high = not self.booted or self.phase in ("booting", "on", "blanking")
        return high and not self.settings.sda_stuck_low, high

    def read_debug(self) -> bytes:
        received = bytes(self._debug)
        self._debug.clear()
        return received

    def open_i2c_target(self, address: int, memory: bytearray) -> bool:
        assert self.powered, "I2C pull-ups enabled while the board is off"
        if self.settings.no_i2c_target:
            return False
        self.target = (address, memory)
        if self.settings.surge_on_target:
            self._surge_at = self.now
        return True

    def close_i2c_target(self) -> None:
        self.target = None

    def capture_outputs(self) -> list[int]:
        raise AssertionError("outputs sampled on a controller board")

    def open_i2c(self) -> jig_sim.I2cBus:
        raise AssertionError("the jig became bus master against the controller board")

    ###### PRIVATE #######

    #### Board ####

    def _reset_board(self) -> None:
        self.booted = False
        self.phase = "off"
        self.phase_since = 0
        self.rail = 0.0
        self.sw_en = False
        self.state = WAKE
        self.state_since: int | None = None
        self.last_frame = 0
        self.press_state = CLOSED
        self.has_selection = False
        self.light_power = False
        self.light_since = 0
        self.next_sample = 0
        self.dark = False
        self.buttons = {1: _Button(), 2: _Button()}

    def _chip_holds(self, image: bytes) -> bool:
        return not self.chip.locked and bytes(self.chip.flash[:len(image)]) == image

    def _controller_voltage(self, signal: str) -> float:
        live = self.powered or self.faults.powered_externally
        vsw = self.settings.supply_v if live else 0.0
        vbus = vsw - _SHUNT_OHM * self.current()
        present = live and self.present()
        if signal in ("V_SW", "VBUS"):
            return vsw if signal == "V_SW" else vbus
        if signal == "3V3" and not present and self._off_at is not None \
                and self.now - self._off_at < self.settings.discharge_3v3_ms:
            return 3.3
        if not present:
            return 0.0
        if signal == "3V3":
            return 0.0 if self.faults.short_circuit else 3.3
        if signal == "VM":
            if self.settings.rail_stuck_on:
                return vbus
            return 0.0 if self.settings.rail_stuck_off else min(self.rail, vbus)
        if signal == "NSLEEP":
            if self.settings.sw_en_stuck is not None:
                return self.settings.sw_en_stuck
            return 3.3 if self.sw_en else 0.0
        if signal == "STATUS":
            if self.settings.status_stuck is not None:
                return self.settings.status_stuck
            return 3.3 if self._status_led() else 0.0
        if signal == "VCP_U4":
            return vbus - self.settings.ldo_drop_v
        if signal == "VINT_U3":
            return _LIGHT_PULSE_V if self.light_power and not self.settings.light_open else 0.0
        return 0.0

    def _status_led(self) -> bool:
        # No driver boards are connected, so at least five of the six never answer.
        return self.booted and self._wanted() and self.phase in ("on", "fault")

    def _wanted(self) -> bool:
        return self.state in (WAKE, DRAW, SHOW)

    #### Firmware ####

    def _tick(self) -> None:
        if not self.booted:
            if self.now - self.powered_at == _BOOT_MS and self.present() and self._chip_holds(
                    jig_sim.CONTROLLER_IMAGE):
                self._boot()
            return
        since_boot = self.now - self.powered_at - _BOOT_MS
        if self.settings.restarts and since_boot == 2000:
            self._log(f"\r\nF=2 J={self.jumpers} R=1")
        if self.settings.garbage and since_boot == 2000:
            self._log("#?!")
        self._step_button(1, not self.settings.button1_open)
        self._step_button(2, not self.settings.button2_open)
        self._step_power()
        self._step_light()
        self._step_display()

    def _boot(self) -> None:
        self.booted = True
        self._log(f"\r\nF=2 J={self.jumpers} R=1")
        self._log_state()

    def _log(self, line: str) -> None:
        if self.capture_on and not self.settings.no_debug:
            self._debug += (line + "\r\n").encode()

    def _count(self) -> int:
        return self.jumpers if 0 < self.jumpers <= 144 else 144

    def _log_state(self) -> None:
        self._log(f"S={self.state} N={self._count()}")

    def _enter(self, state: int) -> None:
        self.state = state
        self.state_since = None
        self._log_state()

    def _draw(self) -> None:
        self.has_selection = True
        self._enter(DRAW)

    def _picks(self) -> list[int]:
        if self._count() < 10:
            return list(range(self._count()))
        return [pick % self._count() for pick in _PICKS] if self._count() == 144 else list(range(10))

    def _step_button(self, number: int, touching: bool) -> None:
        button = self.buttons[number]
        raw = number in self.held and touching
        if raw != button.raw:
            button.raw, button.raw_since = raw, self.now
        acts = number == 1 or self.settings.button2_acts
        if button.raw != button.pressed and self.now - button.raw_since >= _DEBOUNCE_MS:
            button.pressed = button.raw
            self._log(f"B={number} P={int(button.pressed)}")
            if button.pressed:
                button.pressed_since, button.long_reported = button.raw_since, False
                if acts:
                    self._press()
            elif not button.long_reported and acts:
                self._short_press()
        elif (button.pressed and button.raw and not button.long_reported
              and self.now - button.pressed_since >= _LONG_PRESS_MS):
            button.long_reported = True
            if acts and self.press_state not in (CLOSED, DRAW):
                self._draw()

    def _press(self) -> None:
        self.press_state = self.state
        if self.state == CLOSED:
            self._enter(WAKE)

    def _short_press(self) -> None:
        if self.press_state in (CLOSED, DRAW) or self.state != self.press_state:
            return
        if self.state in (WAKE, SHOW):
            self._enter(IDLE)
        elif self.state == IDLE:
            if self.has_selection:
                self._enter(SHOW)
            else:
                self._draw()

    def _phase(self, phase: str) -> None:
        self.phase, self.phase_since = phase, self.now

    def _step_power(self) -> None:
        wanted = self._wanted()
        elapsed = self.now - self.phase_since
        if self.phase == "off" and wanted:
            self.sw_en = True
            self._phase("rising")
        elif self.phase == "rising":
            # Behind the 22 ohm of the jig the rail stays below 4.5 V, so the firmware waits the whole time.
            if not wanted:
                self._switch_off()
            elif elapsed >= _RAIL_UP_TIMEOUT_MS:
                if self.settings.rail_stuck_off:
                    self.sw_en = False
                    self._phase("fault")
                else:
                    self._phase("booting")
        elif self.phase == "booting":
            if not wanted:
                self._switch_off()
            elif elapsed >= _BOOT_TIMEOUT_MS:
                self._phase("on")
            elif elapsed % _BOOT_POLL_MS == 0:
                self._write_frame([0] * 144)
        elif self.phase == "on" and not wanted:
            self._write_frame([0] * 144)
            self._phase("blanking")
        elif self.phase == "blanking" and elapsed >= _BLANK_MS:
            self._switch_off()
        elif self.phase == "fault" and not wanted:
            self._phase("discharging")
        elif self.phase == "discharging" and self.rail <= 0.3:
            self._phase("off")
        if self.sw_en and not self.settings.rail_stuck_off:
            self.rail = min(self.rail + _RAIL_RISE_V_PER_MS, self.settings.supply_v)
        else:
            self.rail = max(self.rail - _RAIL_FALL_V_PER_MS, 0.0)

    def _switch_off(self) -> None:
        self.sw_en = False
        self._phase("discharging")

    def _step_light(self) -> None:
        if self.state not in (CLOSED, IDLE) or self.phase != "off":
            self.light_power = False
            self.next_sample = self.now
        elif not self.light_power:
            if self.now >= self.next_sample:
                self.light_power, self.light_since = True, self.now
                self.next_sample = self.now + _LIGHT_INTERVAL_MS[self.state]
        elif self.now - self.light_since >= _LIGHT_SETTLE_MS:
            self.light_power = False
            reading = self.settings.light_reading
            if reading is None:
                reading = round(_LIGHT_PULSE_V / 3.3 * 1023)
            if reading >= _DARK_READING:
                self.dark = True
            elif reading <= _LIGHT_READING:
                self.dark = False
            self._log(f"L={reading} D={int(self.dark)}")

    def _step_display(self) -> None:
        if not self._wanted() or self.phase not in ("on", "fault"):
            return
        first = self.state_since is None
        if self.state_since is None:
            self.state_since = self.now
        elapsed = self.now - self.state_since
        if self.state == WAKE and elapsed >= _WAKE_TIMEOUT_MS or self.state == SHOW and elapsed >= _SHOW_TIMEOUT_MS:
            self._enter(IDLE)
        elif self.state == DRAW and elapsed >= _DRAW_MS:
            self._enter(SHOW)
        elif first or self.now - self.last_frame >= (_SHOW_REFRESH_MS if self.state == SHOW else _FRAME_MS):
            self.last_frame = self.now
            if self.phase == "on":
                self._write_frame(self._render(elapsed))

    def _render(self, elapsed: int) -> list[int]:
        frame = [0] * 144
        count = self._count()
        if self.state == WAKE:
            head = elapsed // 30 % count
            for index, brightness in enumerate((220, 130, 75, 42, 22, 10)[:count]):
                frame[(head - index) % count] = brightness
        elif self.state == DRAW and elapsed < _SHUFFLE_MS:
            for index in range(len(self._picks())):
                frame[(elapsed // 90 * 10 + index * 13) % count] = _SHUFFLE_BRIGHTNESS
        else:
            for index, slot in enumerate(self._picks()):
                if self.state == SHOW or elapsed >= _SHUFFLE_MS + index * _REVEAL_STEP_MS:
                    frame[slot] = _SHOW_BRIGHTNESS
        return frame

    def _write_frame(self, frame: list[int]) -> None:
        if self.target is None or self.settings.sda_stuck_low:
            return
        address, memory = self.target
        board = address - 0x20
        if not 0 <= board < 6 or address == self.settings.silent_address:
            return
        memory[:_SLOTS_PER_DRIVER] = bytes(frame[board * _SLOTS_PER_DRIVER:(board + 1) * _SLOTS_PER_DRIVER])
        if address == self.settings.bad_frame:
            memory[5] = 77
