"""Network settings of the jig: the tracked defaults, and the SSID and password from ``wifi_config.py``.

``wifi_config.py`` holds credentials and is not in the repository. tools/deploy.py copies it to the root of the Pico,
outside the program, so that a program update cannot replace it. Without it the jig works, but stays off the network.
"""

PLACEHOLDER_SSID = "YOUR_WIFI_SSID"
"""Value of SSID in wifi_config.py.example; while it is unchanged the jig does not try to connect."""
PLACEHOLDER_PASSWORD = "YOUR_WIFI_PASSWORD"
"""Value of PASSWORD in wifi_config.py.example."""
HOSTNAME = "card-tray-jig"
"""Network name of the jig: http://card-tray-jig.local/ ."""

SSID = PLACEHOLDER_SSID
"""Name of the WiFi network."""
PASSWORD = PLACEHOLDER_PASSWORD
"""Password of the WiFi network."""

try:
    import wifi_config  # pyright: ignore

    SSID, PASSWORD = str(wifi_config.SSID), str(wifi_config.PASSWORD)  # pyright: ignore
except (ImportError, AttributeError, SyntaxError):
    # The START button and the USB report work without the network.
    print("No usable wifi_config.py: the jig stays off the network")
