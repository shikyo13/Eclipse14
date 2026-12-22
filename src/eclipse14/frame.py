"""The tower's one-piece frame: eight shelves between two ridged columns, with a tenon at each end.

It prints lying on its day side. Both faces of every shelf are then upright walls, so neither side of a drawer meets a
sagging or supported surface, and the columns' printed lines run the full height of the tower. Day side down, because
the closing click's pads then grow from the wall instead of starting in mid-air.
"""

from manifold3d import Manifold

from . import cover_click, detent, joint
from . import dimensions as d
from .screw import ridged
from .solids import outline, plate, single_body, turned, union

LANE_ROOM = 0.4  # height of a track above the arm that runs in it


def as_printed(solid):
    """Lying on its day side, tower along X."""
    return solid.rotate((0, 90, 0))


def shelf_outline(grow=0.0):
    quarter = [(d.SHELF_END, d.SHELF_END_HALF_WIDTH), (d.COLUMN_END, d.FACET_FOOT)]
    shape = outline(quarter + [(-x, y) for x, y in quarter[::-1]] + [(-x, -y) for x, y in quarter] + [(x, -y) for x, y in quarter[::-1]])
    return shape.offset(grow) if grow else shape


def frame(levels=d.LEVELS) -> Manifold:
    top = d.body_top(levels)
    body = union([*_shelves(levels), *_columns(top)])
    cuts = []
    for level in range(levels):
        cuts += [turned(_track(level), t) for t in (0, 180)]
    body -= union(cuts)
    foot_tenon = joint.tenon(joint.FOOT).mirror((0, 0, 1))
    cap_tenon = joint.tenon(joint.CAP).translate((0, 0, top))
    return single_body("frame", union([body, foot_tenon, cap_tenon, *cover_click.pads()]))


def _shelves(levels):
    chamfer = d.SHELF_EDGE_CHAMFER
    for i in range(levels + 1):
        low, high = i * d.PITCH, i * d.PITCH + d.SHELF
        yield Manifold.batch_hull([plate(shelf_outline(), low + chamfer, high - chamfer), plate(shelf_outline(-chamfer), low, high)])


def _columns(top):
    """Two slices of the ridged column. Their outer corners carry on the shelves' facets, so that lying down, every
    line of a column starts on a shelf."""
    climb = (d.FACET_FOOT - d.SHELF_END_HALF_WIDTH) / (d.SHELF_END - d.COLUMN_END)
    far = (0.0, d.FACET_FOOT + d.COLUMN_END * climb)
    side = outline(detent.column_ends() + [(d.COLUMN_END, d.FACET_FOOT), far, (-d.COLUMN_END, d.FACET_FOOT)])
    round_column = ridged(0, top, d.RIDGE_RADIUS)
    return [round_column ^ plate(side.rotate(t), 0, top) for t in (0, 180)]


def _track(level):
    """The way for one arm's nose, on the +Y column."""
    points = detent.track()
    open_side = d.COLUMN_FACE - 0.5
    shape = outline([(points[0][0], open_side), (points[-1][0], open_side)] + points[::-1])
    low = level * d.PITCH + d.SHELF
    return plate(shape, low, low + d.DRAWER_GAP + d.TALLEST_ARM + LANE_ROOM)
