"""The exported assembly parts as solids, with lookups shared by all the fit checks."""

import manifold3d

from lit_card_tray import constants, models
from lit_card_tray.mechanical import mesh_models, parts, solids
from lit_card_tray.mechanical import models as mech_models


_BODY: str = "whole body"
_RAILS: str = "rails"


class Assembly:
    """Every assembly part as a manifold solid, keyed by part name (row frame)."""

    items: list[mesh_models.PartMesh]
    by_name: dict[str, manifold3d.Manifold]

    def __init__(self, items: list[mesh_models.PartMesh]) -> None:
        """Convert every part mesh to a solid."""
        self.items = items
        self.by_name = {item.name: solids.from_mesh(item.mesh) for item in items}
        self._pieces: dict[str, list[solids.Solid]] = {}
        self._cache: dict[str, solids.Solid] = {}

    def solid(self, name: str) -> solids.Solid:
        """The solid of the named part."""
        return self.by_name[name]

    def union(self, names: list[str]) -> solids.Solid:
        """Union of the named parts."""
        return solids.union([self.by_name[name] for name in names])

    def pieces_of(self, name: str) -> list[solids.Solid]:
        """The separate bodies of a part, ordered by increasing X then Y (cached)."""
        if name not in self._pieces:
            self._pieces[name] = solids.pieces_by_x(self.by_name[name])
        return self._pieces[name]

    def names_of_kind(self, *kinds: mech_models.PartKind) -> list[str]:
        """Names of every part of the given kinds."""
        return [item.name for item in self.items if item.kind in kinds]

    def tray_names(self, piece: models.PieceId | None = None) -> list[str]:
        """Body and light pipe part names of one tray piece, or of both."""
        chosen = parts.pieces() if piece is None else (piece,)
        return [parts.tray_part_name(each, selector) for each in chosen for selector in mech_models.TraySelector]

    def board_name(self, kind: mech_models.PartKind, board: models.LedBoardId) -> str:
        """Name of the per-board part of the given kind."""
        return parts.board_part_name(kind, board)

    def board_solid(self, kind: mech_models.PartKind, board: models.LedBoardId) -> solids.Solid:
        """Solid of the per-board part of the given kind."""
        return self.by_name[parts.board_part_name(kind, board)]

    def card_names(self) -> list[str]:
        """Names of every card stack."""
        return self.names_of_kind(mech_models.PartKind.CARD)

    def body(self, piece: models.PieceId) -> solids.Solid:
        """The opaque body of one tray piece."""
        return self.by_name[parts.tray_part_name(piece, mech_models.TraySelector.BODY)]

    def light_pipes(self) -> solids.Solid:
        """The light pipes of both pieces."""
        return solids.union([self.by_name[parts.tray_part_name(piece, mech_models.TraySelector.LIGHT_PIPES)] for piece in parts.pieces()])

    def whole_body(self) -> solids.Solid:
        """The opaque bodies of both tray pieces (cached)."""
        if _BODY not in self._cache:
            self._cache[_BODY] = solids.union([self.body(piece) for piece in parts.pieces()])
        return self._cache[_BODY]

    def rails(self) -> solids.Solid:
        """The part of the tray below the underside of its floor (Z 0 to ``BODY_BOTTOM_Z``): the rails, the foot blocks and the feet of
        the lower lugs (cached).

        The floor underside in the meshes lies a few millionths of a millimetre below ``BODY_BOTTOM_Z`` (the 3MF files have six
        decimals), so a clip at that height would keep a sliver of floor. The tray is clipped ``CONTACT_PROBE`` lower and the
        top ``CONTACT_PROBE`` of the rails, which is only rail, is moved back up.
        """
        if _RAILS not in self._cache:
            top = constants.BODY_BOTTOM_Z - solids.CONTACT_PROBE
            body = self.whole_body()
            lower = solids.clip(body, z_range=(-solids.UNBOUNDED, top))
            band = solids.clip(body, z_range=(top - solids.CONTACT_PROBE, top))
            self._cache[_RAILS] = solids.union([lower, solids.translated(band, (0.0, 0.0, solids.CONTACT_PROBE))])
        return self._cache[_RAILS]

    def tray(self) -> solids.Solid:
        """Bodies and light pipes of both pieces."""
        return self.union(self.tray_names())

    def part_bounds(self, name: str) -> mech_models.Bounds:
        """Bounding box of the named part."""
        return solids.bounds(self.by_name[name])

    def box_floor_top(self) -> float:
        """Z of the top face of the box floor."""
        return self.part_bounds(parts.PART_BOX_FLOOR).high[2]

    def lid_underside(self) -> float:
        """Z of the underside of the lid."""
        return self.part_bounds(parts.PART_BOX_LID).low[2]
