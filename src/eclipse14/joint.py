"""The push-and-click joint that fixes the foot and the cap to the frame.

The frame carries a plain block with a groove on each side. The socket carries everything that gives: thin ribs that
crush slightly, so nothing can rock, and two bars, each with a bump in its middle that drops into a groove. The bars
bend in the plane of their layers. They print as bridges, so nothing relies on their undersides: the bump starts a
few layers further up. A hard straight pull takes the joint apart again.

Drawn with the shoulder at height 0 and the block reaching up to `depth`.
"""

from dataclasses import dataclass

from manifold3d import JoinType, Manifold

from . import dimensions as d
from .solids import bar_x, box, cylinder, eight_sided, plate, turned, union


@dataclass(frozen=True)
class Joint:
    depth: float  # length of the block
    end_half: float  # half width of its two flat ends
    half_width: float  # half width between the two bars
    bar_half: float  # half length of a bar
    bar_thick: float
    bar_from: float  # the bar's two edges, from the shoulder
    bar_to: float
    bump_from: float  # where the bump starts, on the side the block comes in from
    keyed: bool = False  # goes together one way round only

    @property
    def bar_inside(self):
        return self.half_width + d.JOINT_GAP


FOOT = Joint(
    depth=d.FOOT_TENON,
    end_half=d.SHELF_END_HALF_WIDTH,
    half_width=20.4,
    bar_half=15.0,
    bar_thick=1.26,
    bar_from=1.0,
    bar_to=6.0,
    bump_from=2.4,
)
# The cap's wall is only as thick as the valleys of its ridges allow, so its block is narrower than the shelf below it.
CAP = Joint(
    depth=d.CAP_TENON, end_half=7.5, half_width=18.0, bar_half=13.5, bar_thick=1.0, bar_from=0.4, bar_to=3.4, bump_from=0.8, keyed=True
)

BUMP_PROUD = 0.65
BUMP_HALF = 1.5  # half length of its flat top; short, so nearly the whole bar is free to bend
BUMP_TOP = 0.3
HOLD_SLOPE = 30.0  # degrees from flat: holds hard, and takes up any slack as the bump settles
PRESS = BUMP_PROUD - d.JOINT_GAP  # how far a bar bends to let the block past
BEND_HOME = 0.15  # bend left in a bar once home, which keeps the shoulder pulled tight
BAR_ROOM = PRESS + 0.6  # behind a bar; the extra is for parts that print fat
GROOVE_SPARE = 0.3
TIP_CHAMFER = 0.8
RIB_RADIUS = 0.5
RIB_FROM_CORNER = 3.8  # the ribs on the two flat ends sit this far in from their corners
KEY_DEEP, KEY_HALF = 2.4, 2.0  # slot in the block's night end
KEY_PLAY = 0.3


def tenon_outline(joint: Joint, grow=0.0):
    """Shelf-shaped ends and facets, straight sides."""
    steep = (d.SHELF_END - d.COLUMN_END) / (d.FACET_FOOT - d.SHELF_END_HALF_WIDTH)
    side = d.SHELF_END - (joint.half_width - joint.end_half) * steep
    shape = eight_sided(d.SHELF_END, joint.end_half, side, joint.half_width)
    return shape.offset(grow, JoinType.Miter, 4.0) if grow else shape


def tenon(joint: Joint):
    full, tip = tenon_outline(joint), tenon_outline(joint, -TIP_CHAMFER)
    body = Manifold.batch_hull([plate(full, 0, joint.depth - TIP_CHAMFER), plate(tip, 0, joint.depth)])
    body -= _groove(joint) + turned(_groove(joint), 180)
    if joint.keyed:
        body -= box(-d.SHELF_END - 1, KEY_DEEP - d.SHELF_END, -KEY_HALF - KEY_PLAY, KEY_HALF + KEY_PLAY, 0, joint.depth + 1)
    return body


def socket(joint: Joint):
    """Everything to cut from a part that takes this block. Ribs, bars and key are what the cutter leaves standing."""
    room = joint.depth + 0.2
    hole = plate(tenon_outline(joint, d.JOINT_GAP), -1, room)
    behind = box(-joint.bar_half, joint.bar_half, joint.half_width - 1, joint.bar_inside + joint.bar_thick + BAR_ROOM, -1, room)
    standing = [bar(joint), turned(bar(joint), 180), *_ribs(joint)]
    if joint.keyed:
        standing.append(box(-d.SHELF_END - 1, KEY_DEEP - KEY_PLAY - d.SHELF_END, -KEY_HALF, KEY_HALF, 0.6, room))
    return hole + behind + turned(behind, 180) - union(standing)


def bar(joint: Joint):
    beam = box(
        -joint.bar_half - 0.5, joint.bar_half + 0.5, joint.bar_inside, joint.bar_inside + joint.bar_thick, joint.bar_from, joint.bar_to
    )
    inside, tip = joint.bar_inside + 0.1, joint.bar_inside - BUMP_PROUD
    lead = joint.bump_from + inside - tip
    flat = lead + BUMP_TOP
    ridge = bar_x([(inside, joint.bump_from), (tip, lead), (tip, flat), (inside, flat + (inside - tip) * d.slope(HOLD_SLOPE))], -9, 9)
    return beam + (ridge ^ _tapered(BUMP_HALF, tip, inside, joint.depth))


def _groove(joint):
    """Room for the bump. Its holding face is set so that the bar is still slightly bent when the shoulder meets."""
    bottom = joint.half_width - PRESS - GROOVE_SPARE
    inside, tip = joint.bar_inside + BEND_HOME, joint.bar_inside + BEND_HOME - BUMP_PROUD
    lead = joint.bump_from + BUMP_PROUD + 0.1
    held_at_tip = lead + BUMP_TOP
    rise = d.slope(HOLD_SLOPE)
    out = joint.half_width + 1
    profile = [
        (out, joint.bump_from - 1.3),
        (bottom, lead - 0.3 - GROOVE_SPARE),
        (bottom, held_at_tip - (tip - bottom) * rise),
        (out, held_at_tip + (out - tip) * rise),
    ]
    assert inside > joint.half_width  # the bump's root stays outside the block
    return bar_x(profile, -12, 12) ^ _tapered(BUMP_HALF + 0.5, bottom, out, joint.depth)


def _tapered(half, tip, root, height):
    """Ends that lean at 45 degrees: one of them faces the bed when the frame prints on its side."""
    wide = half + root - tip
    return plate([(-wide, root), (-half, tip), (half, tip), (wide, root)], -1, height + 1)


def _ribs(joint):
    """Ribs on the ends and facets, standing CRUSH into the block's path."""
    out = RIB_RADIUS - d.CRUSH  # centre of a rib, from the face it presses on
    end_y = joint.end_half - RIB_FROM_CORNER
    places = [(s * (d.SHELF_END + out), y) for s in (1, -1) for y in (-end_y, end_y)]
    facet = tenon_outline(joint, out).to_polygons()[0]
    corners = [p for p in facet if p[0] > 0 and p[1] > 0]
    end, side = max(corners, key=lambda p: p[0]), max(corners, key=lambda p: p[1])
    x, y = end[0] * 0.6 + side[0] * 0.4, end[1] * 0.6 + side[1] * 0.4
    places += [(x, y), (-x, y), (-x, -y), (x, -y)]
    return [cylinder(RIB_RADIUS, 1.2, joint.depth + 0.2, px, py, 32) for px, py in places]


def bar_strain(joint: Joint):
    """Largest stretch while the block goes past: a bar fixed at both ends, pushed out by the flat of the bump."""
    free = joint.bar_half - BUMP_HALF
    return 3 * joint.bar_thick * PRESS / free**2
