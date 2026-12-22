"""The idle loop: start button, WiFi upkeep and the report server."""

import gc

from jig_firmware import hardware, limits, network_link, report as report_module, suite, web_server


class Button:
    """Debounces the start button: one press per push, the button must be released before the next."""

    def __init__(self, jig) -> None:
        self._jig = jig
        self._pressed = False
        self._changed_at = None

    def was_pressed(self) -> bool:
        """True once when a press has been stable for the debounce time."""
        level = self._jig.start_pressed()
        if level == self._pressed:
            self._changed_at = None
            return False
        now = self._jig.ticks_ms()
        if self._changed_at is None:
            self._changed_at = now
        if self._jig.ticks_diff(now, self._changed_at) < limits.DEBOUNCE_MS:
            return False
        self._pressed = level
        self._changed_at = None
        return level


class App:
    """State of the running jig: the last report and the number of runs."""

    def __init__(self, jig) -> None:
        self.jig = jig
        """The hardware."""
        self.report = report_module.Report()
        """Report of the latest run."""
        self.run_count = 0
        """Runs since power-up."""
        self.button = Button(jig)
        """The start button."""
        self.link = network_link.NetworkLink(jig)
        """The WiFi connection."""
        self.server = web_server.WebServer(jig, self.report_text)
        """The report server."""
        self._uptime_ms = 0
        self._last_ticks = jig.ticks_ms()

    def report_text(self) -> str:
        """Text of the latest report."""
        return self.report.text()

    def step(self) -> None:
        """One pass of the idle loop."""
        self._update_uptime()
        if self.button.was_pressed():
            self.run_test()
        try:
            self.link.poll()
            if self.link.is_active():
                self.server.start()
                self.server.poll()
        except OSError as error:
            print("network error:", error)

    def run_test(self) -> None:
        """Run the whole suite; a new report replaces the old one."""
        self._update_uptime()
        self.run_count += 1
        self.report = report_module.Report()
        self.report.begin(self.run_count, self._uptime_ms)
        gc.collect()
        suite.run(self.jig, self.report)

    ###### PRIVATE #######

    def _update_uptime(self) -> None:
        # Accumulated in steps because the tick counter wraps.
        now = self.jig.ticks_ms()
        self._uptime_ms += self.jig.ticks_diff(now, self._last_ticks)
        self._last_ticks = now


def run() -> None:
    """Make the pins safe, blink the LEDs and serve forever."""
    jig = hardware.JigHardware()
    try:
        jig.set_leds(True, True)
        jig.sleep_ms(limits.BLINK_MS)
        jig.set_leds(False, False)
        app = App(jig)
        while True:
            app.step()
            jig.sleep_ms(limits.IDLE_PERIOD_MS)
    finally:
        jig.power_off()
