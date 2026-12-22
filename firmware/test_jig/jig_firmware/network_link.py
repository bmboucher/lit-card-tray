"""WiFi connection that is started and retried without blocking."""

import network

from jig_firmware import limits, wifi

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]


class NetworkLink:
    """The station interface of the Pico. Call ``poll`` regularly."""

    def __init__(self, clock: "interfaces.Clock") -> None:
        self._clock = clock
        self._wlan = None
        self._last_attempt = None
        self._announced = False

    def is_active(self) -> bool:
        """True once the interface is up, connected or not."""
        return self._wlan is not None

    def poll(self) -> None:
        """Activate the interface, connect or reconnect, and print the address once per connection."""
        if wifi.SSID == wifi.PLACEHOLDER_SSID:
            return
        if self._wlan is None:
            # The host name must be set before the interface is activated; it gives the .local name.
            network.hostname(wifi.HOSTNAME)
            wlan = network.WLAN(network.STA_IF)
            wlan.active(True)
            self._wlan = wlan
        if self._wlan.isconnected():
            if not self._announced:
                address = self._wlan.ifconfig()[0]
                print("Report at http://{}/ or http://{}.local/".format(address, wifi.HOSTNAME))
                self._announced = True
            return
        self._announced = False
        now = self._clock.ticks_ms()
        if self._last_attempt is None or self._clock.ticks_diff(now, self._last_attempt) >= limits.WIFI_RETRY_MS:
            self._last_attempt = now
            self._wlan.connect(wifi.SSID, wifi.PASSWORD)
