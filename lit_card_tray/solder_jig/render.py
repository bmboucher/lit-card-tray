# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (manifold3d and trimesh ship incomplete type information; this file only calls them)
"""
Pictures of the solder jig: alone, with two boards on it, and a cut through the junction of the two boards, drawn with
the project's shared off-screen renderer. The parts on the component faces of the boards are not drawn.
"""

import pathlib

import trimesh

from lit_card_tray import constants
from lit_card_tray.mechanical import mesh_models, render_core, solids
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.solder_jig import models, scene

_NAME: str = constants.SOLDER_JIG_NAME
_WINDOW: tuple[int, int] = (1800, 1100)
_FRONT_ABOVE: tuple[float, float, float] = (-0.15, -0.6, 1.0)
_JUNCTION_DIRECTION: tuple[float, float, float] = (0.0, -1.0, 0.0)
_JUNCTION_REACH_X: float = 14.0
"""Distance along x shown on each side of the middle between the two boards."""
_JUNCTION_ABOVE_BOARD: float = 6.0


def render_all(mesh: trimesh.Trimesh, plan: models.SolderJigPlan, render_dir: pathlib.Path) -> list[pathlib.Path]:
    """Write ``solder_jig.png``, ``solder_jig_in_use.png`` and ``solder_jig_junction.png``; return their paths."""
    jig = scene.jig_part(mesh)
    alone = render_dir / f"{_NAME}.png"
    render_core.save_titled(_shot([jig], _FRONT_ABOVE), alone, "Solder jig for the chain connectors, from the front and above")

    in_use = render_dir / f"{_NAME}_in_use.png"
    render_core.save(
        _shot([jig, *scene.in_use_parts(plan)], _FRONT_ABOVE),
        in_use,
        title="Solder jig with two boards, backs up: sockets on the pedestals, pin headers toward the left",
    )

    junction = render_dir / f"{_NAME}_junction.png"
    render_core.save(
        _shot(_junction_parts(jig, plan), _JUNCTION_DIRECTION),
        junction,
        title="Junction of the two boards, cut through the front contact: the header pin of the right board\n"
        "inside the socket of the left board, which rests on its pedestal",
    )
    return [alone, in_use, junction]


###### PRIVATE ######


def _shot(items: list[mesh_models.PartMesh], direction: tuple[float, float, float]) -> mesh_models.Shot:
    view = render_core.fitted_view(items, direction, _WINDOW)
    return mesh_models.Shot(items=items, view=view, window=_WINDOW)


def _junction_parts(jig: mesh_models.PartMesh, plan: models.SolderJigPlan) -> list[mesh_models.PartMesh]:
    """Everything near the junction behind the plane through the front pin, so that the near posts and board edge are
    gone and the pin is seen in the socket."""
    middle = scene.junction_x()
    x_range = (middle - _JUNCTION_REACH_X, middle + _JUNCTION_REACH_X)
    y_range = (scene.front_pin_y(), solids.UNBOUNDED)
    z_range = (0.0, plan.board_face_z + _JUNCTION_ABOVE_BOARD)
    cut: list[mesh_models.PartMesh] = []
    for item in [jig, *scene.in_use_parts(plan, open_sockets=True)]:
        solid = solids.clip(solids.from_mesh(item.mesh), x_range=x_range, y_range=y_range, z_range=z_range)
        if not solids.is_empty(solid):
            cut.append(_part(item.spec, solids.to_mesh(solid)))
    return cut


def _part(spec: mech_models.PartSpec, mesh: trimesh.Trimesh) -> mesh_models.PartMesh:
    return mesh_models.PartMesh(spec=spec, mesh=mesh)
