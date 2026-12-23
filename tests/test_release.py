"""Tests of the release packaging, on small fake project trees: no real outputs and no avr-gcc are needed."""

import hashlib
import pathlib
import zipfile

import deploy
import pydantic
import pytest

from lit_card_tray.release import build, generators, instructions, manifest, models

_VERSION = "1.2.3"
_INTERPRETER_ARGUMENTS = 2
"""The leading ``<python> -m`` of the deploy script's command."""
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
firmware/test_jig/driver_image.bin
firmware/test_jig/jig_firmware/__init__.py
firmware/test_jig/jig_firmware/checks/power.py
firmware/test_jig/jig_firmware/wifi_config.py.example
firmware/test_jig/main.py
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
print/jig/test_jig_spacer.stl
print/stl/controller_tray_back_body.stl
print/stl/controller_tray_front_body.stl
print/stl/tray_back_body.stl
print/stl/tray_back_light_pipes.stl
print/stl/tray_front_body.stl
print/stl/tray_front_light_pipes.stl
""".split()
_STAGED_FILES = (
    "main.py",
    "driver_image.bin",
    "jig_firmware/__init__.py",
    "jig_firmware/checks/power.py",
    "jig_firmware/wifi_config.py.example",
)


def test_archive_holds_exactly_the_allowed_files(tmp_path: pathlib.Path) -> None:
    _make_project(tmp_path)
    for unwanted in ("stl/tray.3mf", "pcb/led_board/led_board.kicad_pcb", "firmware/build/main.o"):
        _write(tmp_path / unwanted)

    result = _build(tmp_path)

    with zipfile.ZipFile(result.archive) as archive:
        assert archive.namelist() == [_TOP + name for name in _EXPECTED_ENTRIES]
    assert result.archive == tmp_path / "dist" / f"lit-card-tray-{_VERSION}.zip"


def test_every_missing_and_empty_source_is_reported(tmp_path: pathlib.Path) -> None:
    _make_project(tmp_path)
    (tmp_path / "stl" / "tray_back_body.stl").unlink()
    (tmp_path / "jig" / "test_jig_spacer.stl").unlink()
    (tmp_path / "pcb" / "led_board" / "cpl_jlcpcb.csv").write_bytes(b"")

    with pytest.raises(build.ReleaseError) as failure:
        _build(tmp_path)

    message = str(failure.value)
    assert "missing: stl/tray_back_body.stl (generate it with: python -m lit_card_tray.mechanical.build)" in message
    assert "missing: jig/test_jig_spacer.stl (generate it with: python -m lit_card_tray.jig.build)" in message
    assert "empty: pcb/led_board/cpl_jlcpcb.csv (generate it with: python -m lit_card_tray.pcb.build led_board)" in message
    assert not (tmp_path / "dist").exists()


@pytest.mark.parametrize("name", ["jig_firmware/wifi_config.py", "jig_firmware/micropython.uf2"])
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


def test_readme_names_the_version_and_the_deploy_copy_command(tmp_path: pathlib.Path) -> None:
    _make_project(tmp_path)
    result = _build(tmp_path)
    with zipfile.ZipFile(result.archive) as archive:
        readme = archive.read(_TOP + "README.txt").decode("utf-8")

    assert f"release {_VERSION}" in readme
    assert readme == instructions.render(_VERSION, manifest.FIRMWARE_HEX_NAME, manifest.CONTROLLER_HEX_NAME)
    copy_command = deploy.mpremote_command(None)[_INTERPRETER_ARGUMENTS:]
    assert " ".join(copy_command) in readme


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
