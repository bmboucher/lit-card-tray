# type: ignore  # runs under MicroPython, whose modules and built-ins differ from those the type checker knows
"""Device-side checks of the failures of the UPDI programmer, with its steps replaced one at a time."""

from jig_firmware import limits, updi


class _Clock:
    now = 0

    def ticks_ms(self):
        return self.now

    def ticks_diff(self, later, earlier):
        return later - earlier

    def sleep_ms(self, duration_ms):
        self.now += duration_ms

    def feed_watchdog(self):
        pass


class _Serial:
    """Echoes what is written, then what was queued as the answer."""

    def __init__(self, answer=b"", stale=b""):
        self.answer = answer
        self.data = stale

    def init(self, **settings):
        pass

    def sendbreak(self):
        pass

    def write(self, data):
        self.data += bytes(data) + self.answer

    def read(self, count):
        data, self.data = self.data[:count], self.data[count:]
        return data or None

    def any(self):
        return len(self.data)


def _fails(words, function, *args):
    try:
        function(*args)
    except updi.UpdiError as error:
        assert words in str(error), str(error)
        return
    raise AssertionError("no error: " + words)


def _programmer(serial=None, **replaced):
    programmer = updi.Programmer(serial or _Serial(), _Clock())
    for name, function in replaced.items():
        setattr(programmer, name, function)
    return programmer


def _nothing(*args):
    pass


def run():
    stale = _Serial(stale=b"noise")
    _programmer(stale)._double_break()
    assert not stale.any()
    _fails("status register A reads 0", _programmer(_load_control=lambda register: 0, _double_break=_nothing,
                                                    _store_control=_nothing).connect)
    quiet = {"_try_enter": lambda: False, "_send_key": _nothing, "_reset": _nothing}
    _fails("erase key refused", _programmer(_load_control=lambda register: 0, **quiet).enter_programming)
    _fails("stays locked", _programmer(_load_control=lambda register: 0x08, _wait_unlocked=lambda ms: False,
                                       **quiet).enter_programming)
    _fails("still locked", _programmer(_load_control=lambda register: 0x08, _wait_unlocked=lambda ms: True,
                                       **quiet).enter_programming)
    _fails("no answer from the chip", _programmer()._receive, 1)
    _fails("expected ACK", _programmer(_receive=lambda count: b"\x00")._expect_ack)
    steps = {"_store_control": _nothing, "_send_key": _nothing, "_reset": _nothing}
    _fails("key refused", _programmer(_load_control=lambda register: 0, **steps)._try_enter)
    _fails("did not enter", _programmer(_load_control=lambda register: 0x10 if register == 7 else 0,
                                        _wait_unlocked=lambda ms: True, **steps)._try_enter)
    _fails("write error", _programmer(_load=lambda address: 0x04)._wait_nvm_ready)
    busy = _programmer()
    busy._load = lambda address: busy._clock.sleep_ms(limits.NVM_TIMEOUT_MS) or 0x01
    _fails("stays busy", busy._wait_nvm_ready)
    return "done"
