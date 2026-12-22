"""
Images for human review: 3D renders, layer plots, schematic and zoomed crops.

3D renders come from ``kicad-cli pcb render``; plots are exported as SVG or PDF
by ``kicad-cli`` and rasterised with PyMuPDF, a development dependency: without it the plots
are skipped and the pictures already in the repository stay as they are. A plot of a board fitted to its
page has the board's lower-left corner at the page's lower-left corner, so a
board frame point (x, y) is at page position (x, height - y) in millimetres
measured from the plot's top-left corner.
"""

import importlib.util
import pathlib

from lit_card_tray.pcb import kicad, models

RENDER_WIDTH: int = 2400
RENDER_HEIGHT: int = 1200
PLOT_DPI: int = 300
CROP_DPI: int = 500
CROP_MARGIN: float = 1.0
"""Margin in millimetres added around crop regions."""

_MM_PER_INCH: float = 25.4
_POINTS_PER_INCH: float = 72.0
_BOARD_SIDES: tuple[str, ...] = ("top", "bottom")


def render_3d(pcb_path: pathlib.Path, output_dir: pathlib.Path) -> list[pathlib.Path]:
    """Render the board from the top and from the bottom."""
    output_dir.mkdir(parents=True, exist_ok=True)
    paths: list[pathlib.Path] = []
    for side in _BOARD_SIDES:
        path = output_dir / f"render_3d_{side}.png"
        path.unlink(missing_ok=True)
        completed = kicad.run_cli(
            [
                "pcb", "render", "--side", side, "--width", str(RENDER_WIDTH), "--height", str(RENDER_HEIGHT),
                "--quality", "high", "--background", "opaque", "--use-board-stackup-colors",
                "--output", str(path), str(pcb_path),
            ]
        )
        if not path.is_file():
            raise kicad.KicadError(f"kicad-cli wrote no render {path}\n{completed.stdout}\n{completed.stderr}")
        paths.append(path)
    return paths


def plot_layers(
    pcb_path: pathlib.Path, layers: list[models.Layer], plot_path: pathlib.Path, *, mirror: bool = False
) -> pathlib.Path:
    """Plot layers to a single SVG page fitted to the board."""
    arguments = [
        "pcb", "export", "svg", "--layers", ",".join(layer.value for layer in layers),
        "--mode-single", "--fit-page-to-board", "--exclude-drawing-sheet", "--output", str(plot_path),
    ]
    if mirror:
        arguments.append("--mirror")
    kicad.run_cli([*arguments, str(pcb_path)])
    return plot_path


def rasterise(
    document_path: pathlib.Path, image_path: pathlib.Path, dpi: int, region: models.BoundingBox | None = None
) -> None:
    """Rasterise the first page of an SVG or PDF; ``region`` is in millimetres from the board's lower-left corner, y up (None for the whole page)."""
    if importlib.util.find_spec("pymupdf") is None:
        print(f"Skipped {image_path.name}: PyMuPDF is not installed (it is in the dev extra); any existing picture is kept.")
        return
    import pymupdf

    page = pymupdf.open(document_path)[0]
    clip = None
    if region is not None:
        points_per_mm = _POINTS_PER_INCH / _MM_PER_INCH
        height_mm = page.rect.height / points_per_mm
        clip = pymupdf.Rect(
            (region.min_x - CROP_MARGIN) * points_per_mm,
            (height_mm - region.max_y - CROP_MARGIN) * points_per_mm,
            (region.max_x + CROP_MARGIN) * points_per_mm,
            (height_mm - region.min_y + CROP_MARGIN) * points_per_mm,
        )
    pixmap = page.get_pixmap(dpi=dpi, clip=clip)  # pyright: ignore[reportUnknownMemberType]
    pixmap.save(image_path)  # pyright: ignore[reportUnknownMemberType]


def schematic_image(schematic_path: pathlib.Path, image_path: pathlib.Path, pdf_path: pathlib.Path) -> None:
    """Export the schematic to PDF and rasterise it."""
    kicad.run_cli(["sch", "export", "pdf", "--output", str(pdf_path), str(schematic_path)])
    rasterise(pdf_path, image_path, PLOT_DPI)
