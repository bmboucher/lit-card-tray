"""Tests of the release packaging, on small fake project trees: no real outputs and no avr-gcc are needed."""

import hashlib
import pathlib
import shutil
import subprocess
import sys
import zipfile

import deploy
import pydantic
import pytest

from jig_tools import constants as jig_constants
from lit_card_tray.dividers import plan
from lit_card_tray.release import build, generators, instructions, manifest, models

_VERSION = "1.2.3"
_JIG_DIR = pathlib.Path(__file__).resolve().parent.parent / "firmware" / "test_jig"
_FAKE_KEY = "0123456789abcdef" * 4
_FAKE_PASSWORD = "hunter2-wifi"
_TOP = f"lit-card-tray-{_VERSION}/"
_EXPECTED_ENTRIES = """
CHANGELOG.md
LICENSE
LICENSES/AVR-LibC.txt
LICENSES/CC-BY-SA-4.0.txt
LICENSES/CERN-OHL-S-2.0.txt
LICENSES/Extra.txt
LICENSES/GPL-3.0-or-later.txt
README.txt
firmware/controller_board/controller_firmware.hex
firmware/driver_board/driver_board_firmware.hex
firmware/test_jig/images/controller.bin
firmware/test_jig/images/driver.bin
firmware/test_jig/jig_firmware/__init__.py
firmware/test_jig/jig_firmware/checks/power.py
firmware/test_jig/jig_firmware/wifi_config.py.example
firmware/test_jig/main.py
firmware/test_jig/tools/deploy.py
firmware/test_jig/tools/jig.py
laser/divider_bevel_blank.dxf
laser/divider_matt_band_10mm.dxf
laser/divider_matt_band_6mm.dxf
pcb/controller_board/bom_jlcpcb.csv
pcb/controller_board/controller_board_gerbers.zip
pcb/controller_board/cpl_jlcpcb.csv
pcb/controller_board/fabrication_notes.txt
pcb/driver_board/bom_jlcpcb.csv
pcb/driver_board/cpl_jlcpcb.csv
pcb/driver_board/driver_board_gerbers.zip
pcb/driver_board/fabrication_notes.txt
pcb/led_board/bom_jlcpcb.csv
pcb/led_board/cpl_jlcpcb.csv
pcb/led_board/fabrication_notes.txt
pcb/led_board/led_board_gerbers.zip
pcb/test_jig/bom_digikey.csv
pcb/test_jig/fabrication_notes.md
pcb/test_jig/jig_pinout.md
pcb/test_jig/test_jig_gerbers.zip
print/bevel_jig/bevel_jig_base.stl
print/bevel_jig/bevel_jig_carrier.stl
print/bevel_jig/bevel_jig_spring_bar.stl
print/bevel_jig/bevel_jig_stop_bar_coarse.stl
print/bevel_jig/bevel_jig_stop_bar_coarse_text.stl
print/bevel_jig/bevel_jig_stop_bar_fine.stl
print/bevel_jig/bevel_jig_stop_bar_fine_text.stl
print/jig/test_jig_spacer.stl
print/solder_jig/solder_jig.stl
print/stl/controller_tray_back_body.stl
print/stl/controller_tray_front_body.stl
print/stl/controller_tray_middle_body.stl
print/stl/tray_back_body.stl
print/stl/tray_front_body.stl
""".split()
_STAGED_FILES = (
    "main.py",
    "images/driver.bin",
    "images/controller.bin",
    "tools/deploy.py",
    "tools/jig.py",
    "jig_firmware/__init__.py",
    "jig_firmware/checks/power.py",
    "jig_firmware/wifi_config.py.example",
)


def test_archive_holds_exactly_the_allowed_files(tmp_path: pathlib.Path) -> None:
    _make_project(tmp_path)
    for unwanted in ("mechanical/stl/tray.3mf", "pcb/led_board/led_board.kicad_pcb", "firmware/build/main.o"):
        _write(tmp_path / unwanted)

    result = _build(tmp_path)

    with zipfile.ZipFile(result.archive) as archive:
        assert archive.namelist() == [_TOP + name for name in _EXPECTED_ENTRIES]
    assert result.archive == tmp_path / "dist" / f"lit-card-tray-{_VERSION}.zip"


def test_every_missing_and_empty_source_is_reported(tmp_path: pathlib.Path) -> None:
    _make_project(tmp_path)
    (tmp_path / "mechanical" / "stl" / "tray_back_body.stl").unlink()
    (tmp_path / "mechanical" / "jig" / "test_jig_spacer.stl").unlink()
    (tmp_path / "pcb" / "led_board" / "cpl_jlcpcb.csv").write_bytes(b"")

    with pytest.raises(build.ReleaseError) as failure:
        _build(tmp_path)

    message = str(failure.value)
    assert (
        "missing: mechanical/stl/tray_back_body.stl (generate it with: python -m lit_card_tray.mechanical.build)"
    ) in message
    assert (
        "missing: mechanical/jig/test_jig_spacer.stl (generate it with: python -m lit_card_tray.jig.build)"
    ) in message
    assert "empty: pcb/led_board/cpl_jlcpcb.csv (generate it with: python -m lit_card_tray.pcb.build led_board)" in message
    assert not (tmp_path / "dist").exists()


@pytest.mark.parametrize("name", [
    "jig_firmware/wifi_config.py", "jig_firmware/micropython.uf2", "jig_key.txt", "local/jig_key.txt",
    "local/notes.py", "tools/jig_host.txt", "board.txt", "tools/firmware.bin",
])
def test_forbidden_staged_files_are_rejected(tmp_path: pathlib.Path, name: str) -> None:
    _make_project(tmp_path)

    def stage_with_extra(project_root: pathlib.Path, stage_dir: pathlib.Path) -> None:
        _fake_stage(project_root, stage_dir)
        _write(stage_dir / name)

    with pytest.raises(build.ReleaseError, match=f"must not be published: firmware/test_jig/{name}"):
        build.build_release(models.ReleaseOptions(version=_VERSION), tmp_path, stage_with_extra, _fake_firmware)
    assert not (tmp_path / "dist").exists()


def test_staging_failure_is_reported_with_the_other_problems(tmp_path: pathlib.Path) -> None:
    _make_project(tmp_path)
    (tmp_path / "LICENSE").unlink()

    def failing_stage(project_root: pathlib.Path, stage_dir: pathlib.Path) -> None:
        raise generators.GeneratorError("no avr-gcc")

    with pytest.raises(build.ReleaseError) as failure:
        build.build_release(models.ReleaseOptions(version=_VERSION), tmp_path, failing_stage, _fake_firmware)
    assert "no avr-gcc" in str(failure.value)
    assert "missing: LICENSE" in str(failure.value)


def test_a_failing_controller_firmware_build_is_reported(tmp_path: pathlib.Path) -> None:
    _make_project(tmp_path)

    def failing_build(project_root: pathlib.Path) -> None:
        raise generators.GeneratorError("no avr-gcc")

    with pytest.raises(build.ReleaseError, match="controller firmware could not be built: no avr-gcc"):
        build.build_release(models.ReleaseOptions(version=_VERSION), tmp_path, _fake_stage, failing_build)
    assert not (tmp_path / "dist").exists()


def test_identical_inputs_give_identical_bytes_and_a_correct_checksum(tmp_path: pathlib.Path) -> None:
    contents: list[bytes] = []
    for folder in (tmp_path / "first", tmp_path / "second"):
        _make_project(folder)
        result = _build(folder)
        contents.append(result.archive.read_bytes())

        digest = hashlib.sha256(contents[-1]).hexdigest()
        assert result.digest == digest
        assert result.checksum.name == f"{result.archive.name}.sha256"
        assert result.checksum.read_bytes() == f"{digest}  {result.archive.name}\n".encode("ascii")
        assert sorted(path.name for path in result.archive.parent.iterdir()) == [
            result.archive.name, result.checksum.name]
    assert contents[0] == contents[1]


@pytest.mark.parametrize("version", ["1.0.0", "0.12.3-rc1", "2.0.0-beta.2"])
def test_valid_versions(version: str) -> None:
    assert models.ReleaseOptions(version=version).version == version


@pytest.mark.parametrize("version", ["", "1.0", "v1.0.0", "1.0.0-", "1.0.0/..", "1.0.0 ", "1.0.0\n"])
def test_invalid_versions(version: str) -> None:
    with pytest.raises(pydantic.ValidationError):
        models.ReleaseOptions(version=version)


def test_readme_names_the_version_and_the_deploy_script(tmp_path: pathlib.Path) -> None:
    _make_project(tmp_path)
    result = _build(tmp_path)
    with zipfile.ZipFile(result.archive) as archive:
        readme = archive.read(_TOP + "README.txt").decode("utf-8")

    assert f"release {_VERSION}" in readme
    assert readme == instructions.render(_VERSION, manifest.FIRMWARE_HEX_NAME, manifest.CONTROLLER_HEX_NAME)
    assert "python tools/deploy.py" in readme


def test_a_staged_release_holds_no_private_file_and_deploys(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A copy of the jig folder without the user's private files, with a fake key, fake WiFi settings and fake images.
    jig_dir = tmp_path / "source" / "firmware" / "test_jig"
    ignored = shutil.ignore_patterns("wifi_config.py", "local", "build", "__pycache__")
    shutil.copytree(_JIG_DIR, jig_dir, ignore=ignored)
    private = {
        "local/jig_key.txt": _FAKE_KEY,
        "local/jig_host.txt": "jig.invalid",
        "jig_firmware/wifi_config.py": f'SSID = "home"\nPASSWORD = "{_FAKE_PASSWORD}"\n',
        **{f"images/{board}.bin": f"LCTFW:{board};" for board in jig_constants.BOARDS},
    }
    for name, content in private.items():
        (jig_dir / name).parent.mkdir(parents=True, exist_ok=True)
        (jig_dir / name).write_text(content, encoding="utf-8")
    monkeypatch.setattr(jig_constants, "JIG_DIR", jig_dir)
    stage_dir = tmp_path / "release"

    assert deploy.main(["--release-dir", str(stage_dir)]) == 0

    staged = {path.relative_to(stage_dir).as_posix(): path for path in stage_dir.rglob("*") if path.is_file()}
    assert set(manifest.JIG_REQUIRED_FILES) <= set(staged)
    for name, path in staged.items():
        assert path.name not in ("wifi_config.py", "jig_key.txt", "jig_host.txt"), name
        assert "local" not in pathlib.PurePosixPath(name).parts, name
        content = path.read_bytes()
        assert _FAKE_KEY.encode() not in content and _FAKE_PASSWORD.encode() not in content, name

    # The release build accepts exactly what was staged.
    project = tmp_path / "project"
    _make_project(project)

    def copy_stage(project_root: pathlib.Path, target: pathlib.Path) -> None:
        shutil.copytree(stage_dir, target, dirs_exist_ok=True)

    result = build.build_release(models.ReleaseOptions(version=_VERSION), project, copy_stage, _fake_firmware)
    with zipfile.ZipFile(result.archive) as archive:
        assert {f"{_TOP}firmware/test_jig/{name}" for name in staged} <= set(archive.namelist())

    # The extracted folder deploys by itself (dry run: no device and no key).
    command = [sys.executable, str(stage_dir / "tools" / "deploy.py"), "--dry-run", "--no-wifi"]
    completed = subprocess.run(command, cwd=stage_dir, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    assert not (stage_dir / "local").exists()
    assert (stage_dir / "build" / "images" / "controller.bin").is_file()


def test_readme_names_the_controller_connectors_of_the_board() -> None:
    readme = " ".join(instructions.render(_VERSION, manifest.FIRMWARE_HEX_NAME, manifest.CONTROLLER_HEX_NAME).split())

    assert "the headers J2 and J3 of the controller board" in readme
    assert "three J5 pads on its back" in readme
    assert "J4 holes" in readme


def test_readme_describes_the_acrylic_sheets_and_one_material() -> None:
    readme = " ".join(instructions.render(_VERSION, manifest.FIRMWARE_HEX_NAME, manifest.CONTROLLER_HEX_NAME).split())

    for drawing in plan.build_plan().drawings:
        assert drawing.file_name in readme
    assert "24 sheets per card tray, 144 for the six card trays" in readme
    assert "63.0 x 57.2 mm" in readme
    assert "light pipe" not in readme
    assert "translucent" not in readme


def test_readme_describes_the_bevel_jig() -> None:
    readme = " ".join(instructions.render(_VERSION, manifest.FIRMWARE_HEX_NAME, manifest.CONTROLLER_HEX_NAME).split())
    assert "seven bevel_jig_*.stl files in print/bevel_jig/" in readme
    assert "25, 30, 35, 40 or 45 degrees" in readme
    assert "8 M2 heat-set inserts" in readme
    assert "COARSE bar and coarse paper first" in readme


def test_the_bevel_jig_files_are_generated_by_its_build() -> None:
    sources = [item for item in manifest.release_items() if "bevel_jig" in item.source]
    assert len(sources) == 7
    assert {item.generator for item in sources} == {"python -m lit_card_tray.bevel_jig.build"}


def test_readme_describes_the_solder_jig() -> None:
    readme = " ".join(instructions.render(_VERSION, manifest.FIRMWARE_HEX_NAME, manifest.CONTROLLER_HEX_NAME).split())
    assert "print/solder_jig/solder_jig.stl, with 8 M2 heat-set inserts" in readme
    assert "Sockets J1 first" in readme


def test_the_solder_jig_is_generated_by_its_build() -> None:
    sources = [item for item in manifest.release_items() if "solder_jig" in item.source]
    assert [item.generator for item in sources] == ["python -m lit_card_tray.solder_jig.build"]


def test_the_drawings_are_named_with_their_generator(tmp_path: pathlib.Path) -> None:
    _make_project(tmp_path)
    (tmp_path / "mechanical" / "dxf" / "divider_bevel_blank.dxf").unlink()

    with pytest.raises(build.ReleaseError) as failure:
        _build(tmp_path)

    assert (
        "missing: mechanical/dxf/divider_bevel_blank.dxf (generate it with: python -m lit_card_tray.dividers.build)"
    ) in str(failure.value)


###### PRIVATE #######

def _write(path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(f"contents of {path.name}".encode("ascii"))


def _make_project(root: pathlib.Path) -> None:
    for item in manifest.release_items():
        _write(root / item.source)
    _write(root / "LICENSES" / "Extra.txt")


def _fake_stage(project_root: pathlib.Path, stage_dir: pathlib.Path) -> None:
    for name in _STAGED_FILES:
        _write(stage_dir / name)


def _fake_firmware(project_root: pathlib.Path) -> None:
    pass


def _build(root: pathlib.Path) -> models.ReleaseResult:
    return build.build_release(models.ReleaseOptions(version=_VERSION), root, _fake_stage, _fake_firmware)
