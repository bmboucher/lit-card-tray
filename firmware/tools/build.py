"""Builds the driver board firmware with avr-gcc directly (no PlatformIO needed).

Run from the project folder: ``python firmware/tools/build.py``. The tools are taken from the folder named by
the environment variable ``AVR_GCC_BIN``, else from the Arduino IDE's AVR toolchain folder.
"""

import os
import pathlib
import subprocess
import sys

import pydantic

FIRMWARE_DIR = pathlib.Path(__file__).resolve().parent.parent
"""The firmware folder."""
SOURCE_DIR = FIRMWARE_DIR / "src"
"""Folder with the C and assembly sources."""
BUILD_DIR = FIRMWARE_DIR / "build"
"""Folder that receives the object files and the .elf, .hex and .lss outputs."""
TOOLCHAIN_ENVIRONMENT_VARIABLE = "AVR_GCC_BIN"
"""Environment variable that names the folder with the AVR tools."""
DEFAULT_TOOLCHAIN_DIR = pathlib.Path(r"C:\Program Files (x86)\Arduino\hardware\tools\avr\bin")
"""Folder used when the environment variable is not set."""
OUTPUT_NAME = "driver_board_firmware"
"""Base name of the output files."""
MCU = "atmega4808"
"""Target device for avr-gcc."""
CPU_CLOCK_HZ = 10_000_000
"""Value of F_CPU. platformio.ini's board_build.f_cpu must be the same value."""
C_FLAGS = (
    f"-mmcu={MCU}", "-Os", "-std=gnu11", "-g", "-Wall", "-Wextra",
    "-ffunction-sections", "-fdata-sections", f"-DF_CPU={CPU_CLOCK_HZ}UL",
)
"""Compiler flags for every source file."""
LINK_FLAGS = (f"-mmcu={MCU}", "-Wl,--gc-sections", "-Wl,--undefined=image_marker")
"""Linker flags. ``--undefined`` keeps the image marker, which nothing refers to."""


class Toolchain(pydantic.BaseModel):
    """Paths of the AVR tools the build runs."""

    gcc: pathlib.Path
    objcopy: pathlib.Path
    objdump: pathlib.Path
    size: pathlib.Path


def main() -> int:
    """Compile, link and write the .elf, .hex and .lss files; returns 0. Any failure exits through ``SystemExit`` with a message instead."""
    toolchain = _find_toolchain()
    BUILD_DIR.mkdir(exist_ok=True)

    objects = [_compile(toolchain, source) for source in _source_files()]
    elf = BUILD_DIR / f"{OUTPUT_NAME}.elf"
    _run([str(toolchain.gcc), *LINK_FLAGS, *map(str, objects), "-o", str(elf)])
    _run([str(toolchain.objcopy), "-O", "ihex", "-R", ".eeprom", "-R", ".fuse", str(elf), str(elf.with_suffix(".hex"))])
    _write_listing(toolchain, elf)
    _run([str(toolchain.size), str(elf)])
    return 0


###### PRIVATE #######

def _find_toolchain() -> Toolchain:
    configured = os.environ.get(TOOLCHAIN_ENVIRONMENT_VARIABLE)
    folder = pathlib.Path(configured) if configured else DEFAULT_TOOLCHAIN_DIR
    toolchain = Toolchain(
        gcc=folder / "avr-gcc.exe",
        objcopy=folder / "avr-objcopy.exe",
        objdump=folder / "avr-objdump.exe",
        size=folder / "avr-size.exe",
    )
    if not toolchain.gcc.exists():
        raise SystemExit(
            f"avr-gcc not found at {toolchain.gcc}. Install an AVR toolchain with ATmega4808 support, or set "
            f"{TOOLCHAIN_ENVIRONMENT_VARIABLE} to the folder that contains avr-gcc."
        )
    return toolchain


def _source_files() -> list[pathlib.Path]:
    return sorted([*SOURCE_DIR.glob("*.c"), *SOURCE_DIR.glob("*.S")])


def _compile(toolchain: Toolchain, source: pathlib.Path) -> pathlib.Path:
    output = BUILD_DIR / f"{source.stem}.o"
    _run([str(toolchain.gcc), *C_FLAGS, "-c", str(source), "-o", str(output)])
    return output


def _write_listing(toolchain: Toolchain, elf: pathlib.Path) -> None:
    listing = _run_captured([str(toolchain.objdump), "-d", "-S", "-z", str(elf)])
    elf.with_suffix(".lss").write_text(listing, encoding="utf-8")


def _run_captured(command: list[str]) -> str:
    """Run a command, fail with a message if it fails or prints to stderr, and return its stdout."""
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.stderr:
        print(completed.stderr, end="", file=sys.stderr)
    if completed.returncode != 0:
        raise SystemExit(f"command failed ({completed.returncode}): {' '.join(command)}")
    if completed.stderr.strip():
        raise SystemExit("the build produced warnings or messages on stderr; the build must be warning-free")
    return completed.stdout


def _run(command: list[str]) -> None:
    print(_run_captured(command), end="")


if __name__ == "__main__":
    sys.exit(main())
