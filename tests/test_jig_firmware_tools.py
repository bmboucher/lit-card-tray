"""The deploy script and its parts, the jig firmware's tables against their sources, and the MicroPython syntax check."""

import binascii
import logging
import pathlib
import re
import runpy
import shutil
import subprocess
import sys
import traceback
import types

import pytest

import deploy
from jig_firmware import boards, charlieplex, image, pins, wifi
from jig_tools import constants, images, keys, models, staging
from tests import jig_sim

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_JIG_DIR = _ROOT / "firmware" / "test_jig"
_PINOUT = _ROOT / "pcb" / "test_jig" / "jig_pinout.md"
_CONTROLLER_PINOUT = _ROOT / "pcb" / "controller_board" / "jig_pinout.md"
_MPY_CROSS = pathlib.Path(r"C:\Repos\micropython\mpy-cross\build\mpy-cross")
_HEX = ":0400000001020304F2\n:02000800AABB91\n:00000001FF\n"
_FAKE_PASSWORD = "hunter2-wifi"
_IMAGES = {kind: b"\x01LCTFW:" + kind.encode() + b";" for kind in ("driver", "controller")}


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


def test_controller_signals_match_the_controller_pinout() -> None:
    rows = _table_rows(_CONTROLLER_PINOUT.read_text(encoding="utf-8"))
    by_net = {row[4]: row[5] for row in rows if row[0].startswith("P") and row[0][1:].isdigit()}
    jig_nets = {pins.BUTTON_PINS[1]: "NFAULT", pins.BUTTON_PINS[2]: "PF3", pins.DEBUG_RX: "PF4"}

    assert by_net["BTN1_RAW"] == f"DUT_{jig_nets[pins.BUTTON_PINS[1]]}"
    assert by_net["BTN2_RAW"] == f"DUT_{jig_nets[pins.BUTTON_PINS[2]]}"
    assert by_net["DBG_TX"] == f"DUT_{jig_nets[pins.DEBUG_RX]}"
    assert by_net["VBUS"] == f"DUT_{pins.CONTROLLER_RAIL}"
    assert by_net["SW_EN"] == f"DUT_{pins.CONTROLLER_SW_EN}"
    assert by_net["VIN_LDO"] == f"DUT_{pins.CONTROLLER_VIN_LDO}"
    assert by_net["LIGHT_RAW"] == f"DUT_{pins.CONTROLLER_LIGHT}"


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


def test_tool_constants_match_the_firmware() -> None:
    assert constants.BOARDS == boards.KINDS
    assert constants.BOARD_FILE == boards.SELECTION_FILE
    assert constants.FLASH_SIZE == image.MAX_SIZE
    assert constants.PLACEHOLDERS == (wifi.PLACEHOLDER_SSID, wifi.PLACEHOLDER_PASSWORD)


def test_placeholder_wifi_is_detected(tmp_path: pathlib.Path) -> None:
    config = tmp_path / "wifi_config.py"
    for ssid, password, expected in (("YOUR_WIFI_SSID", "secret", True), ("net", "YOUR_WIFI_PASSWORD", True),
                                     ("net", "secret", False)):
        config.write_text(f"SSID = {ssid!r}\nPASSWORD = {password!r}\n", encoding="utf-8")
        assert deploy.has_placeholder_wifi(config) is expected


def test_missing_wifi_config_counts_as_placeholder(tmp_path: pathlib.Path) -> None:
    assert deploy.has_placeholder_wifi(tmp_path / "wifi_config.py")
    assert deploy.has_placeholder_wifi(_JIG_DIR / "jig_firmware" / constants.WIFI_EXAMPLE_NAME)


@pytest.mark.parametrize("content", [
    b'SSID = "net"\nPASSWORD = "hunter2\n', b'SSID = "net"\nPASSWORD = hunter2\n', b'SSID = "net"\n',
    b'\xef\xbb\xbfSSID = "net"\nPASSWORD = "hunter2"\n', 'SSID = "net"\nPASSWORD = "hunter2"\n'.encode("utf-16")])
def test_an_unusable_wifi_config_is_refused_without_quoting_it(tmp_path: pathlib.Path, content: bytes) -> None:
    config = tmp_path / "wifi_config.py"
    config.write_bytes(content)
    with pytest.raises(ValueError, match="wifi_config.py") as caught:
        deploy.has_placeholder_wifi(config)
    shown = "".join(traceback.format_exception(caught.value))
    assert "hunter2" not in shown and "PASSWORD = " not in shown


def test_jig_runs_without_wifi_config(tmp_path: pathlib.Path) -> None:
    package = tmp_path / "jig_firmware"
    package.mkdir()
    for name in ("__init__.py", "wifi.py"):
        shutil.copyfile(_JIG_DIR / "jig_firmware" / name, package / name)
    script = "from jig_firmware import wifi; assert wifi.SSID == wifi.PLACEHOLDER_SSID"
    subprocess.run([sys.executable, "-c", script], cwd=tmp_path, check=True)
    # On the Pico the file is at the root, outside the program slot.
    for unusable in ('SSID = "net"\n', 'SSID = "net'):
        (tmp_path / "wifi_config.py").write_text(unusable, encoding="utf-8")
        subprocess.run([sys.executable, "-B", "-c", script], cwd=tmp_path, check=True)
    (tmp_path / "wifi_config.py").write_text('SSID = "net"\nPASSWORD = "secret"\n', encoding="utf-8")
    script = "from jig_firmware import wifi; assert (wifi.SSID, wifi.PASSWORD) == ('net', 'secret')"
    subprocess.run([sys.executable, "-c", script], cwd=tmp_path, check=True)


#### Images and keys ####

def test_marker_checks(tmp_path: pathlib.Path) -> None:
    for kind, data in _IMAGES.items():
        assert images.kind_of(data) == kind
    assert images.kind_of(b"no marker") is None
    assert images.kind_of(_IMAGES["driver"] * 2) is None
    assert images.kind_of(_IMAGES["driver"] + _IMAGES["controller"]) is None
    assert images.kind_of(b"LCTFW:toaster;") is None

    path = tmp_path / "image.bin"
    for content in (b"", b"no marker", _IMAGES["controller"], _IMAGES["driver"] + bytes(constants.FLASH_SIZE)):
        path.write_bytes(content)
        with pytest.raises(images.ImageError):
            images.load(path, "driver")
    path.write_bytes(_IMAGES["driver"])
    assert images.load(path, "driver") == _IMAGES["driver"]
    with pytest.raises(images.ImageError, match="cannot read"):
        images.load(tmp_path / "absent.hex", "driver")


def test_build_falls_back_to_the_shipped_image(tmp_path: pathlib.Path) -> None:
    layout = models.Layout(jig_dir=tmp_path / "test_jig")
    path = layout.prebuilt_image("controller")
    path.parent.mkdir(parents=True)
    path.write_bytes(_IMAGES["controller"])
    assert images.build(layout, "controller") == _IMAGES["controller"]


def test_key_is_created_kept_and_rotated(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "local" / "jig_key.txt"
    with pytest.raises(keys.KeyFileError):
        keys.read_key(path)
    assert keys.ensure_key(path) == models.KeyAction.CREATED
    first = path.read_bytes()
    assert len(first) == 64 and keys.read_key(path) == bytes.fromhex(first.decode())
    assert keys.ensure_key(path) == models.KeyAction.KEPT and path.read_bytes() == first
    assert keys.ensure_key(path, rotate=True) == models.KeyAction.ROTATED and path.read_bytes() == first
    keys.commit_key(path)
    assert path.read_bytes() != first and keys.key_to_install(path) == path
    path.write_text("garbage", encoding="ascii")
    with pytest.raises(keys.KeyFileError):
        keys.ensure_key(path)


#### deploy.py, always on a copy of the jig folder ####

def _jig_copy(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> models.Layout:
    """The jig folder without the user's private files, with fake WiFi settings and fake images."""
    layout = models.Layout(jig_dir=tmp_path / "firmware" / "test_jig")
    private = shutil.ignore_patterns("__pycache__", constants.WIFI_CONFIG_NAME, constants.LOCAL_DIR, "build")
    shutil.copytree(_JIG_DIR, layout.jig_dir, ignore=private)
    layout.wifi_config.write_text(f'SSID = "net"\nPASSWORD = "{_FAKE_PASSWORD}"\n', encoding="utf-8")

    def build(built_layout: models.Layout, board: str) -> bytes:
        return _IMAGES[board]

    monkeypatch.setattr(constants, "JIG_DIR", layout.jig_dir)
    monkeypatch.setattr(images, "build", build)
    return layout


def _files(folder: pathlib.Path) -> dict[str, bytes]:
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def _assert_no_secrets(files: dict[str, bytes], key_hex: bytes) -> None:
    for name, content in files.items():
        assert pathlib.PurePosixPath(name).name not in constants.NEVER_STAGED or name == constants.BOARD_FILE
        assert "local" not in pathlib.PurePosixPath(name).parts
        assert _FAKE_PASSWORD.encode() not in content and key_hex not in content
        assert bytes.fromhex(key_hex.decode()) not in content


def _no_copy(command: list[str], stage_dir: pathlib.Path) -> None:
    pytest.fail(f"no device may be touched: {command} in {stage_dir}")


def test_dry_run_stages_without_creating_a_key(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path,
                                               capsys: pytest.CaptureFixture[str]) -> None:
    layout = _jig_copy(tmp_path, monkeypatch)
    monkeypatch.setattr(deploy, "copy_to_pico", _no_copy)

    assert deploy.main(["--dry-run", "--rotate-key"]) == 0

    assert not layout.local_dir.exists()
    staged = _files(layout.build_dir)
    assert {"main.py", "app_a/jig_firmware/app.py", "app_a/jig_firmware/checks/outputs.py",
            "app_a/jig_firmware/version.py", "images/driver.bin", "images/controller.bin"} <= set(staged)
    assert all(name == "main.py" or name.startswith(("app_a/jig_firmware/", "images/")) for name in staged)
    assert not any(name.endswith((".pyi", ".example")) for name in staged)
    assert staged["images/controller.bin"] == _IMAGES["controller"]
    output = capsys.readouterr().out
    assert f"{len(_IMAGES['driver'])} bytes, CRC32 {binascii.crc32(_IMAGES['driver']):08X}" in output


def test_deploy_copies_the_key_without_ever_showing_it(
        monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str],
        caplog: pytest.LogCaptureFixture) -> None:
    layout = _jig_copy(tmp_path, monkeypatch)
    commands: list[list[str]] = []

    def copy(command: list[str], stage_dir: pathlib.Path) -> None:
        assert stage_dir == layout.build_dir
        commands.append(command)

    def found(name: str) -> object:
        return name

    monkeypatch.setattr(deploy, "copy_to_pico", copy)
    monkeypatch.setattr(deploy.importlib.util, "find_spec", found)
    caplog.set_level(logging.DEBUG)

    shown = ""
    key_texts: list[str] = []
    for arguments in ([], [], ["--rotate-key", "--board", "controller", "--keep-images"]):
        assert deploy.main(arguments) == 0
        key_texts.append(layout.key_file.read_text(encoding="ascii"))
        captured = capsys.readouterr()
        shown += captured.out + captured.err
        _assert_no_secrets(_files(layout.build_dir), key_texts[-1].encode())

    assert key_texts[0] == key_texts[1] != key_texts[2]
    assert "(created)" in shown and "(kept)" in shown and "(rotated)" in shown
    everything = shown + caplog.text + " ".join(" ".join(command) for command in commands)
    assert not any(text in everything for text in [*key_texts, _FAKE_PASSWORD])

    first, _, last = (" ".join(command) for command in commands)
    assert f"cp {layout.key_file} :jig_key.txt" in first and f"cp {layout.wifi_config} :wifi_config.py" in first
    assert "cp -r images :" in first and "board.txt" not in first
    assert "cp -r images :" not in last and "cp board.txt :board.txt" in last
    assert _files(layout.build_dir)["board.txt"] == b"controller"


def test_deploy_without_wifi_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    layout = _jig_copy(tmp_path, monkeypatch)
    layout.wifi_config.unlink()

    def build(built_layout: models.Layout, board: str) -> bytes:
        pytest.fail("must refuse before building")

    with monkeypatch.context() as patch:
        patch.setattr(images, "build", build)
        with pytest.raises(SystemExit, match="placeholder"):
            deploy.main(["--dry-run"])
    assert deploy.main(["--dry-run", "--no-wifi"]) == 0


def test_a_failed_build_deploys_nothing(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    layout = _jig_copy(tmp_path, monkeypatch)

    def build(built_layout: models.Layout, board: str) -> bytes:
        raise images.ImageError("the build failed")

    monkeypatch.setattr(images, "build", build)
    monkeypatch.setattr(deploy, "copy_to_pico", _no_copy)
    with pytest.raises(SystemExit, match="Nothing was deployed"):
        deploy.main(["--dry-run"])
    assert not layout.local_dir.exists()


def test_release_never_contains_credentials(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    layout = _jig_copy(tmp_path, monkeypatch)
    keys.ensure_key(layout.key_file)
    key_hex = layout.key_file.read_bytes()
    layout.host_file.write_text("10.0.0.9", encoding="utf-8")
    for stray in (layout.tools_dir / "jig_key.txt", layout.package_dir / "checks" / "wifi_config.py"):
        stray.write_text(f"SECRET = {_FAKE_PASSWORD!r}", encoding="utf-8")

    release_dir = tmp_path / "release"
    assert deploy.main(["--release-dir", str(release_dir)]) == 0

    released = _files(release_dir)
    _assert_no_secrets(released, key_hex)
    assert {"main.py", "tools/deploy.py", "tools/jig.py", "tools/pico_prepare.py", "tools/jig_tools/client.py",
            "jig_firmware/app.py", "jig_firmware/wifi_config.py.example", "images/driver.bin",
            "images/controller.bin"} <= set(released)

    # The extracted release stages again from its shipped images and keeps the project version.
    extracted = models.Layout(jig_dir=release_dir)
    version = staging.program_files(extracted)["jig_firmware/version.py"]
    assert version == staging.program_files(layout)["jig_firmware/version.py"]


def test_release_refuses_a_folder_that_holds_the_jig(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    layout = _jig_copy(tmp_path, monkeypatch)
    with pytest.raises(SystemExit, match="cannot be used"):
        deploy.main(["--release-dir", str(layout.jig_dir.parent)])
    assert layout.wifi_config.is_file()


def test_program_id_follows_the_sources(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    layout = _jig_copy(tmp_path, monkeypatch)
    before = staging.program_id(staging.program_files(layout))
    assert f'ID = "{before}"'.encode() in staging.program_files(layout)["jig_firmware/version.py"]
    (layout.package_dir / "limits.py").write_text("X = 1\n", encoding="utf-8")
    assert staging.program_id(staging.program_files(layout)) != before


def test_mpremote_command() -> None:
    command = deploy.mpremote_command("COM9")
    assert command[1:5] == ["-m", "mpremote", "connect", "COM9"]
    assert command[5] == "run" and command[6].endswith("pico_prepare.py")
    assert command[-1] == "reset" and "connect" not in deploy.mpremote_command(None)


def test_pico_prepare_removes_the_program_and_nothing_else(monkeypatch: pytest.MonkeyPatch,
                                                           tmp_path: pathlib.Path) -> None:
    kept = ("images/driver.bin", "jig_key.txt", "wifi_config.py", "board.txt", "main.py")
    removed = ("app_a/jig_firmware/app.py", "app_b/jig_firmware/checks/x.py", "jig_firmware/app.py",
               "driver_image.bin", "boot_state.txt")
    for name in (*kept, *removed):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(name, encoding="utf-8")
    monkeypatch.setitem(sys.modules, "machine", types.ModuleType("machine"))
    monkeypatch.chdir(tmp_path)

    runpy.run_path(str(_JIG_DIR / "tools" / "pico_prepare.py"))

    assert sorted(_files(tmp_path)) == sorted(kept)


@pytest.mark.parametrize("earlier", [
    # Version 1.0.1: the program at the root, with the WiFi settings inside the package.
    ("main.py", "jig_firmware/app.py", "jig_firmware/checks/outputs.py", "jig_firmware/wifi_config.py",
     "driver_image.bin"),
    # After an update over the network, with an interrupted write of the state.
    ("main.py", "app_a/jig_firmware/app.py", "app_b/jig_firmware/app.py", "app_b/jig_firmware/app.py.new",
     "boot_state.txt", "boot_state.txt.new"),
])
def test_a_usb_deploy_leaves_only_slot_a(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path,
                                         earlier: tuple[str, ...]) -> None:
    layout = _jig_copy(tmp_path, monkeypatch)
    pico = tmp_path / "pico"
    for name in earlier:
        (pico / name).parent.mkdir(parents=True, exist_ok=True)
        (pico / name).write_text("earlier", encoding="utf-8")
    staging.stage_pico(layout, layout.build_dir, {})
    monkeypatch.setitem(sys.modules, "machine", types.ModuleType("machine"))
    monkeypatch.chdir(pico)

    # What mpremote does with the steps of deploy.py: the script, then the copies.
    runpy.run_path(str(_JIG_DIR / "tools" / "pico_prepare.py"))
    shutil.copytree(layout.build_dir, pico, dirs_exist_ok=True)

    assert _files(pico) == _files(layout.build_dir)
    assert all(name == "main.py" or name.startswith("app_a/") for name in _files(pico))


def test_a_failed_rotation_keeps_the_old_key(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path,
                                            capsys: pytest.CaptureFixture[str]) -> None:
    layout = _jig_copy(tmp_path, monkeypatch)
    keys.ensure_key(layout.key_file)
    old = layout.key_file.read_bytes()
    pending = layout.local_dir / "jig_key.txt.new"
    copied: list[bytes] = []
    working = [False]

    def copy(command: list[str], stage_dir: pathlib.Path) -> None:
        source = command[command.index(":jig_key.txt") - 1]
        copied.append(pathlib.Path(source).read_bytes())
        # Nothing on the PC changes before the Pico has the key.
        assert layout.key_file.read_bytes() == old
        if not working[0]:
            raise SystemExit("mpremote failed")

    monkeypatch.setattr(deploy, "copy_to_pico", copy)
    def found(name: str) -> object:
        return name

    monkeypatch.setattr(deploy.importlib.util, "find_spec", found)

    with pytest.raises(SystemExit) as failure:
        deploy.main(["--rotate-key"])
    assert layout.key_file.read_bytes() == old and pending.read_bytes() == copied[0] != old
    message = str(failure.value)
    assert "old key" in message and "jig_key.txt.new" in message
    assert copied[0].decode() not in message + capsys.readouterr().out

    # The next deploy, without asking for it again, finishes the rotation with the same new key.
    working[0] = True
    assert deploy.main([]) == 0
    assert copied[1] == copied[0] == layout.key_file.read_bytes() and not pending.exists()
    assert "(rotated)" in capsys.readouterr().out


def test_a_damaged_leftover_key_is_not_used(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    path = tmp_path / "local" / "jig_key.txt"
    keys.ensure_key(path)
    old = path.read_bytes()
    pending = path.with_name("jig_key.txt.new")
    pending.write_bytes(b"half a k")
    assert keys.ensure_key(path) == models.KeyAction.KEPT
    assert not pending.exists() and path.read_bytes() == old
    assert "jig_key.txt.new" in (_JIG_DIR.parents[1] / ".gitignore").read_text(encoding="utf-8")


@pytest.mark.parametrize("folder", ["foreign", "tools", "local", "jig_firmware/checks", "foreign inside a stage"])
def test_release_dir_does_not_empty_other_folders(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path,
                                                  folder: str) -> None:
    layout = _jig_copy(tmp_path, monkeypatch)
    if folder.startswith("foreign"):
        target = tmp_path / "documents"
        if folder == "foreign inside a stage":
            assert deploy.main(["--release-dir", str(target)]) == 0
        kept = target / "local" / "jig_key.txt"
    else:
        target = layout.jig_dir / folder
        kept = target / "notes.txt"
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_text("mine", encoding="utf-8")

    with pytest.raises(SystemExit, match="cannot be used|is not empty"):
        deploy.main(["--release-dir", str(target)])
    assert kept.read_text(encoding="utf-8") == "mine"


def test_release_dir_may_be_empty_or_an_earlier_stage(monkeypatch: pytest.MonkeyPatch,
                                                      tmp_path: pathlib.Path) -> None:
    layout = _jig_copy(tmp_path, monkeypatch)
    target = tmp_path / "release"
    target.mkdir()
    for folder in (target, target, layout.build_dir, layout.build_dir):
        assert deploy.main(["--release-dir", str(folder)]) == 0


def _device_files() -> list[pathlib.Path]:
    package = sorted((_JIG_DIR / "jig_firmware").rglob("*.py"))
    return [_JIG_DIR / "main.py", *(path for path in package if path.name != constants.WIFI_CONFIG_NAME)]


def _wsl_path(path: pathlib.Path) -> str:
    return f"/mnt/{path.drive[0].lower()}{path.as_posix()[2:]}"


def test_device_files_compile_with_mpy_cross() -> None:
    if shutil.which("wsl") is None or not _MPY_CROSS.exists():
        pytest.skip("WSL or mpy-cross is not available")
    for source in [*_device_files(), _JIG_DIR / "tools" / "pico_prepare.py"]:
        command = ["wsl", "-d", "Ubuntu", _wsl_path(_MPY_CROSS), "-o", "/dev/null", _wsl_path(source)]
        completed = subprocess.run(command, capture_output=True, text=True)
        assert completed.returncode == 0, f"{source.name}: {completed.stdout}{completed.stderr}"


def test_device_files_do_not_import_desktop_modules() -> None:
    forbidden = re.compile(r"^\s*(?:import|from) (typing|dataclasses|enum|pydantic|__future__)\b", re.MULTILINE)
    for path in _device_files():
        for match in forbidden.finditer(path.read_text(encoding="utf-8")):
            # typing is allowed only inside a TYPE_CHECKING block, which never runs on the Pico.
            assert match.group(0).startswith(" "), f"{path.name} imports {match.group(1)}"
