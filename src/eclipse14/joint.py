"""The push-and-click joint that fixes the foot and the cap to the frame for good.

The frame carries a plain tenon with one rigid nub on each side. The socket carries everything that gives: thin ribs
that crush slightly, so nothing can rock, and two straight beams that bow over the nubs and drop behind them. The
beams bend in the plane of their layers. A small screwdriver in the slot behind a beam lets the joint go again.

Drawn with the shoulder at height 0 and the tenon reaching up to `depth`.
"""

from dataclasses import dataclass

from manifold3d import JoinType, Manifold

from . import dimensions as d
from .solids import bar_x, box, cylinder, outline, plate, turned, union


@dataclass(frozen=True)
class Joint:
    depth: float  # length of the tenon
    half_width: float  # tenon's half width between the two beams
    beam_half: float  # half length of a beam
    beam_thick: float
    beam_from: float  # beam's near edge, from the shoulder
    catch_at: float  # where the nub's holding face starts
    nub_half: float = 8.0

    @property
    def beam_inside(self):
        return self.half_width + d.JOINT_GAP


FOOT = Joint(depth=d.FOOT_TENON, half_width=d.TENON_HALF_WIDTH, beam_half=15.0, beam_thick=1.3, beam_from=1.0, catch_at=5.0)
CAP = Joint(depth=d.CAP_TENON, half_width=18.0, beam_half=14.0, beam_thick=1.0, beam_from=0.4, catch_at=2.0)

NUB_PROUD = 0.7
HOLD_SLOPE = 30.0  # degrees from flat: holds hard, and takes up any slack as the beam settles on it
NUB_FLAT = 0.4
BEAM_BEND_HOME = 0.15  # bow left in a beam once home, which keeps the shoulder pulled tight
BEAM_ROOM = NUB_PROUD + 0.25
TIP_CHAMFER = 0.8
RIB_RADIUS = 0.5
RIBS_ON_ENDS = 7.0  # ribs sit this far either side of the middle on the two ends


def tenon_outline(half_width, grow=0.0):
    """Shelf-shaped ends and facets, straight sides."""
    slope = (d.SHELF_END - d.COLUMN_END) / (d.FACET_FOOT - d.SHELF_END_HALF_WIDTH)
    side = d.SHELF_END - (half_width - d.SHELF_END_HALF_WIDTH) * slope
    quarter = [(d.SHELF_END, d.SHELF_END_HALF_WIDTH), (side, half_width)]
    shape = outline(quarter + [(-x, y) for x, y in quarter[::-1]] + [(-x, -y) for x, y in quarter] + [(x, -y) for x, y in quarter[::-1]])
    return shape.offset(grow, JoinType.Miter, 4.0) if grow else shape


def tenon(joint: Joint):
    full = tenon_outline(joint.half_width)
    tip = tenon_outline(joint.half_width, -TIP_CHAMFER)
    body = Manifold.batch_hull([plate(full, 0, joint.depth - TIP_CHAMFER), plate(tip, 0, joint.depth)])
    return union([body, _nub(joint), turned(_nub(joint), 180)])


def _nub(joint):
    base, top = joint.half_width, joint.half_width + NUB_PROUD
    held = joint.catch_at + NUB_PROUD * d.slope(HOLD_SLOPE)
    end = joint.depth - TIP_CHAMFER / 2
    ridge = bar_x(
        [(base - 1, joint.catch_at), (base, joint.catch_at), (top, held), (top, held + NUB_FLAT), (base, end), (base - 1, end)],
        -joint.nub_half,
        joint.nub_half,
    )
    # Both ends lean at 45 degrees: one of them faces the bed when the frame prints on its side.
    lean = NUB_PROUD + 1
    keep = plate(
        [
            (-joint.nub_half, base - 1),
            (joint.nub_half, base - 1),
            (joint.nub_half - lean, top + 0.01),
            (-joint.nub_half + lean, top + 0.01),
        ],
        0,
        joint.depth,
    )
    return ridge ^ keep


def socket(joint: Joint):
    """Everything to cut from a part that takes this tenon. Ribs and beams are what the cutter leaves standing."""
    room = joint.depth + 0.2
    hole = plate(tenon_outline(joint.half_width, d.JOINT_GAP), -1, room)
    hole += box(-joint.beam_half, joint.beam_half, joint.half_width - 1, joint.beam_inside + joint.beam_thick + BEAM_ROOM, -1, room)
    hole += box(-joint.beam_half, joint.beam_half, -joint.beam_inside - joint.beam_thick - BEAM_ROOM, 1 - joint.half_width, -1, room)
    return hole - union([_beam(joint), turned(_beam(joint), 180), *_ribs(joint)])


def _beam(joint):
    seat = joint.catch_at + (d.JOINT_GAP + BEAM_BEND_HOME) * d.slope(HOLD_SLOPE)
    return box(
        -joint.beam_half - 0.5, joint.beam_half + 0.5, joint.beam_inside, joint.beam_inside + joint.beam_thick, joint.beam_from, seat
    )


def _ribs(joint):
    """Ribs on the ends and facets, standing CRUSH into the tenon's path, tapered off at the mouth."""
    reach = d.JOINT_GAP + d.CRUSH
    places = [(s * (d.SHELF_END + d.JOINT_GAP + RIB_RADIUS - reach), y) for s in (1, -1) for y in (-RIBS_ON_ENDS, RIBS_ON_ENDS)]
    corner, foot = (d.SHELF_END, d.SHELF_END_HALF_WIDTH), (d.COLUMN_END, d.FACET_FOOT)
    along = (corner[0] - foot[0], corner[1] - foot[1])
    size = (along[0] ** 2 + along[1] ** 2) ** 0.5
    normal = (-along[1] / size, along[0] / size)
    middle = (corner[0] * 0.7 + foot[0] * 0.3, corner[1] * 0.7 + foot[1] * 0.3)
    out = d.JOINT_GAP + RIB_RADIUS - reach
    x, y = middle[0] + normal[0] * out, middle[1] + normal[1] * out
    places += [(x, y), (-x, y), (-x, -y), (x, -y)]
    return [cylinder(RIB_RADIUS, 1.2, joint.depth + 0.2, px, py, 32) for px, py in places]
