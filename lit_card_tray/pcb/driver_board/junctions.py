"""
Junctions of the router's tracks.

The router can end a track on the middle of another track of the same net. The copper is connected, and most such T
junctions pass the DRC. KiCad reported one as a dangling track: a 0.15 mm piece, shorter
than its own 0.25 mm width, whose far end lay on the middle of a diagonal track of the same net and whose near end met
the end of another track. For a piece that short KiCad cannot tell the end that touches a track's middle from a free end.
Splitting the touched track at every such point makes every junction a meeting of track ends, which KiCad accepts.
Where the split pieces and an existing track cover the same stretch (collinear overlap), the duplicate is dropped.
"""

import shapely.geometry

from lit_card_tray import models as base_models
from lit_card_tray.pcb import models

_TOLERANCE: float = 1e-3
"""Distance within which a track end counts as lying on another track, and within which two points are the same point."""


def split_at_junctions(tracks: list[models.TrackSpec]) -> list[models.TrackSpec]:
    """The tracks, with every track that has another track of its net and layer ending on its middle split there, and with
    no track repeated: of two tracks of one net and layer with the same ends (in either direction) the wider one is kept."""
    result = list(tracks)
    index = 0
    while index < len(result):
        track = result[index]
        point = _junction_inside(track, result)
        if point is None:
            index += 1
            continue
        first = track.model_copy(update={"end": point})
        second = track.model_copy(update={"start": point})
        result[index : index + 1] = [first, second]
    return _without_duplicates(result)


###### PRIVATE ######


def _junction_inside(track: models.TrackSpec, tracks: list[models.TrackSpec]) -> base_models.BoardPoint | None:
    """An end of another track of the net and layer that lies on the middle of ``track``, if there is one."""
    segment = shapely.geometry.LineString([(track.start.x, track.start.y), (track.end.x, track.end.y)])
    for other in tracks:
        if other is track or other.net != track.net or other.layer != track.layer:
            continue
        for end in (other.start, other.end):
            point = shapely.geometry.Point(end.x, end.y)
            if segment.distance(point) <= _TOLERANCE and not _at_an_end(track, end):
                return end
    return None


def _at_an_end(track: models.TrackSpec, point: base_models.BoardPoint) -> bool:
    return any(_same_point(point, end) for end in (track.start, track.end))


def _same_point(first: base_models.BoardPoint, second: base_models.BoardPoint) -> bool:
    return abs(first.x - second.x) <= _TOLERANCE and abs(first.y - second.y) <= _TOLERANCE


def _same_stretch(first: models.TrackSpec, second: models.TrackSpec) -> bool:
    """Whether two tracks are of one net and layer and have the same ends, in either direction."""
    if first.net != second.net or first.layer != second.layer:
        return False
    forward = _same_point(first.start, second.start) and _same_point(first.end, second.end)
    backward = _same_point(first.start, second.end) and _same_point(first.end, second.start)
    return forward or backward


def _without_duplicates(tracks: list[models.TrackSpec]) -> list[models.TrackSpec]:
    """The tracks in order, the first of each stretch kept, with the widest width of the copies."""
    kept: list[models.TrackSpec] = []
    for track in tracks:
        for index, earlier in enumerate(kept):
            if _same_stretch(earlier, track):
                kept[index] = earlier.model_copy(update={"width": max(earlier.width, track.width)})
                break
        else:
            kept.append(track)
    return kept
