# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (manifold3d ships incomplete type information; this file only calls it)
"""
The battery lead as the pictures of the controller tray draw it: lying on the recessed insert of the +Y end of the pack.

The assembly model runs the wires across the end face of the sleeve, which leaves them above the insert by the depth of
its recess. The pictures replace that run: the wires come out between sleeve and insert at the edge of the front flat, lie
on the insert, pass over the rim of the sleeve at the edge of the back flat and continue along the back flat.
"""

import itertools

import manifold3d

from lit_card_tray import constants
from lit_card_tray.layout import battery_bay, controller_tray
from lit_card_tray.mechanical import controller_parts, mesh_models, solids

_REACH: float = 1.0
"""How far the cutter of the modelled run reaches past it."""


def on_insert(items: list[mesh_models.PartMesh]) -> list[mesh_models.PartMesh]:
    """The parts of the controller tray with the run of the lead across the +Y end of the pack laid on the insert."""
    return [_moved(item) if item.name == controller_parts.PART_BATTERY_LEAD else item for item in items]


###### PRIVATE ######


def _moved(lead: mesh_models.PartMesh) -> mesh_models.PartMesh:
    radius = constants.CONTROLLER_BATTERY_THICKNESS / 2
    sleeve = max(point.x for point in battery_bay.battery_section()) - max(point.x for point in battery_bay.insert_section())
    inside = radius - sleeve
    recess = battery_bay.insert_recess_spans()[1]
    end, wire = recess.end, battery_bay.wire_diameter()

    # Take away the modelled run across the end, then lay it on the insert and over the rim.
    cutter = _run((-radius - _REACH, radius), (end, end + wire + _REACH), _REACH)
    on_face = _run((-inside, inside), (recess.start, recess.start + wire), 0.0)
    over_rim = _run((inside, radius), (end, end + wire), 0.0)
    kept = solids.difference(solids.from_mesh(lead.mesh), cutter)
    return mesh_models.PartMesh(spec=lead.spec, mesh=solids.to_mesh(solids.union([kept, on_face, over_rim])))


def _run(outward: tuple[float, float], along_y: tuple[float, float], extra_width: float) -> solids.Solid:
    """A straight piece of the wire pair across the end of the pack: ``outward`` from its middle toward the back flat and
    over ``along_y``, as wide as the pair plus ``extra_width`` on each side."""
    middle = battery_bay.pack_center()
    up_x, up_z = controller_tray.slant_unit()
    out_x, out_z = controller_tray.back_unit()
    half = constants.CONTROLLER_BATTERY_WIRE_PAIR_WIDTH / 2 + extra_width
    corners = [
        [middle.x + along * up_x + out * out_x, row_y, middle.z + along * up_z + out * out_z]
        for along, out, row_y in itertools.product((-half, half), outward, along_y)
    ]
    return manifold3d.Manifold.hull_points(corners)
