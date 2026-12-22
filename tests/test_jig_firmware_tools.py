"""The deploy script, the tables of the jig firmware against their sources, and the MicroPython syntax check."""

import binascii
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

import deploy
from jig_firmware import charlieplex, image, pins, wifi
from tests import jig_sim

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_JIG_DIR = _ROOT / "firmware" / "test_jig"
_PINOUT = _ROOT / "pcb" / "test_jig" / "jig_pinout.md"
_MPY_CROSS = pathlib.Path(r"C:\Repos\micropython\mpy-cross\build\mpy-cross")
_HEX = ":0400000001020304F2\n:02000800AABB91\n:00000001FF\n"


def _table_rows(text: str) -> list[list[str]]:
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in text.splitlines() if line.startswith("|")]


def test_pico_pins_match_the_pinout() -> None:
    rows = _table_rows(_PINOUT.read_text(encoding="utf-8").split("## Multiplexer channels")[0])
    nets = {int(row[1].split("/")[0][2:]): row[2] for row in rows if row[1].startswith("GP")}
    expected = {
        pins.UPDI_TX: "UPDI_TX", pins.UPDI_RX: "UPDI_RX", pins.PF3: "PF3_IN", pins.PF4: "PF4_IN",
        pins.SDA: "DUT_SDA", pins.SCL: "DUT_SCL", pins.BIAS: "BIAS", pins.NFAULT: "NFAULT_IO", pins.PWR_EN: "PWR_EN",
        pins.START: "START", pins.LED_PASS: "LED_PASS", pins.LED_FAIL: "LED_FAIL", pins.ADC_MUX_A: "MUXA_COM",
        pins.ADC_MUX_B: "MUXB_COM", pins.ADC_VBUS: "VBUS_SENSE",
    }
    expected.update({number: f"MUX_S{bit}" for bit, number in enumerate(pins.MUX_SELECT)})
    expected.update({pins.MONITOR_FIRST + index: f"MON_{name}" for index, name in enumerate(pins.LINE_NAMES)})
    assert nets == expected


def test_multiplexer_tables_match_the_pinout() -> None:
    text = _PINOUT.read_text(encoding="utf-8")
    sections = text.split("### Mux ")[1:]
    tables = ((pins.MUX_A_SIGNALS, pins.MUX_A_RATIOS), (pins.MUX_B_SIGNALS, pins.MUX_B_RATIOS))
    for section, (signals, ratios) in zip(sections, tables, strict=True):
        rows = [row for row in _table_rows(section) if row[0].isdigit()]
        assert [int(row[0]) for row in rows] == list(range(8))
        assert tuple(row[4].removeprefix("DUT_") for row in rows) == signals
        assert [float(row[7]) for row in rows] == pytest.approx(list(ratios), abs=5e-5)
    resistance = re.search(r"R20 is (\d+) ohm", text)
    assert resistance is not None and float(resistance.group(1)) == pins.SHUNT_OHM


def test_slot_lines_match_the_readme() -> None:
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split("### Charlieplexing")[1].split("### The link")[0]
    table: dict[int, tuple[str, str]] = {}
    for row in _table_rows(section):
        for start in (0, 5):
            if len(row) > start + 3 and row[start].isdigit():
                table[int(row[start])] = (row[start + 2], row[start + 3])
    assert sorted(table) == list(range(12))
    for slot, (anode, cathode) in table.items():
        assert charlieplex.lines_for_slot(slot) == (anode, cathode)
        assert charlieplex.lines_for_slot(slot + 12) == (anode.replace("L", "P"), cathode.replace("L", "P"))
    assert tuple(charlieplex.lines_for_slot(slot) for slot in range(24)) == jig_sim.SLOT_LINES


def test_intel_hex_parser() -> None:
    assert deploy.parse_intel_hex(_HEX) == bytes((1, 2, 3, 4, 255, 255, 255, 255, 0xAA, 0xBB))
    segmented = ":020000020010EC\n:0100000055AA\n:00000001FF\n"
    with pytest.raises(deploy.HexError, match="address 0"):
        deploy.parse_intel_hex(segmented)


@pytest.mark.parametrize(("text", "message"), [
    (":0400000001020304F3\n:00000001FF\n", "checksum"),
    (":0400000001020304F2\n", "no end record"),
    ("0400000001020304F2\n", "start with"),
    (":0500000001020304F1\n", "length"),
    (":00000001FF\n:0400000001020304F2\n", "after the end"),
    (":02000004000" "1F9\n:0100000055AA\n:00000001FF\n", "beyond"),
])
def test_intel_hex_errors(text: str, message: str) -> None:
    with pytest.raises(deploy.HexError, match=message):
        deploy.parse_intel_hex(text)


def test_deploy_constants_match_the_firmware() -> None:
    assert deploy.IMAGE_NAME == image.FILE_NAME
    assert deploy.FLASH_SIZE == image.MAX_SIZE
    assert deploy.PLACEHOLDERS == (wifi.PLACEHOLDER_SSID, wifi.PLACEHOLDER_PASSWORD)


def test_placeholder_wifi_is_detected(tmp_path: pathlib.Path) -> None:
    config = tmp_path / "wifi_config.py"
    for ssid, password, expected in (("YOUR_WIFI_SSID", "secret", True), ("net", "YOUR_WIFI_PASSWORD", True),
                                     ("net", "secret", False)):
        config.write_text(f"SSID = {ssid!r}\nPASSWORD = {password!r}\n", encoding="utf-8")
        assert deploy.has_placeholder_wifi(config) is expected


def test_missing_wifi_config_counts_as_placeholder(tmp_path: pathlib.Path) -> None:
    assert deploy.has_placeholder_wifi(tmp_path / "wifi_config.py")
    assert deploy.has_placeholder_wifi(_JIG_DIR / "jig_firmware" / deploy.WIFI_EXAMPLE_NAME)


def test_jig_runs_without_wifi_config(tmp_path: pathlib.Path) -> None:
    package = tmp_path / "jig_firmware"
    package.mkdir()
    for name in ("__init__.py", "wifi.py"):
        shutil.copyfile(_JIG_DIR / "jig_firmware" / name, package / name)
    script = "from jig_firmware import wifi; assert wifi.SSID == wifi.PLACEHOLDER_SSID"
    subprocess.run([sys.executable, "-c", script], cwd=tmp_path, check=True)
    (package / "wifi_config.py").write_text('SSID = "net"\nPASSWORD = "secret"\n', encoding="utf-8")
    script = "from jig_firmware import wifi; assert (wifi.SSID, wifi.PASSWORD) == ('net', 'secret')"
    subprocess.run([sys.executable, "-c", script], cwd=tmp_path, check=True)


def test_release_never_contains_credentials(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    jig_dir = tmp_path / "test_jig"
    shutil.copytree(_JIG_DIR / "jig_firmware", jig_dir / "jig_firmware", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(_JIG_DIR / "main.py", jig_dir / "main.py")
    (jig_dir / "jig_firmware" / "wifi_config.py").write_text('PASSWORD = "hunter2"\n', encoding="utf-8")
    hex_file = tmp_path / "firmware.hex"
    hex_file.write_text(_HEX, encoding="ascii")
    monkeypatch.setattr(deploy, "JIG_DIR", jig_dir)
    monkeypatch.setattr(deploy, "HEX_FILE", hex_file)
    monkeypatch.setattr(deploy, "build_driver_firmware", lambda: None)

    release_dir = tmp_path / "release"
    assert deploy.main(["--release-dir", str(release_dir)]) == 0

    files = [path for path in release_dir.rglob("*") if path.is_file()]
    assert not any(path.name == "wifi_config.py" or b"hunter2" in path.read_bytes() for path in files)
    assert (release_dir / "jig_firmware" / deploy.WIFI_EXAMPLE_NAME).is_file()
    assert (release_dir / deploy.IMAGE_NAME).is_file()


def test_deploy_refuses_placeholders(monkeypatch: pytest.MonkeyPatch) -> None:
    def placeholders(config_file: pathlib.Path) -> bool:
        return config_file.name == "wifi_config.py"

    def build() -> None:
        pytest.fail("must refuse before building")

    monkeypatch.setattr(deploy, "has_placeholder_wifi", placeholders)
    monkeypatch.setattr(deploy, "build_driver_firmware", build)
    with pytest.raises(SystemExit, match="placeholder"):
        deploy.main(["--dry-run"])


def test_dry_run_builds_and_stages(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path,
                                   capsys: pytest.CaptureFixture[str]) -> None:
    hex_file = tmp_path / "firmware.hex"
    stage_dir = tmp_path / "stage"
    built: list[bool] = []
    real_stage = deploy.stage
    def build() -> None:
        built.append(hex_file.write_text(_HEX) > 0)

    def stage(image_data: bytes) -> None:
        real_stage(image_data, stage_dir)

    def copy(port: str | None) -> None:
        pytest.fail(f"a dry run touches no device (port {port})")

    monkeypatch.setattr(deploy, "HEX_FILE", hex_file)
    monkeypatch.setattr(deploy, "build_driver_firmware", build)
    monkeypatch.setattr(deploy, "stage", stage)
    monkeypatch.setattr(deploy, "copy_to_pico", copy)

    assert deploy.main(["--dry-run", "--no-wifi"]) == 0

    assert built == [True]
    data = (stage_dir / "driver_image.bin").read_bytes()
    assert f"{len(data)} bytes, CRC32 {binascii.crc32(data):08X}" in capsys.readouterr().out
    staged = {path.relative_to(stage_dir).as_posix() for path in stage_dir.rglob("*") if path.is_file()}
    assert {"main.py", "driver_image.bin", "jig_firmware/app.py", "jig_firmware/checks/outputs.py"} <= staged
    assert not any(name.endswith(".pyi") for name in staged)


def test_mpremote_command() -> None:
    command = deploy.mpremote_command("COM9")
    assert command[1:5] == ["-m", "mpremote", "connect", "COM9"]
    assert command[-1] == "reset" and "connect" not in deploy.mpremote_command(None)


def _device_files() -> list[pathlib.Path]:
    return [_JIG_DIR / "main.py", *sorted((_JIG_DIR / "jig_firmware").rglob("*.py"))]


def _wsl_path(path: pathlib.Path) -> str:
    return f"/mnt/{path.drive[0].lower()}{path.as_posix()[2:]}"


def test_device_files_compile_with_mpy_cross() -> None:
    if shutil.which("wsl") is None or not _MPY_CROSS.exists():
        pytest.skip("WSL or mpy-cross is not available")
    for source in _device_files():
        command = ["wsl", "-d", "Ubuntu", _wsl_path(_MPY_CROSS), "-o", "/dev/null", _wsl_path(source)]
        completed = subprocess.run(command, capture_output=True, text=True)
        assert completed.returncode == 0, f"{source.name}: {completed.stdout}{completed.stderr}"


def test_device_files_do_not_import_desktop_modules() -> None:
    forbidden = re.compile(r"^\s*(?:import|from) (typing|dataclasses|enum|pydantic|__future__)\b", re.MULTILINE)
    for path in _device_files():
        for match in forbidden.finditer(path.read_text(encoding="utf-8")):
            # typing is allowed only inside a TYPE_CHECKING block, which never runs on the Pico.
            assert match.group(0).startswith(" "), f"{path.name} imports {match.group(1)}"
