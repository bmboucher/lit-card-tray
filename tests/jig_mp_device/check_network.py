# type: ignore  # runs under MicroPython, whose modules and built-ins differ from those the type checker knows
"""Device-side checks of the WiFi link and of wifi."""

import fakes
from jig_firmware import limits, network_link, wifi


class _Clock:
    now = 0

    def ticks_ms(self):
        return self.now % (1 << 30)

    def ticks_diff(self, later, earlier):
        return (later - earlier + (1 << 29)) % (1 << 30) - (1 << 29)


def _count(kind):
    return len([entry for entry in fakes.BOARD.log if entry[0] == kind])


def run():
    assert wifi.SSID == "test network" and wifi.PASSWORD == "test password"
    clock = _Clock()
    link = network_link.NetworkLink(clock)
    assert not link.is_active() and link.address() is None and link.rssi() is None
    assert link.poll() is False and link.is_active() and _count("connect") == 1
    clock.now += limits.WIFI_RETRY_MS - 1
    link.poll()
    assert _count("connect") == 1
    clock.now += 1
    link.poll()
    assert _count("connect") == 2
    fakes.BOARD.connected = True
    assert link.poll() is False and link.poll() is False
    assert link.address() == "192.168.1.2" and link.rssi() == -50 and link.reconnects == 0
    fakes.BOARD.rssi_error = True
    assert link.rssi() is None
    fakes.BOARD.connected = False
    link.poll()
    fakes.BOARD.connected = True
    link.poll()
    assert link.reconnects == 1
    fakes.BOARD.connected = False
    link.poll()
    clock.now += limits.WIFI_REINIT_AFTER_MS
    assert link.poll() is True and ("wlan_active", 0, False) in fakes.BOARD.log

    wifi.SSID = wifi.PLACEHOLDER_SSID
    idle = network_link.NetworkLink(clock)
    assert idle.poll() is False and not idle.is_active()
    return "done"
