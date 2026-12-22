"""Network settings of the jig: the tracked defaults, and the SSID and password from ``wifi_config.py``.

``wifi_config.py`` holds credentials and is not in the repository. Without it the jig works, but stays off the network.
"""

PLACEHOLDER_SSID = "YOUR_WIFI_SSID"
"""Value of SSID in wifi_config.py.example; while it is unchanged the jig does not try to connect."""
PLACEHOLDER_PASSWORD = "YOUR_WIFI_PASSWORD"
"""Value of PASSWORD in wifi_config.py.example."""
HOSTNAME = "card-tray-jig"
"""Network name of the jig: the report is at http://card-tray-jig.local/ ."""

SSID = PLACEHOLDER_SSID
"""Name of the WiFi network."""
PASSWORD = PLACEHOLDER_PASSWORD
"""Password of the WiFi network."""

try:
    from jig_firmware import wifi_config  # pyright: ignore

    SSID = str(wifi_config.SSID)  # pyright: ignore
    PASSWORD = str(wifi_config.PASSWORD)  # pyright: ignore
except ImportError:
    pass
