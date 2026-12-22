"""
Two-layer PCB track router.

The package routes the nets of a placed board with tracks and vias on a 0.05 mm grid
and checks the result with an independent geometry test. Coordinates are millimetres
in the board frame: x to the right, y up, origin at the lower-left corner, seen from
the front side. Geometry of the back layer is given as seen from the front.

Interface
---------
``models``
    ``RouterRequest`` (input), ``RouterResult`` (output), ``RouterPad``, ``RouterNet``,
    ``Keepout``, ``FailedNet``, ``NetLength``, ``RouterStatistics``, ``Problem`` and the
    enumerations ``NetKind`` and ``ProblemKind``.
``pads.router_pads(description, reference, position, rotation, side, pad_nets)``
    Router pads of one placed footprint (``FootprintDescription`` from KiCad). Pad
    outlines are placed with ``lit_card_tray.pcb.transforms.to_board``. A copper pad
    with a mask opening of its own is solderable over its whole outline. A copper pad
    without one (such as the exposed pad of an HTSSOP, whose mask opening is a separate
    pad without name) is solderable where the footprint's mask-only pads lie inside it.
    Paste-only pads are ignored.
``engine.route(request) -> RouterResult``
    Routes every net and always returns; nets that could not be completed are listed
    in ``result.failures`` and carry no copper.
``checker.check(request, result) -> list[Problem]``
    Independent check with shapely only (no grid, none of the router's code): unknown
    nets, track widths, clearances and shorts, connectivity, board edge, keep-outs, vias
    on solderable areas, drill spacing, plane-net vias and acute angles. An empty list
    means the result obeys the rules.

Minimal example::

    from lit_card_tray import models as base_models
    from lit_card_tray.pcb import models as pcb_models
    from lit_card_tray.pcb.router import checker, engine
    from lit_card_tray.pcb.router import models as router_models

    def pad(name: str, x: float) -> router_models.RouterPad:
        outline = [
            base_models.BoardPoint(x=x + dx, y=5.0 + dy)
            for dx, dy in ((-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4))
        ]
        return router_models.RouterPad(
            reference="J1", name=name, net="A", layers=[pcb_models.Layer.FRONT_COPPER],
            copper=outline, solderable=outline, connection=base_models.BoardPoint(x=x, y=5.0),
        )

    request = router_models.RouterRequest(
        board=pcb_models.BoundingBox(min_x=0.0, min_y=0.0, max_x=20.0, max_y=10.0),
        edge_clearance=0.3,
        pads=[pad("1", 5.0), pad("2", 15.0)],
        nets=[router_models.RouterNet(name="A", track_width=0.25, clearance=0.15)],
        via_drill=0.3,
        via_diameter=0.6,
    )
    result = engine.route(request)
    assert not result.failures and not checker.check(request, result)

Plane nets, keep-outs and kept copper
-------------------------------------
* A net with ``kind=NetKind.PLANE`` is carried by a copper pour on its ``pour_layer`` (default back),
  whose outline is ``request.pour_areas`` or else ``request.plane_area``, less the ``no_pour`` keep-outs; several plane nets may have pours on different layers. Pads on the pour's layer
  (also through-hole pads) are left to the pour, except slim fine-pitch pads, which get a straight bridge
  to copper that reaches the pour or a via. Pads only on the other layer need a track to a via; the
  non-solderable band of such an exposed-pad land gets a pair of vias. After the routed nets, pieces of
  plane-net copper that the cut up pour leaves apart are joined with tracks (routed nets that stand in the
  way are routed again around them), until no pour needs more.
  The checker requires that every pad of a plane net reaches a via or an element on the pour's layer.
* ``request.keepouts`` are regions in which copper is not allowed on the listed layers
  (``no_tracks``, ``no_vias``). Copper that touches the region, even with its edge,
  violates it. ``exempt_nets`` lists nets that may ignore the keep-out.
* ``request.kept_tracks`` and ``request.kept_vias`` are copper that exists already.
  The router routes around it and never changes it; it is not part of the result.
* ``RouterNet.priority`` orders the nets (higher first, then longer extent first).
  ``request.plane_travel_cost`` makes travel on a layer inside the plane rectangle
  more expensive (tracks split a pour); ``back_penalty`` switches that cost off for
  a net and ``back_weight`` multiplies its back-layer part.

Result
------
``RouterResult.tracks`` and ``vias`` are the new copper (``TrackSpec`` and ``ViaSpec``
of ``lit_card_tray.pcb.models``). ``failures`` lists the incomplete nets with a reason.
``statistics`` has the track length per net, the via count and the run time.

Algorithm
---------
Fine-pitch pads get a reserved straight lead along their long axis and room for a via
at its end. Plane nets are fanned out first. The other nets are routed one at a time
with A* over a grid per layer (straight and 45 degree moves, bend and via costs, a
weighted heuristic, one windowed and one full-board attempt). Multi-pin nets grow a
tree toward the nearest remaining pad. A net that fails is retried, then the routed
nets in its way are ripped up and routed again after it; if nets are still missing
the whole run repeats with the failed nets first (at most three passes, the best one
is kept). Paths are simplified and checked exactly (off-grid) before they are stored.
The same request always gives the same result.
"""
