"""Constants of the PC tools. Those that mirror the jig firmware are checked against it by the tests."""

import pathlib

JIG_DIR = pathlib.Path(__file__).resolve().parents[2]
"""The firmware/test_jig folder that holds these tools."""
PACKAGE_NAME = "jig_firmware"
"""The program package of the Pico."""
SLOT_DIR = "app_a"
"""Folder of the program slot that a USB deploy fills."""
IMAGES_DIR = "images"
"""Folder of the AVR images, on the Pico and in a release."""
MAIN_NAME = "main.py"
"""Boot stage of the Pico."""
BOARD_FILE = "board.txt"
"""File on the Pico that holds the selected board."""
KEY_FILE = "jig_key.txt"
"""The HMAC key: 64 hexadecimal characters, in ``local/`` on the PC and at the root of the Pico."""
HOST_FILE = "jig_host.txt"
"""Optional file in ``local/`` with the host name or address of the jig."""
LOCAL_DIR = "local"
"""Private folder of the jig folder: never staged, packaged or sent."""
WIFI_CONFIG_NAME = "wifi_config.py"
"""The WiFi credentials (not in the repository), in the package folder on the PC."""
WIFI_EXAMPLE_NAME = "wifi_config.py.example"
"""Template of the WiFi credentials."""
PLACEHOLDERS = ("YOUR_WIFI_SSID", "YOUR_WIFI_PASSWORD")
"""Values in wifi_config.py.example."""
NEVER_STAGED = (WIFI_CONFIG_NAME, KEY_FILE, HOST_FILE, BOARD_FILE)
"""Names that staging skips wherever they are."""

BOARDS = ("driver", "controller")
"""The kinds of board."""
ACTIONS = ("both", "program", "test")
"""What a run can do."""
MARKER_PREFIX = b"LCTFW:"
"""Start of the text that names the kind of an AVR image; ``;`` ends it."""
FLASH_SIZE = 48 * 1024
"""Flash bytes of the ATmega4808."""

REPORT_FETCH_ATTEMPTS = 3
"""Tries to get the two forms of a report from the same run."""

DEFAULT_HOST = "card-tray-jig.local"
"""Network name of the jig."""
HOST_ENVIRONMENT_VARIABLE = "JIG_HOST"
"""Environment variable that names the jig."""

REQUEST_TIMEOUT_S = 20.0
"""Socket timeout of one request; the jig is silent for a few seconds while it programs or samples."""
RUN_WAIT_TIMEOUT_S = 300.0
"""Longest wait for a run to finish."""
RUN_POLL_INTERVAL_S = 1.0
"""Time between two status requests while waiting."""
UNREACHABLE_LIMIT_S = 60.0
"""While waiting for a run, how long the jig may stay unreachable."""
RETRY_AFTER_MAX_S = 30.0
"""Longest pause taken when the jig asks for one."""
UPDATE_WAIT_TIMEOUT_S = 600.0
"""Longest wait for an updated program to be confirmed or rolled back (two starts of 180 s and a margin)."""
UPDATE_POLL_INTERVAL_S = 1.0
"""Time between two status requests after an activation."""
ACTIVATION_LOST_AFTER_S = 15.0
"""When the answer to an activation was lost and the jig has not restarted after this long, it never arrived."""
