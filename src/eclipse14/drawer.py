"""One drawer: a day well, a night well, and two spring arms that centre it, hold it open and keep it captive.

It prints upright without supports. Both arms bend in the plane of the layers, which is the strong way, and their
pockets close over at 45 degrees with a solid wall between them and the wells.
"""

from math import cos, radians, sin, sqrt

import numpy as np
from manifold3d import JoinType, Manifold

from . import dimensions as d
from . import lettering
from .solids import SMALL, bar_x, disc, outline, plate, rounded, single_body, turned, union

FACE = d.SHELF_END - d.INSET  # each flat end, from the middle
ARM_OUTSIDE = d.DRAWER_HALF_WIDTH - d.ARM_RECESS
ARM_INSIDE = ARM_OUTSIDE - d.ARM_THICK
WEB_OUTSIDE = ARM_INSIDE - d.ARM_GAP  # wall between an arm's pocket and the well
WEB_INSIDE = WEB_OUTSIDE - d.WALL
NOSE_FLANK = 60.0  # steeper than the track, so only the round tip touches it
ARM_FILLET = 0.4
TIP_CLEARANCE = 0.6  # past the arm's free end
ROOT_GAP = 0.6  # the pocket narrows toward the arm's root, where it hardly moves
SCOOP_STEPS = 16
END_WALL = 1.7  # thicker than the rest: it takes the push and the engraving
TEXT_HEIGHT, TEXT_AT, ICON_AT, ICON_RADIUS = 4.6, 16.0, 8.4, 3.7
LABEL_DEPTH = 0.8  # deep enough to hold a shadow, since label and drawer share a colour
BAR = (1.3, 0.6, 2.6)  # raised touch marks: width, how proud, height


def plan():
    """The drawer's outline from above: flat ends, facets that follow the shelves, straight sides."""
    along, across = d.FACET_FOOT - d.SHELF_END_HALF_WIDTH, d.SHELF_END - d.COLUMN_END
    length = sqrt(along**2 + across**2)
    normal = np.array([along, across]) / length
    reach = normal @ [d.SHELF_END, d.SHELF_END_HALF_WIDTH] - d.INSET
    front_half = (reach - normal[0] * FACE) / normal[1]
    side_half = (reach - normal[1] * d.DRAWER_HALF_WIDTH) / normal[0]
    quarter = [(FACE, front_half), (side_half, d.DRAWER_HALF_WIDTH)]
    return outline(quarter + [(-x, y) for x, y in quarter[::-1]] + [(-x, -y) for x, y in quarter] + [(x, -y) for x, y in quarter[::-1]])


def drawer(day="", arm_height=d.ARM_HEIGHT) -> Manifold:
    body = plate(plan(), 0, d.DRAWER_HEIGHT)
    for half_turn in (0, 180):
        body -= turned(_pocket(arm_height), half_turn)
    body -= _wells(arm_height)
    body = union([body] + [turned(_arm(arm_height), t) for t in (0, 180)] + _touch_marks())
    body -= union(_marks(day))
    return single_body(f"drawer {day}", body)


def well_volume_ml(arm_height=d.ARM_HEIGHT):
    """Both wells, filled level with the rim."""
    wells = _wells(arm_height) ^ plate(plan(), 0, d.DRAWER_HEIGHT)
    return sorted(piece.volume() / 1000 for piece in wells.decompose())


def _nose():
    """Round tip and the foot that carries it, seen from above. The side that meets the stop is upright, so a shove
    cannot make the nose climb over the wall."""
    centre_y = d.NOSE_FREE - d.NOSE_RADIUS
    lean = radians(NOSE_FLANK)
    touch_x, touch_y = d.NOSE_RADIUS * sin(lean), centre_y + d.NOSE_RADIUS * cos(lean)
    foot = touch_x + (touch_y - ARM_INSIDE) * cos(lean) / sin(lean)
    flanks = outline(
        [
            (d.NOSE_OFFSET - d.NOSE_RADIUS, ARM_INSIDE),
            (d.NOSE_OFFSET + foot, ARM_INSIDE),
            (d.NOSE_OFFSET + touch_x, touch_y),
            (d.NOSE_OFFSET, touch_y),
            (d.NOSE_OFFSET - d.NOSE_RADIUS, centre_y),
        ]
    )
    foot_outside = touch_x + (touch_y - ARM_OUTSIDE) * cos(lean) / sin(lean)
    return flanks + disc(d.NOSE_RADIUS, d.NOSE_OFFSET, centre_y, SMALL), d.NOSE_OFFSET + foot_outside


def _arm_plan():
    nose, free_end = _nose()
    beam = outline([(d.ARM_ROOT - 1.5, ARM_INSIDE), (free_end, ARM_INSIDE), (free_end, ARM_OUTSIDE), (d.ARM_ROOT - 1.5, ARM_OUTSIDE)])
    return beam + (nose ^ outline([(-40, ARM_INSIDE), (free_end, ARM_INSIDE), (free_end, 40), (-40, 40)])), free_end


def _arm(height):
    """The arm with its root, whose inside corner is rounded where the bending is hardest."""
    shape, _ = _arm_plan()
    web = web_outside_at(d.ARM_ROOT) - d.WALL / 2
    behind = d.ARM_ROOT - 1.5
    root = outline([(behind, web), (d.ARM_ROOT, web), (d.ARM_ROOT, ARM_OUTSIDE), (behind, ARM_OUTSIDE)])
    # Growing and shrinking the outline by the same amount fills only its inside corners.
    joined = (shape + root).offset(ARM_FILLET, JoinType.Round, 2.0, SMALL).offset(-ARM_FILLET, JoinType.Round, 2.0, SMALL)
    return plate(joined, 0, height)


def _pocket_end():
    return _arm_plan()[1] + TIP_CLEARANCE


def web_outside_at(x):
    """The pocket's inner wall. It leans in from the arm's root to its tip, giving each part of the arm the room it
    needs and the rest to the well."""
    near = ARM_INSIDE - ROOT_GAP
    return near + (WEB_OUTSIDE - near) * (x - d.ARM_ROOT) / (_pocket_end() - d.ARM_ROOT)


def _behind_web(back=0.0):
    """Everything on the arm's side of the wall between pocket and well, moved `back` into the well."""
    return plate([(-40, web_outside_at(-40) - back), (40, web_outside_at(40) - back), (40, 40), (-40, 40)], -2, 40)


def _pocket(height):
    """Space for one arm, open to the side and below, roofed at 45 degrees."""
    top, out = height + 0.5, d.DRAWER_HALF_WIDTH + 1.0
    profile = [(WEB_OUTSIDE, -1), (out, -1), (out, top + out - WEB_OUTSIDE), (WEB_OUTSIDE, top)]
    return bar_x(profile, d.ARM_ROOT, _pocket_end()) ^ _behind_web()


def _reserve(height):
    """What the wells must leave standing round one pocket."""
    foot, inner_side = height + 0.5, d.DRAWER_HALF_WIDTH - d.WALL
    leans_from = foot + d.WALL * (sqrt(2) - 1)
    profile = [
        (WEB_INSIDE, -1),
        (40, -1),
        (40, leans_from + inner_side - WEB_INSIDE),
        (inner_side, leans_from + inner_side - WEB_INSIDE),
        (WEB_INSIDE, leans_from),
    ]
    # Past the arm's free end the wall runs back out at 45 degrees, so there is no nook for a small pill to sit in.
    end = _pocket_end() + d.WALL
    runs_out = plate([(-41, WEB_INSIDE - 5), (end - 5, WEB_INSIDE - 5), (end + 41 - WEB_INSIDE, 41), (-41, 41)], -2, 41)
    return bar_x(profile, -40, 40) ^ _behind_web(d.WALL) ^ runs_out


def _wells(arm_height):
    inside = plan().offset(-d.WALL, JoinType.Miter, 4.0) ^ outline(
        [(END_WALL - FACE, -40), (FACE - END_WALL, -40), (FACE - END_WALL, 40), (END_WALL - FACE, 40)]
    )
    halves = [inside ^ outline([(s * d.DIVIDER / 2, -40), (s * 40, -40), (s * 40, 40), (s * d.DIVIDER / 2, 40)][::s]) for s in (1, -1)]
    layers = []
    for half in halves:
        half = rounded(half, d.CORNER)
        layers.append(plate(half, d.FLOOR + d.SCOOP, d.DRAWER_HEIGHT + 1))
        for k in range(SCOOP_STEPS):
            low, high = d.SCOOP * k / SCOOP_STEPS, d.SCOOP * (k + 1) / SCOOP_STEPS
            inset = d.SCOOP - sqrt(d.SCOOP**2 - (d.SCOOP - high) ** 2)
            layers.append(plate(half.offset(-inset, JoinType.Round, 2.0, SMALL), d.FLOOR + low, d.FLOOR + high + 1e-3))
    return union(layers) - turned(_reserve(arm_height), 0) - turned(_reserve(arm_height), 180)


def _touch_marks():
    """One raised bar on the day end, two on the night end."""
    width, proud, height = BAR
    marks = []
    for side, places in ((1, (0.0,)), (-1, (-1.6, 1.6))):
        for y in places:
            bar = plate(
                [(FACE - 0.2, y - width / 2), (FACE + proud, y - width / 2), (FACE + proud, y + width / 2), (FACE - 0.2, y + width / 2)],
                0,
                height,
            )
            marks.append(turned(bar, 0 if side == 1 else 180))
    return marks


def _marks(day):
    cutters = []
    for side, icon in ((1, lettering.sun(ICON_RADIUS)), (-1, lettering.moon(ICON_RADIUS))):
        cutters.append(lettering.on_flat(icon, FACE, ICON_AT, side, LABEL_DEPTH))
        if day:
            cutters.append(lettering.on_flat(lettering.word(day, TEXT_HEIGHT), FACE, TEXT_AT, side, LABEL_DEPTH))
    return cutters
