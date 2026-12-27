"""
Installs the jig program on the Pico 2 W over USB: builds both board firmwares, stages the program, creates the key
file and copies everything with mpremote.

Run from the project folder: ``python firmware/test_jig/tools/deploy.py`` (``--dry-run`` stages without a device and
without creating a key). ``jig.py`` does everything else over the network.
"""

import argparse
import binascii
import importlib.util
import pathlib
import subprocess
import sys

from jig_tools import constants, images, keys, models, staging

parse_intel_hex = images.parse_intel_hex
"""Re-export of images.parse_intel_hex."""
HexError = images.HexError
"""Re-export of images.HexError."""

_PREPARE_SCRIPT = "pico_prepare.py"


def main(arguments: list[str] | None = None) -> int:
    """Build, stage and copy; returns 0. Failures exit through ``SystemExit`` with a message."""
    options = _parse_arguments(arguments)
    layout = models.Layout(jig_dir=constants.JIG_DIR)
    try:
        if options.release_dir is not None:
            staging.stage_release(layout, options.release_dir, _build_images(layout))
        else:
            _deploy(options, layout)
    except (images.ImageError, keys.KeyFileError, ValueError) as error:
        raise SystemExit(f"{error}\nNothing was deployed.") from None
    return 0


def has_placeholder_wifi(config_file: pathlib.Path) -> bool:
    """
    True when the WiFi settings file is missing or still contains a placeholder value as SSID or password. A file that
    cannot be used raises ``ValueError``; its message never quotes the file, which holds the password.
    """
    if not config_file.is_file():
        return True
    namespace: dict[str, object] = {}
    try:
        exec(compile(config_file.read_text(encoding="utf-8"), str(config_file), "exec"), namespace)
    except Exception as error:
        line = f", line {error.lineno}" if isinstance(error, SyntaxError) and error.lineno else ""
        raise ValueError(f"{config_file}{line} is not valid ({type(error).__name__}). It must be Python text in UTF-8 "
                         "without a byte-order mark, with SSID and PASSWORD in quotes.") from None
    if "SSID" not in namespace or "PASSWORD" not in namespace:
        raise ValueError(f"{config_file} must set both SSID and PASSWORD.")
    return namespace.get("SSID") == constants.PLACEHOLDERS[0] or namespace.get("PASSWORD") == constants.PLACEHOLDERS[1]


def mpremote_command(port: str | None, layout: models.Layout | None = None, *, with_images: bool = True,
                     with_wifi: bool = True, with_board: bool = False,
                     key_file: pathlib.Path | None = None) -> list[str]:
    """The mpremote call that installs the staged files and resets the Pico; run with the staging folder as cwd."""
    layout = layout or models.Layout(jig_dir=constants.JIG_DIR)
    steps = [
        ["run", str(layout.tools_dir / _PREPARE_SCRIPT)],
        ["cp", "-r", constants.SLOT_DIR, ":"],
        *([["cp", "-r", constants.IMAGES_DIR, ":"]] if with_images else []),
        ["cp", constants.MAIN_NAME, f":{constants.MAIN_NAME}"],
        ["cp", str(key_file or layout.key_file), f":{constants.KEY_FILE}"],
        *([["cp", str(layout.wifi_config), f":{constants.WIFI_CONFIG_NAME}"]] if with_wifi else []),
        *([["cp", constants.BOARD_FILE, f":{constants.BOARD_FILE}"]] if with_board else []),
        ["reset"],
    ]
    connect = ["connect", port] if port else []
    command = [sys.executable, "-m", "mpremote", *connect]
    for index, step in enumerate(steps):
        command += (["+"] if index else []) + step
    return command


def copy_to_pico(command: list[str], stage_dir: pathlib.Path) -> None:
    """Run the mpremote command."""
    completed = subprocess.run(command, cwd=stage_dir)
    if completed.returncode != 0:
        raise SystemExit("mpremote failed; check the USB cable and --port, then run deploy.py again. If the Pico "
                         "keeps restarting, hold START while plugging it in.")


###### PRIVATE #######

def _deploy(options: models.DeployOptions, layout: models.Layout) -> None:
    placeholder = has_placeholder_wifi(layout.wifi_config)
    if placeholder and not options.no_wifi:
        raise SystemExit(
            f"{layout.wifi_config} is missing or still holds the placeholder WiFi settings. Copy "
            f"{constants.WIFI_EXAMPLE_NAME} to {constants.WIFI_CONFIG_NAME} in the same folder and set SSID and "
            "PASSWORD in the copy, or pass --no-wifi to deploy a jig without network access.")
    if not options.dry_run and importlib.util.find_spec("mpremote") is None:
        raise SystemExit(f"mpremote is not installed for {sys.executable}; install it with: "
                         f"{sys.executable} -m pip install mpremote")

    built = {} if options.keep_images else _build_images(layout)
    staging.stage_pico(layout, layout.build_dir, built, options.board)

    if options.dry_run:
        state = "exists" if layout.key_file.exists() else "not created in a dry run"
        print(f"key file: {layout.key_file} ({state})")
        print(f"Dry run: staged in {layout.build_dir}; no device was touched.")
        return
    action = keys.ensure_key(layout.key_file, options.rotate_key)
    print(f"key file: {layout.key_file} ({action})")
    command = mpremote_command(options.port, layout, with_images=bool(built), with_wifi=not placeholder,
                               with_board=options.board is not None, key_file=keys.key_to_install(layout.key_file))
    try:
        copy_to_pico(command, layout.build_dir)
    except SystemExit as failure:
        raise SystemExit(f"{failure}\n{_key_in_force(layout)}") from None
    keys.commit_key(layout.key_file)


def _key_in_force(layout: models.Layout) -> str:
    """What to know about the key after a copy that failed somewhere."""
    pending = keys.pending_path(layout.key_file)
    if not pending.exists():
        return f"The key in {layout.key_file} is unchanged."
    return (f"{layout.key_file} still holds the old key; the new one is in {pending}. Run deploy.py again: it copies "
            "the new key and then lets it take the old one's place. Until then, if jig.py reports a refused key, the "
            "Pico already has the new one.")


def _build_images(layout: models.Layout) -> dict[str, bytes]:
    built: dict[str, bytes] = {}
    for board in constants.BOARDS:
        built[board] = images.build(layout, board)
        print(f"{board} image: {len(built[board])} bytes, CRC32 {binascii.crc32(built[board]):08X}")
    return built


def _parse_arguments(arguments: list[str] | None) -> models.DeployOptions:
    parser = argparse.ArgumentParser(description="Install the test jig program on the Pico 2 W over USB.")
    parser.add_argument("--port", help="serial port of the Pico, e.g. COM5 (default: mpremote picks one)")
    parser.add_argument("--dry-run", action="store_true", help="build and stage only; no device, no new key")
    parser.add_argument("--no-wifi", action="store_true", help="deploy although the WiFi settings are placeholders")
    parser.add_argument("--keep-images", action="store_true", help="leave the board images on the Pico as they are")
    parser.add_argument("--rotate-key", action="store_true", help="replace the key with a new one")
    parser.add_argument("--board", choices=constants.BOARDS, help="also select this board (default: unchanged)")
    parser.add_argument("--release-dir", help="build and fill this folder, without key or WiFi settings; no device")
    return models.DeployOptions.model_validate(vars(parser.parse_args(arguments)))


if __name__ == "__main__":
    sys.exit(main())
