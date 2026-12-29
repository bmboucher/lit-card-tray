"""
Entry point: ``python -m lit_card_tray.dividers.build`` regenerates the laser cutting drawings of the divider sheets.

In order: the plan, one DXF file per drawing (``mechanical/dxf/``), the picture of the drawings
(``mechanical/renders/divider_sheets.png``) and the checks of the written files. The build raises after writing
everything if a check reports a problem.
"""

import pathlib

import pydantic

from lit_card_tray import constants
from lit_card_tray.dividers import checks, dxf, models, plan, render
from lit_card_tray.layout import profile
from lit_card_tray.mechanical import paths


class OutputDirs(pydantic.BaseModel):
    """Where the build writes."""

    dxf: pathlib.Path = paths.MECHANICAL_DIR / constants.DIVIDER_DXF_DIR
    """Folder of the DXF drawings."""
    renders: pathlib.Path = paths.RENDER_DIR
    """Folder of the picture."""


class BuildProblemError(RuntimeError):
    """Raised when a check of the drawings reports a problem."""


def build_all(dirs: OutputDirs | None = None) -> models.DividerPlan:
    """Write the drawings and the picture, then check the drawings; raise if any check reports a problem."""
    dirs = dirs or OutputDirs()
    dividers = plan.build_plan()
    for path in write_drawings(dividers, dirs.dxf):
        print(f"wrote {path}")
    print(f"wrote {render.render_all(dividers, dirs.renders)}")

    problems = checks.check_all(dividers, dirs.dxf)
    print(f"drawing checks: {'PASS' if not problems else 'FAIL'}")
    sheets = constants.SLOTS_PER_ROW * (constants.ROW_COUNT - 1)
    print(f"sheets needed: {constants.SLOTS_PER_ROW} per row, {sheets} for {constants.ROW_COUNT - 1} rows")
    print(
        f"matt band trial sheets (square top): top at Z {profile.square_sheet_top_z():.2f}; wall tops at Z "
        f"{constants.WALL_TOP_Z:g}, lid underside at Z {constants.BOX_INNER_HEIGHT:g}"
    )
    if problems:
        raise BuildProblemError("\n".join(problems))
    return dividers


def write_drawings(dividers: models.DividerPlan, dxf_dir: pathlib.Path) -> list[pathlib.Path]:
    """Write one DXF file per drawing (UTF-8, LF line ends) and return the paths."""
    dxf_dir.mkdir(parents=True, exist_ok=True)
    written: list[pathlib.Path] = []
    for drawing in dividers.drawings:
        path = dxf_dir / drawing.file_name
        path.write_bytes(dxf.render(drawing).encode("utf-8"))
        written.append(path)
    return written


if __name__ == "__main__":
    build_all()
