"""
The only module that touches the pins, ADC, UART, I2C, PIO and DMA of the Pico.

Safety rule: while the driver board is unpowered, no jig pin may feed current into it. UPDI TX/RX, SDA, SCL, BIAS
and NFAULT are inputs without pulls whenever PWR_EN is low; ``machine.UART`` drives TX high and ``machine.I2C``
enables pull-ups, so these peripherals are attached only while the board is powered and released before it is
switched off. The input buffers of the pins that lead to the board are switched off as well while it is unpowered: with
erratum E9 of the RP2350 A2 an enabled input at a middle voltage leaks current out of the pin, which could keep the
3.3 V rail of the board from discharging.
"""

import array
import time

import machine
import rp2

from jig_firmware import checks, limits, pins

_RELEASED_WHEN_OFF = (pins.UPDI_TX, pins.UPDI_RX, pins.SDA, pins.SCL, pins.BIAS, pins.NFAULT)
_INPUTS_OFF_WHEN_OFF = _RELEASED_WHEN_OFF + (pins.PF3, pins.PF4)
# RP2350 registers (pads_bank0.h, addressmap.h of the Pico SDK): writing a bit to the clear alias clears it.
_PADS_CLEAR_GPIO0 = 0x40038000 + 0x3000 + 0x04
_PAD_REGISTER_BYTES = 4
_PAD_INPUT_ENABLE = 0x40
_U16_FULL_SCALE = 65535
_SAMPLES_PER_WORD = 2
_DMA_SIZE_WORD = 2
_STATE_MACHINES = 12
_STATE_MACHINES_PER_PIO = 4
_DREQ_RX_OFFSET = 4


@rp2.asm_pio(in_shiftdir=rp2.PIO.SHIFT_RIGHT, autopush=True, push_thresh=32)
def _sample_program():
    """One instruction per sample: shift in GP2 to GP17."""
    in_(pins, 16)


class JigHardware:
    """The jig, with the driver board switched off until ``power_on``."""

    def __init__(self) -> None:
        self._serial = None
        self._powered = False
        self._channel = None
        self._state_machine = None
        self._state_machine_id = 0
        self._dma = None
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

    ###### Time ######

    def sleep_ms(self, duration_ms: int) -> None:
        """Wait."""
        time.sleep_ms(duration_ms)

    def ticks_ms(self) -> int:
        """Millisecond counter that wraps; compare with ``ticks_diff``."""
        return time.ticks_ms()

    def ticks_diff(self, later: int, earlier: int) -> int:
        """Milliseconds from ``earlier`` to ``later``."""
        return time.ticks_diff(later, earlier)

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

    def power_on(self, vsw_reference: float | None = None) -> list[tuple[int, float]]:
        """
        Switch the board on and watch the current for the guard time. With ``vsw_reference`` (the STATUS channel must
        already be selected) the guard compares VBUS with that voltage and returns (ms, STATUS volts) samples.
        """
        self._select(pins.MUX_A_SIGNALS.index("STATUS" if vsw_reference is not None else "V_SW"))
        trace: list[tuple[int, float]] = []
        started = self.ticks_ms()
        self._power_enable.value(1)
        self._powered = True
        try:
            for number in _INPUTS_OFF_WHEN_OFF:
                _release(number)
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
            for number in _RELEASED_WHEN_OFF:
                _release(number)
            self.close_updi_serial()
        finally:
            self._power_enable = machine.Pin(pins.PWR_EN, machine.Pin.OUT, value=0)
            self._powered = False
            for number in _INPUTS_OFF_WHEN_OFF:
                _disable_input(number)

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
        return machine.I2C(0, sda=machine.Pin(pins.SDA), scl=machine.Pin(pins.SCL), freq=limits.I2C_HZ,
                           timeout=limits.I2C_TIMEOUT_US)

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

    def capture_outputs(self):
        """Sample GP2 to GP17 at the sample rate; returns the sample buffer, overwritten by the next capture."""
        if self._state_machine is None:
            self._claim_sampler()
        state_machine, dma = self._state_machine, self._dma
        # Initialising again restarts the state machine and empties its FIFO.
        state_machine.init(_sample_program, freq=limits.SAMPLE_HZ, in_base=machine.Pin(pins.PF3))
        treq = (self._state_machine_id // _STATE_MACHINES_PER_PIO << 3) \
            + self._state_machine_id % _STATE_MACHINES_PER_PIO + _DREQ_RX_OFFSET
        control = dma.pack_ctrl(size=_DMA_SIZE_WORD, inc_read=False, inc_write=True, treq_sel=treq)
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


def _release(number: int) -> None:
    """Make a pin an input without pulls, which also takes it away from a peripheral and enables its input buffer."""
    machine.Pin(number, machine.Pin.IN, pull=None)


def _disable_input(number: int) -> None:
    """Switch the input buffer of a released pin off. Configuring the pin again switches it on."""
    machine.mem32[_PADS_CLEAR_GPIO0 + _PAD_REGISTER_BYTES * number] = _PAD_INPUT_ENABLE
