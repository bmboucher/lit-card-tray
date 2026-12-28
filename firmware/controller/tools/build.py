"""Builds the controller board firmware with avr-gcc directly.

Run from the project folder: ``python firmware/controller/tools/build.py``. ``--slots N`` builds for N card slots in
use instead of the number in ``src/config.h``. The tools are taken from the folder named by the environment variable
``AVR_GCC_BIN``, else from the Arduino IDE's AVR toolchain folder.
"""

import argparse
import os
import pathlib
import re
import subprocess
import sys

import pydantic

FIRMWARE_DIR = pathlib.Path(__file__).resolve().parent.parent
"""The controller firmware folder."""
SOURCE_DIR = FIRMWARE_DIR / "src"
"""Folder with the C sources."""
BUILD_DIR = FIRMWARE_DIR / "build"
"""Folder that receives the object files and the .elf, .hex and .lss outputs."""
TOOLCHAIN_ENVIRONMENT_VARIABLE = "AVR_GCC_BIN"
"""Environment variable that names the folder with the AVR tools."""
DEFAULT_TOOLCHAIN_DIR = pathlib.Path(r"C:\Program Files (x86)\Arduino\hardware\tools\avr\bin")
"""Folder used when the environment variable is not set."""
OUTPUT_NAME = "controller_firmware"
"""Base name of the output files."""
MCU = "atmega4808"
"""Target device for avr-gcc."""
CPU_CLOCK_HZ = 10_000_000
"""Value of F_CPU, used by the delay loops."""
C_FLAGS = (
    f"-mmcu={MCU}", "-Os", "-std=gnu11", "-g", "-Wall", "-Wextra",
    "-ffunction-sections", "-fdata-sections", f"-DF_CPU={CPU_CLOCK_HZ}UL",
)
"""Compiler flags for every source file."""
LINK_FLAGS = (f"-mmcu={MCU}", "-Wl,--gc-sections", "-Wl,--undefined=image_marker")
"""Linker flags. ``--undefined`` keeps the image marker, which nothing refers to."""
SLOTS_DEFINE = "CONFIG_SLOTS_IN_USE"
"""Macro of ``src/config.h`` with the number of card slots in use."""
MAX_SLOTS_IN_USE = 144
"""Card slots of the six driver boards."""
SLOTS_VALUE = re.compile(r"(\()?(?P<number>0[xX][0-9a-fA-F]+|[1-9][0-9]*)[uU]?(?(1)\))")
"""Forms of the macro's value that the build reads: decimal or hex, optionally with ``u`` and in parentheses."""


class Toolchain(pydantic.BaseModel):
    """Paths of the AVR tools the build runs."""

    gcc: pathlib.Path
    objcopy: pathlib.Path
    objdump: pathlib.Path
    size: pathlib.Path


def main(argv: list[str] | None = None) -> int:
    """Compile, link and write the .elf, .hex and .lss files; returns 0. Any failure exits through ``SystemExit``."""
    slots = _parse_arguments(argv).slots
    defines = [] if slots is None else [f"-D{SLOTS_DEFINE}={slots}"]
    toolchain = _find_toolchain()
    BUILD_DIR.mkdir(exist_ok=True)

    objects = [_compile(toolchain, source, defines) for source in sorted(SOURCE_DIR.glob("*.c"))]
    elf = BUILD_DIR / f"{OUTPUT_NAME}.elf"
    _run([str(toolchain.gcc), *LINK_FLAGS, *map(str, objects), "-o", str(elf)])
    _run([str(toolchain.objcopy), "-O", "ihex", "-R", ".eeprom", "-R", ".fuse", str(elf), str(elf.with_suffix(".hex"))])
    listing = _run_captured([str(toolchain.objdump), "-d", "-S", "-z", str(elf)])
    elf.with_suffix(".lss").write_text(listing, encoding="utf-8")
    _run([str(toolchain.size), str(elf)])
    print(f"Card slots in use: {_slots_in_use(toolchain, defines)}")
    return 0


###### PRIVATE #######

def _parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the controller board firmware.")
    parser.add_argument(
        "--slots", type=_slot_count, metavar="N",
        help=f"card slots in use, 1 to {MAX_SLOTS_IN_USE} (default: the number in src/config.h)",
    )
    return parser.parse_args(argv)


def _slot_count(text: str) -> int:
    if not text.isdecimal() or not 1 <= int(text) <= MAX_SLOTS_IN_USE:
        raise argparse.ArgumentTypeError(f"must be a number from 1 to {MAX_SLOTS_IN_USE}, not {text!r}")
    return int(text)


def _slots_in_use(toolchain: Toolchain, defines: list[str]) -> int:
    """The number the sources were compiled with, as the preprocessor sees ``src/config.h``."""
    macros = _run_captured(
        [str(toolchain.gcc), *C_FLAGS, *defines, "-E", "-dM", "-x", "c", str(SOURCE_DIR / "config.h")]
    )
    definition = re.search(rf"^#define {SLOTS_DEFINE} (.*)$", macros, re.MULTILINE)
    if definition is None:
        raise SystemExit(f"{SLOTS_DEFINE} is not defined in src/config.h")
    text = definition.group(1).strip()
    value = SLOTS_VALUE.fullmatch(text)
    if value is None:
        raise SystemExit(f"{SLOTS_DEFINE} in src/config.h must be a decimal or hex number, not {text!r}")
    return int(value.group("number"), 0)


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


def _compile(toolchain: Toolchain, source: pathlib.Path, defines: list[str]) -> pathlib.Path:
    output = BUILD_DIR / f"{source.stem}.o"
    _run([str(toolchain.gcc), *C_FLAGS, *defines, "-c", str(source), "-o", str(output)])
    return output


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
