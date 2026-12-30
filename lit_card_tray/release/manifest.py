"""The allowlist of the release: every file that may be packaged, apart from extra licence texts and the jig firmware."""

from lit_card_tray import constants
from lit_card_tray.bevel_jig import build as bevel_jig_build
from lit_card_tray.bevel_jig import models as bevel_jig_models
from lit_card_tray.dividers import plan
from lit_card_tray.release import models

LICENSE_DIR: str = "LICENSES"
"""Folder of the licence texts; every ``*.txt`` in it is packaged."""

CHANGELOG_NAME: str = "CHANGELOG.md"
"""List of the changes between releases, at the project root and at the top of the archive."""

FIRMWARE_HEX_NAME: str = "driver_board_firmware.hex"
"""Flash image of the driver board."""

CONTROLLER_HEX_NAME: str = "controller_firmware.hex"
"""Flash image of the controller board."""

JIG_STAGE_DESTINATION: str = "firmware/test_jig"
"""Folder of the archive that receives the staged jig firmware."""

JIG_PACKAGE_NAME: str = "jig_firmware"
"""Package folder in the staged jig firmware."""

JIG_TOOLS_NAME: str = "tools"
"""Folder of the PC tools in the staged jig firmware."""

JIG_IMAGE_NAMES: tuple[str, ...] = ("driver.bin", "controller.bin")
"""Flash images of the two boards that the jig programs, in ``images/`` of the staged jig firmware."""

JIG_REQUIRED_FILES: tuple[str, ...] = (
    "main.py",
    *(f"images/{name}" for name in JIG_IMAGE_NAMES),
    f"{JIG_PACKAGE_NAME}/wifi_config.py.example",
    f"{JIG_TOOLS_NAME}/deploy.py",
    f"{JIG_TOOLS_NAME}/jig.py",
)
"""Files that the staged jig firmware must contain."""

_TRAY_COMMAND = "python -m lit_card_tray.mechanical.build"
_SPACER_COMMAND = "python -m lit_card_tray.jig.build"
_SHEET_COMMAND = "python -m lit_card_tray.dividers.build"
_BEVEL_JIG_COMMAND = "python -m lit_card_tray.bevel_jig.build"
_SOLDER_JIG_COMMAND = "python -m lit_card_tray.solder_jig.build"
_BOARD_COMMAND = "python -m lit_card_tray.pcb.build"
_FIRMWARE_COMMAND = "python firmware/tools/build.py"
_CONTROLLER_FIRMWARE_COMMAND = "python firmware/controller/tools/build.py"

_LICENSE_NAMES = ("GPL-3.0-or-later.txt", "CERN-OHL-S-2.0.txt", "CC-BY-SA-4.0.txt", "AVR-LibC.txt")
_TRAY_STL_NAMES = ("tray_back_body.stl", "tray_front_body.stl")
_CONTROLLER_TRAY_STL_NAMES = (
    "controller_tray_back_body.stl", "controller_tray_middle_body.stl", "controller_tray_front_body.stl")
_ASSEMBLED_BOARDS = ("led_board", "driver_board", "controller_board")
_ASSEMBLED_BOARD_FILES = ("bom_jlcpcb.csv", "cpl_jlcpcb.csv", "fabrication_notes.txt")
_JIG_BOARD_FILES = ("test_jig_gerbers.zip", "bom_digikey.csv", "fabrication_notes.md", "jig_pinout.md")


def release_items() -> list[models.ReleaseItem]:
    """Every allowed file with a fixed name."""
    return [
        *_license_items(), _changelog_item(), *_print_items(), *_sheet_items(), *_bevel_jig_items(), *_board_items(),
        *_firmware_items()]


###### PRIVATE #######

def _license_items() -> list[models.ReleaseItem]:
    names = ["LICENSE", *(f"{LICENSE_DIR}/{name}" for name in _LICENSE_NAMES)]
    return [models.ReleaseItem(source=name, destination=name) for name in names]


def _changelog_item() -> models.ReleaseItem:
    return models.ReleaseItem(source=CHANGELOG_NAME, destination=CHANGELOG_NAME)


def _print_items() -> list[models.ReleaseItem]:
    tray = [
        models.ReleaseItem(
            source=f"mechanical/stl/{name}", destination=f"print/stl/{name}", generator=_TRAY_COMMAND)
        for name in (*_TRAY_STL_NAMES, *_CONTROLLER_TRAY_STL_NAMES)
    ]
    spacer = models.ReleaseItem(
        source="mechanical/jig/test_jig_spacer.stl",
        destination="print/jig/test_jig_spacer.stl",
        generator=_SPACER_COMMAND,
    )
    solder_jig = models.ReleaseItem(
        source=f"mechanical/stl/{constants.SOLDER_JIG_NAME}.stl",
        destination=f"print/solder_jig/{constants.SOLDER_JIG_NAME}.stl",
        generator=_SOLDER_JIG_COMMAND,
    )
    return [*tray, spacer, solder_jig]


def _sheet_items() -> list[models.ReleaseItem]:
    """The laser cutting drawings of the acrylic divider sheets."""
    return [
        models.ReleaseItem(
            source=f"mechanical/{constants.DIVIDER_DXF_DIR}/{drawing.file_name}",
            destination=f"laser/{drawing.file_name}",
            generator=_SHEET_COMMAND,
        )
        for drawing in plan.build_plan().drawings
    ]


def _bevel_jig_items() -> list[models.ReleaseItem]:
    """The printed parts of the jig that bevels the sheets."""
    return [
        models.ReleaseItem(
            source=f"mechanical/stl/{bevel_jig_build.stl_name(part)}",
            destination=f"print/bevel_jig/{bevel_jig_build.stl_name(part)}",
            generator=_BEVEL_JIG_COMMAND,
        )
        for part in bevel_jig_models.Part
    ]


def _board_items() -> list[models.ReleaseItem]:
    files: dict[str, tuple[str, ...]] = {
        board: (f"{board}_gerbers.zip", *_ASSEMBLED_BOARD_FILES) for board in _ASSEMBLED_BOARDS}
    files["test_jig"] = _JIG_BOARD_FILES
    return [
        models.ReleaseItem(
            source=f"pcb/{board}/{name}", destination=f"pcb/{board}/{name}", generator=f"{_BOARD_COMMAND} {board}")
        for board, names in files.items()
        for name in names
    ]


def _firmware_items() -> list[models.ReleaseItem]:
    driver = models.ReleaseItem(
        source=f"firmware/build/{FIRMWARE_HEX_NAME}",
        destination=f"firmware/driver_board/{FIRMWARE_HEX_NAME}",
        generator=_FIRMWARE_COMMAND,
    )
    controller = models.ReleaseItem(
        source=f"firmware/controller/build/{CONTROLLER_HEX_NAME}",
        destination=f"firmware/controller_board/{CONTROLLER_HEX_NAME}",
        generator=_CONTROLLER_FIRMWARE_COMMAND,
    )
    return [driver, controller]
