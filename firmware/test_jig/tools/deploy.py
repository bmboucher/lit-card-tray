"""
Builds the driver board firmware, stages the jig firmware with the flash image and copies both to the Pico 2 W.

Run from the project folder: ``python firmware/test_jig/tools/deploy.py`` (``--dry-run`` stages without a device).
The copying uses mpremote; the driver firmware is always rebuilt first, so that a stale image cannot be deployed.
"""

import argparse
import binascii
import importlib.util
import pathlib
import shutil
import subprocess
import sys

import pydantic

JIG_DIR = pathlib.Path(__file__).resolve().parent.parent
"""The firmware/test_jig folder."""
FIRMWARE_DIR = JIG_DIR.parent
"""The firmware folder."""
BUILD_SCRIPT = FIRMWARE_DIR / "tools" / "build.py"
"""Build script of the driver board firmware."""
HEX_FILE = FIRMWARE_DIR / "build" / "driver_board_firmware.hex"
"""Output of the build script."""
STAGE_DIR = JIG_DIR / "build"
"""Folder that holds exactly what is copied to the Pico."""
PACKAGE_NAME = "jig_firmware"
"""The package on the Pico."""
IMAGE_NAME = "driver_image.bin"
"""Flash image on the Pico; image.FILE_NAME of the package."""
MAIN_NAME = "main.py"
"""Start-up file of the Pico."""
FLASH_SIZE = 48 * 1024
"""Flash bytes of the ATmega4808."""
PLACEHOLDERS = ("YOUR_WIFI_SSID", "YOUR_WIFI_PASSWORD")
"""Values in wifi_config.py.example."""
WIFI_CONFIG_NAME = "wifi_config.py"
"""The WiFi credentials (not in the repository)."""
WIFI_EXAMPLE_NAME = "wifi_config.py.example"
"""Template of the WiFi credentials."""

_RECORD_DATA = 0
_RECORD_END = 1
_RECORD_SEGMENT = 2
_RECORD_LINEAR = 4
_RECORD_OVERHEAD = 5


class HexError(ValueError):
    """The Intel HEX text is malformed."""


class Options(pydantic.BaseModel):
    """Command line options."""

    port: str | None = None
    dry_run: bool = False
    no_wifi: bool = False
    release_dir: pathlib.Path | None = None


def main(arguments: list[str] | None = None) -> int:
    """Build, stage and copy; returns 0. Failures exit through ``SystemExit`` with a message."""
    options = _parse_arguments(arguments)
    if options.release_dir is not None:
        stage_release(options.release_dir)
        return 0
    if not options.no_wifi and has_placeholder_wifi(JIG_DIR / PACKAGE_NAME / WIFI_CONFIG_NAME):
        raise SystemExit(
            f"{PACKAGE_NAME}/{WIFI_CONFIG_NAME} is missing or still holds the placeholder WiFi settings. Copy "
            f"{WIFI_EXAMPLE_NAME} to {WIFI_CONFIG_NAME} and set SSID and PASSWORD in the copy, or pass --no-wifi to "
            "deploy a jig without network access.")
    if not options.dry_run and importlib.util.find_spec("mpremote") is None:
        raise SystemExit(f"mpremote is not installed for {sys.executable}; install it with: "
                         f"{sys.executable} -m pip install mpremote")

    build_driver_firmware()
    image = parse_intel_hex(HEX_FILE.read_text(encoding="ascii"))
    stage(image)
    print(f"Flash image: {len(image)} bytes, CRC32 {binascii.crc32(image):08X}")
    if options.dry_run:
        print(f"Dry run: staged in {STAGE_DIR}; no device was touched.")
        return 0
    copy_to_pico(options.port)
    return 0


def has_placeholder_wifi(config_file: pathlib.Path) -> bool:
    """True when the WiFi settings file is missing or still contains a placeholder value as SSID or password."""
    if not config_file.is_file():
        return True
    namespace: dict[str, object] = {}
    exec(compile(config_file.read_text(encoding="utf-8"), str(config_file), "exec"), namespace)
    return namespace.get("SSID") == PLACEHOLDERS[0] or namespace.get("PASSWORD") == PLACEHOLDERS[1]


def build_driver_firmware() -> None:
    """Run the build script of the driver board firmware."""
    completed = subprocess.run([sys.executable, str(BUILD_SCRIPT)])
    if completed.returncode != 0:
        raise SystemExit("the driver firmware build failed; nothing was deployed")


def parse_intel_hex(text: str) -> bytes:
    """Flash contents from address 0, gaps filled with 0xFF. Records 00, 01, 02 and 04 are accepted."""
    memory: dict[int, int] = {}
    base = 0
    ended = False
    for number, line in enumerate(text.split(), start=1):
        if ended:
            raise HexError(f"line {number}: data after the end record")
        record = _decode_record(line, number)
        kind, offset, data = record[3], int.from_bytes(record[1:3], "big"), record[4:-1]
        if kind == _RECORD_DATA:
            for index, value in enumerate(data):
                address = base + offset + index
                if address >= FLASH_SIZE:
                    raise HexError(f"line {number}: address 0x{address:X} is beyond the {FLASH_SIZE} byte flash")
                memory[address] = value
        elif kind == _RECORD_END:
            ended = True
        elif kind in (_RECORD_SEGMENT, _RECORD_LINEAR):
            base = int.from_bytes(data, "big") << (4 if kind == _RECORD_SEGMENT else 16)
        elif kind not in (3, 5):
            raise HexError(f"line {number}: record type {kind:02X} is not supported")
    if not ended:
        raise HexError("no end record")
    if 0 not in memory:
        raise HexError("the image does not start at address 0")
    return bytes(memory.get(address, 0xFF) for address in range(max(memory) + 1))


def stage_release(release_dir: pathlib.Path) -> None:
    """Build the image and fill a folder for distribution: like a deployment, but the template instead of the credentials."""
    build_driver_firmware()
    stage(parse_intel_hex(HEX_FILE.read_text(encoding="ascii")), release_dir, with_credentials=False)
    shutil.copyfile(JIG_DIR / PACKAGE_NAME / WIFI_EXAMPLE_NAME, release_dir / PACKAGE_NAME / WIFI_EXAMPLE_NAME)


def stage(image: bytes, stage_dir: pathlib.Path = STAGE_DIR, *, with_credentials: bool = True) -> None:
    """Fill the staging folder with main.py, the package and the image, removing what was there."""
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    package = stage_dir / PACKAGE_NAME
    for source in sorted((JIG_DIR / PACKAGE_NAME).rglob("*.py")):
        if source.name == WIFI_CONFIG_NAME and not with_credentials:
            continue
        target = package / source.relative_to(JIG_DIR / PACKAGE_NAME)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    shutil.copyfile(JIG_DIR / MAIN_NAME, stage_dir / MAIN_NAME)
    (stage_dir / IMAGE_NAME).write_bytes(image)


def mpremote_command(port: str | None) -> list[str]:
    """The mpremote call that copies the staging folder and resets the Pico; run with that folder as cwd."""
    connect = ["connect", port] if port else []
    return [sys.executable, "-m", "mpremote", *connect, "cp", "-r", PACKAGE_NAME, ":", "+",
            "cp", IMAGE_NAME, f":{IMAGE_NAME}", "+", "cp", MAIN_NAME, f":{MAIN_NAME}", "+", "reset"]


def copy_to_pico(port: str | None) -> None:
    """Copy the staged files with mpremote and reset the Pico."""
    completed = subprocess.run(mpremote_command(port), cwd=STAGE_DIR)
    if completed.returncode != 0:
        raise SystemExit("mpremote failed; check the USB cable and --port")


###### PRIVATE #######

def _parse_arguments(arguments: list[str] | None) -> Options:
    parser = argparse.ArgumentParser(description="Deploy the test jig firmware to the Pico 2 W.")
    parser.add_argument("--port", help="serial port of the Pico, e.g. COM5 (default: mpremote picks one)")
    parser.add_argument("--dry-run", action="store_true", help="build and stage only; no device")
    parser.add_argument("--no-wifi", action="store_true", help="deploy although the WiFi settings are placeholders")
    parser.add_argument("--release-dir", help="build and fill this folder without WiFi credentials; no device")
    return Options.model_validate(vars(parser.parse_args(arguments)))


def _decode_record(line: str, number: int) -> bytes:
    if not line.startswith(":"):
        raise HexError(f"line {number}: does not start with ':'")
    try:
        record = bytes.fromhex(line[1:])
    except ValueError:
        raise HexError(f"line {number}: not hexadecimal") from None
    if len(record) < _RECORD_OVERHEAD or len(record) != record[0] + _RECORD_OVERHEAD:
        raise HexError(f"line {number}: wrong length")
    if sum(record) & 0xFF:
        raise HexError(f"line {number}: checksum error")
    return record


if __name__ == "__main__":
    sys.exit(main())
