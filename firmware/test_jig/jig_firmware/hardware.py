"""
The only module that touches the pins, ADC, UART, I2C, PIO and DMA of the Pico.

Safety rule: while the board under test is unpowered, no jig pin may feed current into it. UPDI TX/RX, PF3, PF4,
SDA, SCL, BIAS and NFAULT are inputs without pulls whenever PWR_EN is low; ``machine.UART`` drives TX high,
``machine.I2C`` and ``machine.I2CTarget`` enable pull-ups and the debug capture pulls PF4 up, so these are attached
only while the board is powered and released before it is switched off. PF4, SDA, SCL and NFAULT are never driven
high by a push-pull output. PF3 (GP2) is an output of the driver board and is driven, push-pull high or low, only by
``set_charger``, which works only on a powered board that was marked as a controller board since it was switched on;
there it is the charger sense input. Identification only switches the pull-up of GP2 on, with the microcontroller held
in reset. The input buffers of the pins that lead to the board are switched off as well while it is unpowered: with
erratum E9 of the RP2350 A2 an enabled input at a middle voltage leaks current out of the pin, which could keep the
3.3 V rail of the board from discharging. E9 is also why "no charger" drives GP2 low instead of releasing it: the
leakage could hold a released input at about 2 V against the 100 kohm of the board.
"""

import array
import time

import machine
import rp2

from jig_firmware import checks, limits, pins

_RELEASED_WHEN_OFF = (pins.UPDI_TX, pins.UPDI_RX, pins.PF3, pins.PF4, pins.SDA, pins.SCL, pins.BIAS, pins.NFAULT)
_INPUTS_OFF_WHEN_OFF = _RELEASED_WHEN_OFF
# RP2350 registers (pads_bank0.h, addressmap.h of the Pico SDK): writing a bit to the clear alias clears it.
_PADS_CLEAR_GPIO0 = 0x40038000 + 0x3000 + 0x04
_PAD_REGISTER_BYTES = 4
_PAD_INPUT_ENABLE = 0x40
# I2C0 registers (i2c.h, addressmap.h of the Pico SDK; DW_apb_i2c). Measured: writeto of the SDK misses a NACK of the
# last byte and leaves TX_ABRT set, which breaks the next transfers, and counts the byte queued after an earlier NACK.
_I2C0_BASE = 0x40090000
_I2C_RAW_INTR_STAT = _I2C0_BASE + 0x34
_I2C_CLR_TX_ABRT = _I2C0_BASE + 0x54
_I2C_TX_ABRT_SOURCE = _I2C0_BASE + 0x80
_I2C_INTR_TX_ABRT = 0x40
_I2C_ABRT_TXDATA_NOACK = 0x08
_I2C_TX_FLUSH_COUNT_SHIFT = 23
# Applied after the shift: mem32 returns a negative number when bit 31 is set.
_I2C_TX_FLUSH_COUNT_MASK = 0x1FF
_U16_FULL_SCALE = 65535
_SAMPLES_PER_WORD = 2
_DMA_SIZE_WORD = 2
_STATE_MACHINES = 12
_STATE_MACHINES_PER_PIO = 4
_DREQ_RX_OFFSET = 4
# 100 nF on the charger sense input through 1 kohm is 0.1 ms.
_CHARGER_DISCHARGE_MS = 1


@rp2.asm_pio(in_shiftdir=rp2.PIO.SHIFT_RIGHT, autopush=True, push_thresh=32)
def _sample_program():
    """One instruction per sample: shift in GP2 to GP17."""
    in_(pins, 16)


@rp2.asm_pio(in_shiftdir=rp2.PIO.SHIFT_RIGHT, autopush=True, push_thresh=8)
def _serial_receive_program():
    """8N1 receiver at 8 cycles per bit: each data bit is sampled in its middle; one word per character."""
    wait(0, pin, 0)
    set(x, 7)               [10]
    label("bitloop")
    in_(pins, 1)
    jmp(x_dec, "bitloop")   [6]


class JigHardware:
    """The jig, with the board under test switched off until ``power_on``."""

    def __init__(self) -> None:
        self._serial = None
        self._powered = False
        self._channel = None
        self._state_machine = None
        self._state_machine_id = 0
        self._dma = None
        self._watchdog = None
        self._target = None
        self._debug_active = False
        self._debug_read = 0
        self._controller = False
        self._charger_driven = False
        self.power_off()
        self._select_pins = [machine.Pin(number, machine.Pin.OUT, value=0) for number in pins.MUX_SELECT]
        self._input_pins = [machine.Pin(number, machine.Pin.IN, pull=None)
                            for number in range(pins.MONITOR_FIRST, pins.MONITOR_FIRST + len(pins.LINE_NAMES))]
        self._start = machine.Pin(pins.START, machine.Pin.IN, machine.Pin.PULL_UP)
        self._led_pass = machine.Pin(pins.LED_PASS, machine.Pin.OUT, value=0)
        self._led_fail = machine.Pin(pins.LED_FAIL, machine.Pin.OUT, value=0)
        # machine.ADC disables the digital input of the pin (RP2350 erratum E9).
        self._adc_a = machine.ADC(machine.Pin(pins.ADC_MUX_A))
        self._adc_b = machine.ADC(machine.Pin(pins.ADC_MUX_B))
        self._adc_vbus = machine.ADC(machine.Pin(pins.ADC_VBUS))
        self._samples = array.array("H", bytearray(2 * limits.SAMPLE_COUNT))
        self._debug_words = array.array("I", bytearray(4 * limits.DEBUG_BUFFER_CHARS))

    ###### Time ######

    def sleep_ms(self, duration_ms: int) -> None:
        """Wait."""
        time.sleep_ms(duration_ms)
        self.feed_watchdog()

    def ticks_ms(self) -> int:
        """Millisecond counter that wraps; compare with ``ticks_diff``."""
        return time.ticks_ms()

    def ticks_diff(self, later: int, earlier: int) -> int:
        """Milliseconds from ``earlier`` to ``later``."""
        return time.ticks_diff(later, earlier)

    ###### Watchdog and reset ######

    def start_watchdog(self) -> None:
        """Start the watchdog, which resets the Pico unless it is fed in time."""
        try:
            self._watchdog = machine.WDT(timeout=limits.WATCHDOG_MS)
        except ValueError:
            self._watchdog = machine.WDT(timeout=limits.WATCHDOG_FALLBACK_MS)

    def feed_watchdog(self) -> None:
        """Feed the watchdog; does nothing before ``start_watchdog``."""
        if self._watchdog is not None:
            self._watchdog.feed()

    def restart(self) -> None:
        """Switch the board off and reset the Pico."""
        self.power_off()
        machine.reset()

    def restarted_by_reset(self) -> bool:
        """False when the Pico was started by applying power."""
        return machine.reset_cause() != machine.PWRON_RESET

    ###### Analog ######

    def read_voltage(self, signal: str) -> float:
        """Voltage of a signal of the board under test, corrected by its divider ratio."""
        if signal == pins.VBUS_SIGNAL:
            return self._read_adc(self._adc_vbus) / pins.VBUS_RATIO
        if signal in pins.MUX_A_SIGNALS:
            channel = pins.MUX_A_SIGNALS.index(signal)
            self._select(channel)
            return self._read_adc(self._adc_a) / pins.MUX_A_RATIOS[channel]
        channel = pins.MUX_B_SIGNALS.index(signal)
        self._select(channel)
        return self._read_adc(self._adc_b) / pins.MUX_B_RATIOS[channel]

    def supply_current(self) -> float:
        """Current into the board under test in amperes."""
        return (self.read_voltage("V_SW") - self.read_voltage(pins.VBUS_SIGNAL)) / pins.SHUNT_OHM

    def check_current(self) -> None:
        """Switch off and raise ``checks.OverCurrentError`` if the board draws too much."""
        if not self._powered:
            return
        current = self.supply_current()
        if current > limits.OVERCURRENT_A:
            self.power_off()
            raise checks.OverCurrentError(current)

    ###### Power ######

    def power_on(self, vsw_reference: float | None = None,
                 capture_debug: bool = False) -> list[tuple[int, float]]:
        """
        Switch the board on and watch the current for the guard time. With ``vsw_reference`` (the STATUS channel must
        already be selected) the guard compares VBUS with that voltage and returns (ms, STATUS volts) samples. With
        ``capture_debug`` the serial output of the board is received from before the guard time on.
        """
        self._select(pins.MUX_A_SIGNALS.index("STATUS" if vsw_reference is not None else "V_SW"))
        trace: list[tuple[int, float]] = []
        started = self.ticks_ms()
        self._power_enable.value(1)
        self._powered = True
        try:
            for number in _INPUTS_OFF_WHEN_OFF:
                _release(number)
            if capture_debug:
                self._start_debug()
            elapsed = 0
            while elapsed < limits.POWER_GUARD_MS:
                vsw = vsw_reference if vsw_reference is not None else self.read_voltage("V_SW")
                current = (vsw - self.read_voltage(pins.VBUS_SIGNAL)) / pins.SHUNT_OHM
                if elapsed >= limits.INRUSH_BLANKING_MS and current > limits.OVERCURRENT_A:
                    raise checks.OverCurrentError(current)
                if vsw_reference is not None:
                    trace.append((elapsed, self.read_voltage("STATUS")))
                self.sleep_ms(limits.POWER_GUARD_PERIOD_MS)
                elapsed = self.ticks_diff(self.ticks_ms(), started)
        except BaseException:
            self.power_off()
            raise
        return trace

    def power_off(self) -> None:
        """Release every pin that could feed the board, then switch it off."""
        try:
            if self._charger_driven:
                # Empties the capacitor of the input, so that it is not released at a high level.
                machine.Pin(pins.CHARGER, machine.Pin.OUT, value=0)
                time.sleep_ms(_CHARGER_DISCHARGE_MS)
        finally:
            self._release_and_switch_off()

    ###### Signals of the powered board ######

    def open_updi_serial(self):
        """UART0 on the UPDI line."""
        self._require_power()
        self._serial = machine.UART(
            0, baudrate=limits.UPDI_BAUD, bits=8, parity=0, stop=2, tx=machine.Pin(pins.UPDI_TX),
            rx=machine.Pin(pins.UPDI_RX), timeout=limits.UPDI_TIMEOUT_MS, rxbuf=limits.UPDI_RX_BUFFER)
        return self._serial

    def close_updi_serial(self) -> None:
        """Release the UPDI pins and stop the UART."""
        _release(pins.UPDI_TX)
        _release(pins.UPDI_RX)
        if self._serial is not None:
            serial, self._serial = self._serial, None
            serial.deinit()

    def open_i2c(self):
        """I2C0 to the board under test."""
        self._require_power()
        return _I2cBus(machine.I2C(0, sda=machine.Pin(pins.SDA), scl=machine.Pin(pins.SCL), freq=limits.I2C_HZ,
                                   timeout=limits.I2C_TIMEOUT_US))

    def close_i2c(self) -> None:
        """Release SDA and SCL."""
        _release(pins.SDA)
        _release(pins.SCL)

    def set_bias(self, high: bool) -> None:
        """Drive the far end of the output resistors."""
        self._require_power()
        machine.Pin(pins.BIAS, machine.Pin.OUT, value=1 if high else 0)

    def release_bias(self) -> None:
        """Stop driving BIAS."""
        _release(pins.BIAS)

    def pull_nfault_low(self) -> None:
        """Pull nFAULT low (open drain, never driven high)."""
        self._require_power()
        nfault = machine.Pin(pins.NFAULT)
        nfault.init(machine.Pin.OPEN_DRAIN, value=1)
        nfault.value(0)

    def release_nfault(self) -> None:
        """Stop pulling nFAULT."""
        _release(pins.NFAULT)

    def read_nfault(self) -> bool:
        """Level of nFAULT."""
        return bool(machine.Pin(pins.NFAULT).value())

    def read_lines(self) -> int:
        """GP6 to GP13 as bits 0 to 7, in the order of ``pins.LINE_NAMES``."""
        levels = 0
        for bit, pin in enumerate(self._input_pins):
            if pin.value():
                levels |= 1 << bit
        return levels

    def nfault_recovers(self) -> bool | None:
        """
        Pull GP15 low, release it and read it ``NFAULT_RECOVERY_US`` later with the interrupts off. None when no try
        was read in time.
        """
        self._require_power()
        for _ in range(limits.NFAULT_RECOVERY_TRIES):
            self.pull_nfault_low()
            self.sleep_ms(limits.NFAULT_DISCHARGE_MS)
            state = machine.disable_irq()
            try:
                nfault = machine.Pin(pins.NFAULT, machine.Pin.IN, pull=None)
                released = time.ticks_us()
                time.sleep_us(limits.NFAULT_RECOVERY_US)
                level = bool(nfault.value())
                elapsed = time.ticks_diff(time.ticks_us(), released)
            finally:
                machine.enable_irq(state)
            if elapsed <= limits.NFAULT_RECOVERY_MAX_US:
                return level
        return None

    def button_input_rise(self) -> "tuple[bool, bool] | None":
        """
        Pull GP15 low through 1 kohm, release it into the Pico's pull-up and read it early and late. The pull-up is
        off again on return.
        """
        self._require_power()
        return self._input_rise(pins.NFAULT, True)

    def charger_input_rise(self) -> "tuple[bool, bool] | None":
        """
        Switch on the Pico's pull-up of GP2 and read it early and late. GP2 is never driven here: on a driver board it
        is an output of the board. The pull-up is off again on return.
        """
        self._require_power()
        return self._input_rise(pins.PF3, False)

    def press_button(self) -> None:
        """Pull the button of the controller board low (open drain, never driven high)."""
        self._require_power()
        button = machine.Pin(pins.BUTTON)
        button.init(machine.Pin.OPEN_DRAIN, value=1)
        button.value(0)

    def release_button(self) -> None:
        """Stop pulling the button."""
        _release(pins.BUTTON)

    def mark_controller(self) -> None:
        """Record that the powered board is a controller board, until ``power_off``. Allows ``set_charger``."""
        self._require_power()
        self._controller = True

    def set_charger(self, present: bool) -> None:
        """
        Drive the charger sense input of a marked controller board: high for a charger, low (not released, see the
        module comment) for none. Raises on a board that is not marked. With the board off, False does nothing, since
        ``power_off`` has released the pin, and True raises.
        """
        if not self._powered and not present:
            return
        self._require_power()
        if not self._controller:
            raise RuntimeError("the board is not identified as a controller; GP2 must not be driven")
        self._charger_driven = True
        machine.Pin(pins.CHARGER, machine.Pin.OUT, value=1 if present else 0)

    def read_bus_lines(self) -> tuple[bool, bool]:
        """Levels of SDA and SCL, read as plain inputs."""
        return bool(machine.Pin(pins.SDA).value()), bool(machine.Pin(pins.SCL).value())

    def open_i2c_target(self, address: int, memory: bytearray) -> bool:
        """
        Answer at ``address`` with ``memory`` as the registers, so that the board under test can write to them.
        False when this MicroPython has no ``machine.I2CTarget``.
        """
        self._require_power()
        target = getattr(machine, "I2CTarget", None)
        if target is None:
            return False
        self.close_i2c_target()
        self._target = target(0, addr=address, mem=memory, scl=machine.Pin(pins.SCL), sda=machine.Pin(pins.SDA))
        return True

    def close_i2c_target(self) -> None:
        """Stop answering and release SDA and SCL."""
        if self._target is None:
            return
        target, self._target = self._target, None
        try:
            target.deinit()
        finally:
            self.close_i2c()

    def read_debug(self) -> bytes:
        """Characters received on the debug line since the last call."""
        if not self._debug_active:
            return b""
        received = len(self._debug_words) - self._dma.count
        characters = bytes(self._debug_words[index] >> 24 for index in range(self._debug_read, received))
        self._debug_read = received
        return characters

    def capture_outputs(self):
        """Sample GP2 to GP17 at the sample rate; returns the sample buffer, overwritten by the next capture."""
        if self._debug_active:
            raise RuntimeError("the state machine is receiving the debug output")
        if self._state_machine is None:
            self._claim_sampler()
        state_machine, dma = self._state_machine, self._dma
        # Initialising again restarts the state machine and empties its FIFO.
        state_machine.init(_sample_program, freq=limits.SAMPLE_HZ, in_base=machine.Pin(pins.PF3))
        control = dma.pack_ctrl(size=_DMA_SIZE_WORD, inc_read=False, inc_write=True, treq_sel=self._receive_request())
        dma.config(read=state_machine, write=self._samples, count=limits.SAMPLE_COUNT // _SAMPLES_PER_WORD,
                   ctrl=control, trigger=True)
        try:
            state_machine.active(1)
            started = self.ticks_ms()
            while dma.active():
                if self.ticks_diff(self.ticks_ms(), started) > limits.CAPTURE_TIMEOUT_MS:
                    raise RuntimeError("output capture timed out")
                self.sleep_ms(1)
        finally:
            state_machine.active(0)
            dma.active(0)
        return self._samples

    ###### User interface ######

    def set_leds(self, pass_on: bool, fail_on: bool) -> None:
        """Switch the green and the red LED."""
        self._led_pass.value(1 if pass_on else 0)
        self._led_fail.value(1 if fail_on else 0)

    def start_pressed(self) -> bool:
        """Raw level of the start button."""
        return not self._start.value()

    ###### PRIVATE #######

    def _release_and_switch_off(self) -> None:
        self._charger_driven = False
        self._controller = False
        try:
            for number in _RELEASED_WHEN_OFF:
                _release(number)
            self.close_i2c_target()
            self.close_updi_serial()
            self._stop_debug()
        finally:
            self._power_enable = machine.Pin(pins.PWR_EN, machine.Pin.OUT, value=0)
            self._powered = False
            for number in _INPUTS_OFF_WHEN_OFF:
                _disable_input(number)

    def _input_rise(self, number: int, discharge: bool) -> "tuple[bool, bool] | None":
        """
        Levels of a pin ``IDENTIFY_RISE_EARLY_US`` and ``IDENTIFY_RISE_LATE_MS`` after its pull-up was switched on,
        the first with the interrupts off; None when it was never read in time. With ``discharge`` the pin is pulled
        low (open drain) before, else the board is given time to discharge it.
        """
        try:
            for _ in range(limits.IDENTIFY_RISE_TRIES):
                if discharge:
                    machine.Pin(number, machine.Pin.OPEN_DRAIN, value=1).value(0)
                    self.sleep_ms(limits.IDENTIFY_BUTTON_DISCHARGE_MS)
                else:
                    _release(number)
                    self.sleep_ms(limits.IDENTIFY_CHARGER_SETTLE_MS)
                state = machine.disable_irq()
                try:
                    line = machine.Pin(number, machine.Pin.IN, machine.Pin.PULL_UP)
                    switched_on = time.ticks_us()
                    time.sleep_us(limits.IDENTIFY_RISE_EARLY_US)
                    early = bool(line.value())
                    elapsed = time.ticks_diff(time.ticks_us(), switched_on)
                finally:
                    machine.enable_irq(state)
                if elapsed <= limits.IDENTIFY_RISE_EARLY_MAX_US:
                    self.sleep_ms(limits.IDENTIFY_RISE_LATE_MS)
                    return early, bool(line.value())
            return None
        finally:
            _release(number)

    def _require_power(self) -> None:
        if not self._powered:
            raise RuntimeError("the board is off; its pins must not be driven")

    def _select(self, channel: int) -> None:
        if channel == self._channel:
            return
        for bit, pin in enumerate(self._select_pins):
            pin.value(channel >> bit & 1)
        self._channel = channel
        self.sleep_ms(limits.MUX_SETTLE_MS)

    def _read_adc(self, adc) -> float:
        total = 0
        for _ in range(limits.ADC_AVERAGES):
            total += adc.read_u16()
        return total / limits.ADC_AVERAGES / _U16_FULL_SCALE * limits.ADC_FULL_SCALE_V

    def _receive_request(self) -> int:
        """DMA data request of the receive FIFO of the claimed state machine."""
        return (self._state_machine_id // _STATE_MACHINES_PER_PIO << 3) \
            + self._state_machine_id % _STATE_MACHINES_PER_PIO + _DREQ_RX_OFFSET

    def _start_debug(self) -> None:
        # The pull-up makes an undriven line read idle. It is removed before the board is switched off.
        line = machine.Pin(pins.DEBUG_RX, machine.Pin.IN, machine.Pin.PULL_UP)
        if self._state_machine is None:
            self._claim_sampler()
        state_machine, dma = self._state_machine, self._dma
        state_machine.init(_serial_receive_program, freq=8 * limits.DEBUG_BAUD, in_base=line)
        control = dma.pack_ctrl(size=_DMA_SIZE_WORD, inc_read=False, inc_write=True, treq_sel=self._receive_request())
        dma.config(read=state_machine, write=self._debug_words, count=len(self._debug_words), ctrl=control,
                   trigger=True)
        self._debug_read = 0
        self._debug_active = True
        state_machine.active(1)

    def _stop_debug(self) -> None:
        if not self._debug_active:
            return
        self._debug_active = False
        self._state_machine.active(0)
        self._dma.active(0)

    def _claim_sampler(self) -> None:
        # The WiFi chip driver (cyw43) also uses a PIO state machine; which one it takes depends on the Pico SDK
        # version of the MicroPython build. MicroPython refuses a state machine claimed elsewhere with ValueError, so
        # the first one it grants is used. The cyw43 code of SDK 1.5 claims an unused state machine and therefore
        # skips ours if it starts later; the SDK used by MicroPython 1.25 was not available to check.
        for index in range(_STATE_MACHINES):
            try:
                self._state_machine = rp2.StateMachine(index)
            except ValueError:
                continue
            self._state_machine_id = index
            self._dma = rp2.DMA()
            return
        raise RuntimeError("no free PIO state machine")


class _I2cBus:
    """``machine.I2C`` of I2C0; ``writeto`` returns the number of acknowledged bytes and no abort stays pending."""

    def __init__(self, bus) -> None:
        self._bus = bus

    def readfrom(self, address: int, count: int) -> bytes:
        """Read ``count`` bytes."""
        try:
            return self._bus.readfrom(address, count)
        finally:
            _clear_i2c_abort()

    def writeto(self, address: int, data: bytes) -> int:
        """Write ``data``; returns the number of acknowledged bytes."""
        try:
            count = self._bus.writeto(address, data)
            source = machine.mem32[_I2C_TX_ABRT_SOURCE]
            if count < len(data):
                # A NACK seen one byte late: the SDK also counted the bytes that were flushed.
                return max(count - (source >> _I2C_TX_FLUSH_COUNT_SHIFT & _I2C_TX_FLUSH_COUNT_MASK), 0)
            if _i2c_abort_pending() and source & _I2C_ABRT_TXDATA_NOACK:
                return len(data) - 1
            return count
        finally:
            _clear_i2c_abort()

    def readfrom_mem(self, address: int, register: int, count: int) -> bytes:
        """Read ``count`` bytes starting at ``register``."""
        try:
            return self._bus.readfrom_mem(address, register, count)
        finally:
            _clear_i2c_abort()


def _i2c_abort_pending() -> bool:
    return bool(machine.mem32[_I2C_RAW_INTR_STAT] & _I2C_INTR_TX_ABRT)


def _clear_i2c_abort() -> None:
    """Clear a pending TX_ABRT of I2C0 and its reason."""
    if _i2c_abort_pending():
        _ = machine.mem32[_I2C_CLR_TX_ABRT]  # reading the register clears them


def _release(number: int) -> None:
    """Make a pin an input without pulls, which also takes it away from a peripheral and enables its input buffer."""
    machine.Pin(number, machine.Pin.IN, pull=None)


def _disable_input(number: int) -> None:
    """Switch the input buffer of a released pin off. Configuring the pin again switches it on."""
    machine.mem32[_PADS_CLEAR_GPIO0 + _PAD_REGISTER_BYTES * number] = _PAD_INPUT_ENABLE
