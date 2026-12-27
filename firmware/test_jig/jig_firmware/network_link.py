"""WiFi connection that is started and retried without blocking."""

import network

from jig_firmware import limits, wifi

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]


class NetworkLink:
    """The station interface of the Pico. Call ``poll`` regularly."""

    def __init__(self, clock: "interfaces.Clock") -> None:
        self.reconnects = 0
        """Connections made after the first one."""
        self._clock = clock
        self._wlan = None
        self._last_attempt = None
        self._offline_since = None
        self._connected = False
        self._was_connected = False

    def is_active(self) -> bool:
        """True once the interface is up, connected or not."""
        return self._wlan is not None

    def address(self) -> str | None:
        """IP address while connected."""
        return self._wlan.ifconfig()[0] if self._connected else None

    def rssi(self) -> int | None:
        """Signal strength while connected."""
        if not self._connected:
            return None
        try:
            return self._wlan.status("rssi")
        except (OSError, ValueError):
            return None

    def poll(self) -> bool:
        """
        Activate the interface, connect or reconnect, and print the address once per connection. True when the
        interface was switched off and on after a long time offline: the listener then has to be bound again.
        """
        if wifi.SSID == wifi.PLACEHOLDER_SSID:
            return False
        if self._wlan is None:
            # The host name must be set before the interface is activated; it gives the .local name.
            network.hostname(wifi.HOSTNAME)
            self._wlan = network.WLAN(network.STA_IF)
            self._activate()
        if self._wlan.isconnected():
            self._note_connected()
            return False
        return self._retry()

    ###### PRIVATE #######

    def _activate(self) -> None:
        self._wlan.active(True)
        # Power saving delays answers by hundreds of milliseconds.
        if hasattr(network.WLAN, "PM_NONE"):
            self._wlan.config(pm=network.WLAN.PM_NONE)

    def _note_connected(self) -> None:
        self._offline_since = None
        # Not kept: days later ticks_diff to it would be negative, and no new attempt would be made.
        self._last_attempt = None
        if self._connected:
            return
        self._connected = True
        if self._was_connected:
            self.reconnects += 1
        self._was_connected = True
        print("Jig at http://{}/ or http://{}.local/".format(self.address(), wifi.HOSTNAME))

    def _retry(self) -> bool:
        self._connected = False
        now = self._clock.ticks_ms()
        if self._offline_since is None:
            self._offline_since = now
        restarted = self._clock.ticks_diff(now, self._offline_since) >= limits.WIFI_REINIT_AFTER_MS
        if restarted:
            self._wlan.active(False)
            self._activate()
            self._offline_since = now
            self._last_attempt = None
        if self._last_attempt is None or self._clock.ticks_diff(now, self._last_attempt) >= limits.WIFI_RETRY_MS:
            self._last_attempt = now
            self._wlan.connect(wifi.SSID, wifi.PASSWORD)
        return restarted
