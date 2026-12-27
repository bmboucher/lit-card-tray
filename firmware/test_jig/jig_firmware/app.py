"""
The idle loop and the state of the jig: the selected board, the queued or running run, its report, the history and the
log, WiFi upkeep, the HTTP server and the confirmation of an updated program. Reports, history and log are in RAM only.
"""

import binascii
import gc
import os
import sys

from jig_firmware import (api, auth, boards, event_log, hardware, image, limits, network_link, report as report_module,
                          storage, suite, update, version, web_server)

_BLINKS = {boards.DRIVER: 1, boards.CONTROLLER: 2}
_BLINKS_NO_SELECTION = 3
_BOOT_ID_BYTES = 4
_PROGRAMMING_ACTIONS = ("both", "program")
_DEFAULT_ACTION = "both"

TYPE_CHECKING = False
if TYPE_CHECKING:
    import collections.abc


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
    """State of the running jig."""

    def __init__(self, jig, slot: str = "a", pending: bool = False, boot_stage: int = 0) -> None:
        self.jig = jig
        """The hardware."""
        self.slot = slot
        """Program slot this program was started from."""
        self.pending = pending
        """True while an updated program is not yet confirmed."""
        self.boot_stage = boot_stage
        """Version of the boot stage."""
        self.boot = binascii.hexlify(os.urandom(_BOOT_ID_BYTES)).decode()
        """Identifier of this boot."""
        self.restarted_by_reset = jig.restarted_by_reset()
        """True when the Pico was not started by applying power."""
        storage.on_chunk = jig.feed_watchdog
        image.refresh()
        self.selection = boards.load_selection()
        """Selected board, or None."""
        self.buffer = bytearray(image.MAX_SIZE)
        """Shared by request bodies and the image being programmed; allocated once."""
        self.report: "report_module.Report | None" = None
        """Report of the latest run that has started."""
        self.run_count = 0
        """Runs asked for since power-up."""
        self.last_error: "str | None" = None
        """The latest unexpected error."""
        self.log = event_log.EventLog()
        """What happened."""
        self.history = event_log.History()
        """The latest runs."""
        self.button = Button(jig)
        """The start button."""
        self.link = network_link.NetworkLink(jig)
        """The WiFi connection."""
        key = auth.load_key()
        self.authenticator = None if key is None else auth.Authenticator(key)
        """Signing with the key of this Pico; None without a key."""
        self.server = web_server.WebServer(jig, self.authenticator, self.handle_request, self.buffer)
        """The HTTP server."""
        self._queued: "tuple | None" = None
        self._running = False
        self._restart_asked: "int | None" = None
        self._selection_changed = False
        self._activated = False
        self._confirm_asked = False
        self._failed_passes = 0
        self._served_at = jig.ticks_ms()
        self._uptime_ms = 0
        self._last_ticks = jig.ticks_ms()
        self._log_boot(key is None)

    def step(self) -> None:
        """
        One pass of the idle loop. The network is served even when the rest of the pass failed, so that the jig can
        still be reached; when passes keep failing, the Pico is restarted with the board off.
        """
        passed = self._attempt(self._serve_bench)
        passed = self._attempt(self._poll_network) and passed
        self._failed_passes = 0 if passed else self._failed_passes + 1
        if (self._failed_passes >= limits.STEP_FAILURES_BEFORE_RESTART
                and self.uptime_ms() >= limits.STEP_FAILURE_RESTART_MIN_UPTIME_S * 1000):
            self._failed_passes = 0
            self._note("the idle loop keeps failing: restarting")
            self.jig.restart()

    def handle_request(self, request: api.Request) -> api.Response:
        """
        Answer an authenticated request. An updated program that has answered one is confirmed: that proves WiFi, the
        server and the key. The confirmation is written by the idle loop, so that a run is not delayed by it.
        """
        response = api.dispatch(self, request)
        if self.pending:
            self._confirm_asked = True
        return response

    def uptime_ms(self) -> int:
        """Milliseconds since the program started."""
        # Accumulated in steps because the tick counter wraps.
        now = self.jig.ticks_ms()
        self._uptime_ms += self.jig.ticks_diff(now, self._last_ticks)
        self._last_ticks = now
        return self._uptime_ms

    def show_selection(self) -> None:
        """Green blinks once for the driver board, twice for the controller board; red three times for none."""
        blinks = _BLINKS.get(self.selection, _BLINKS_NO_SELECTION)
        for _ in range(blinks):
            self.jig.set_leds(self.selection is not None, self.selection is None)
            self.jig.sleep_ms(limits.BLINK_MS)
            self.jig.set_leds(False, False)
            self.jig.sleep_ms(limits.BLINK_MS)

    #### Requests ####

    def select_board(self, board: str) -> bool:
        """Store the selection; False when it was already selected."""
        changed = boards.store_selection(board)
        self.selection = board
        if changed:
            self._selection_changed = True
            self._note("selected the {} board".format(board))
        return changed

    def store_image(self, board: str, view: "bytes | memoryview") -> "dict[str, int | str]":
        """Check and store an uploaded image."""
        result = image.store(board, view)
        document: dict[str, int | str] = {"result": result}
        document.update(image.info(board))
        if result == "stored":
            self._note("stored a {} image of {} bytes, CRC32 {:08X}".format(board, len(view), document["crc32"]))
        return document

    def request_run(self, action: str, trigger: str,
                    asserted_board: str | None = None) -> "tuple[dict[str, int | str] | None, str]":
        """
        Queue a run; returns (``{run, boot, board, action}``, "") or (None, reason). A refused press of the button
        leaves an ABORTED report with the reason, so that the red LED shows it.
        """
        reason = self._refusal(action, asserted_board)
        if reason:
            self._note("run refused ({}): {}".format(trigger, reason))
            if trigger == "button":
                self._report_refusal(action, trigger, reason)
            return None, reason
        self.run_count += 1
        self._queued = (self.run_count, self.selection, action, trigger)
        return {"run": self.run_count, "boot": self.boot, "board": self.selection, "action": action}, ""

    def update_listing(self) -> "dict[str, object]":
        """What the slot that an update would write to holds."""
        inactive = update.other_slot(self.slot)
        return {"active": self.slot, "inactive": inactive, "pending": self.pending, "id": version.ID,
                "files": update.listing(inactive)}

    def update_refusal(self) -> str:
        """Why no update can be written now; empty when one can."""
        if self._running or self._queued is not None:
            return "a run is in progress"
        if self.pending:
            return "the running program is not confirmed yet"
        if self._activated:
            return "an update is waiting for the restart"
        return ""

    def put_update_file(self, path: str, view: "bytes | memoryview") -> bool:
        """Write a file of the new program; False when it was already there."""
        return update.put_file(update.other_slot(self.slot), path, view)

    def activate_update(self, files: "dict[str, str]", program_id: str) -> str:
        """Start the new program at a restart; ``unchanged`` when it is the running one."""
        if program_id == version.ID:
            return "unchanged"
        update.activate(self.slot, files, program_id)
        self._activated = True
        self._note("program {} is in slot {}".format(program_id, update.other_slot(self.slot)))
        self.schedule_restart()
        return "activated"

    def schedule_restart(self) -> None:
        """Restart the Pico once the answer is on its way."""
        self._restart_asked = self.jig.ticks_ms()
        self._note("restart requested")

    def no_run_message(self) -> str:
        """Why there is no report."""
        if not self.restarted_by_reset:
            return "no run since power-up"
        return "no run since power-up; the Pico was reset: a board that was being programmed may hold a partial image"

    def status(self) -> "dict[str, object]":
        """The status document."""
        version_numbers = sys.implementation.version
        return {
            "program": {"id": version.ID, "project": version.PROJECT, "slot": self.slot, "pending": self.pending,
                        "boot_stage": self.boot_stage},
            "micropython": "{}.{}.{}".format(version_numbers[0], version_numbers[1], version_numbers[2]),
            "boot": self.boot,
            "uptime_s": self.uptime_ms() / 1000,
            "restart": "reset" if self.restarted_by_reset else "power-on",
            "wifi": {"address": self.link.address(), "rssi": self.link.rssi(), "reconnects": self.link.reconnects},
            "board": self.selection,
            "images": {board: image.info(board) for board in boards.KINDS},
            "run": self._run_status(),
            "history": self.history.records(),
            "memory": {"free": gc.mem_free(), "allocated": gc.mem_alloc()},
            "flash_writes": storage.write_count,
            "last_error": self.last_error,
        }

    ###### PRIVATE #######

    #### The idle loop ####

    def _attempt(self, part: "collections.abc.Callable[[], None]") -> bool:
        try:
            part()
        except Exception as error:
            self._record_error(error)
            self.jig.power_off()
            return False
        return True

    def _serve_bench(self) -> None:
        """Everything but the network."""
        self.jig.feed_watchdog()
        self.uptime_ms()
        self._confirm_if_asked()
        self._restart_if_unconfirmed()
        self._restart_if_due()
        if self.button.was_pressed() and self._queued is None:
            self.request_run(_DEFAULT_ACTION, "button")
        if self._queued is not None:
            self._execute_run()
        if self._selection_changed:
            self._selection_changed = False
            self.show_selection()

    #### Runs ####

    def _refusal(self, action: str, asserted_board: str | None) -> str:
        if self._running or self._queued is not None:
            return "a run is in progress"
        if self._restart_asked is not None:
            return "the jig is about to restart"
        if self.selection is None:
            return "no board is selected"
        if asserted_board is not None and asserted_board != self.selection:
            return "the {} board is selected, not the {} board".format(self.selection, asserted_board)
        if action in _PROGRAMMING_ACTIONS and image.info(self.selection) is None:
            return "there is no image for the {} board".format(self.selection)
        return ""

    def _report_refusal(self, action: str, trigger: str, reason: str) -> None:
        self.run_count += 1
        report = report_module.Report()
        report.begin(self.run_count, self.uptime_ms(), self.selection or boards.UNKNOWN, action, trigger, self.boot)
        report.check("Run can start", False, reason)
        report.abort(reason)
        report.finish(self.uptime_ms())
        self.report = report
        self._remember(report)
        self.jig.set_leds(False, True)

    def _execute_run(self) -> None:
        # Taken off the queue first: a run that fails to start is not tried again.
        queued, self._queued = self._queued, None
        number, board, action, trigger = queued
        report = report_module.Report(on_line=self._serve_during_run)

        def load() -> image.Image:
            loaded = image.load(board, self.buffer)
            report.image = image.info(board)
            return loaded

        try:
            self.report, self._running = report, True
            report.begin(number, self.uptime_ms(), board, action, trigger, self.boot)
            self._served_at = self.jig.ticks_ms()
            self._note("run {} started: {} board, {}, by {}".format(number, board, action, trigger))
            gc.collect()
            suite.run(self.jig, report, board, action, load)
        except BaseException as error:
            self.jig.power_off()
            report.abort("{}: {}".format(type(error).__name__, error))
            raise
        finally:
            self._running = False
            report.finish(self.uptime_ms())
            self._remember(report)
            self._note("run {} finished: {}".format(number, report.result()))

    def _serve_during_run(self) -> None:
        """Called after each report line. Nothing raised here may disturb the run."""
        try:
            self.jig.feed_watchdog()
            now = self.jig.ticks_ms()
            if self._running and self.jig.ticks_diff(now, self._served_at) >= limits.HTTP_BUSY_PERIOD_MS:
                self._served_at = now
                self.server.poll(busy=True)
        except Exception as error:
            self._record_error(error)

    def _remember(self, report: report_module.Report) -> None:
        now_ms = self.uptime_ms()
        record = self._record_of(report, now_ms)
        record["run"] = record.pop("number")
        for name in ("state", "step", "age_s"):
            del record[name]
        self.history.add(record)

    def _record_of(self, report: report_module.Report, now_ms: int) -> dict:
        done = report.finished_ms is not None
        end_ms = report.finished_ms if done else now_ms
        started_ms = report.started_ms
        return {
            "number": report.run_number, "state": "done" if done else "running", "board": report.board,
            "action": report.action, "trigger": report.trigger, "result": report.result() if done else None,
            "step": report.group, "passed": report.passed_count, "failed": len(report.failed_names),
            "started_s": started_ms / 1000, "age_s": (now_ms - end_ms) / 1000 if done else None,
            "duration_s": (end_ms - started_ms) / 1000,
        }

    def _run_status(self) -> dict:
        if self._queued is not None:
            number, board, action, trigger = self._queued
            return {"number": number, "state": "queued", "board": board, "action": action, "trigger": trigger,
                    "result": None, "step": "", "passed": 0, "failed": 0, "started_s": None, "age_s": None,
                    "duration_s": None}
        if self.report is None:
            return {"number": 0, "state": "none"}
        return self._record_of(self.report, self.uptime_ms())

    #### Upkeep ####

    def _confirm_if_asked(self) -> None:
        if not self._confirm_asked:
            return
        # One attempt for each request: a full flash is not written to in every pass of the loop.
        self._confirm_asked = False
        update.confirm(self.slot)
        self.pending = False
        self._note("program {} is confirmed".format(version.ID))

    def _restart_if_unconfirmed(self) -> None:
        """A new program that nobody reaches is restarted; the boot stage counts its starts and then gives it up."""
        if self.pending and self.uptime_ms() >= limits.UPDATE_CONFIRM_TIMEOUT_S * 1000:
            self._note("no signed request for the new program: restarting")
            self.jig.restart()

    def _restart_if_due(self) -> None:
        if self._restart_asked is None:
            return
        if self.jig.ticks_diff(self.jig.ticks_ms(), self._restart_asked) >= limits.RESTART_DELAY_MS:
            self._restart_asked = None
            self.jig.restart()

    def _poll_network(self) -> None:
        if self.link.poll():
            self.server.close()
        if self.link.is_active():
            self.server.start()
            self.server.poll()

    def _log_boot(self, key_missing: bool) -> None:
        self._note("started, boot {}, program {}, slot {}".format(self.boot, version.ID, self.slot))
        if self.restarted_by_reset:
            self._note("the Pico was reset: a board that was being programmed may hold a partial image")
        if key_missing:
            self._note("no key: every request is refused until tools/deploy.py is run")

    def _note(self, text: str) -> None:
        print(text)
        self.log.add(self.uptime_ms(), text)

    def _record_error(self, error: Exception) -> None:
        text = "{}: {}".format(type(error).__name__, error)
        # A persistent error repeats every few milliseconds; it is logged once.
        if text != self.last_error:
            self.last_error = text
            self._note("error: " + text)


def run(slot: str = "a", pending: bool = False, boot_stage: int = 0) -> None:
    """Make the pins safe, blink the LEDs and serve forever."""
    jig = hardware.JigHardware()
    try:
        jig.start_watchdog()
        jig.set_leds(True, True)
        jig.sleep_ms(limits.BLINK_MS)
        jig.set_leds(False, False)
        jig.sleep_ms(limits.BLINK_MS)
        app = App(jig, slot, pending, boot_stage)
        app.show_selection()
        while True:
            app.step()
            jig.sleep_ms(limits.IDLE_PERIOD_MS)
    finally:
        jig.power_off()
