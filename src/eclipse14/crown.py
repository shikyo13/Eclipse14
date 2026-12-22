"""The crown closes the top of the cover. It drops in and locks with an eighth of a turn, so the cover needs no bridged
roof and the second colour needs no filament changes."""

from manifold3d import CrossSection, Manifold

from . import dimensions as d
from . import lettering
from .solids import cylinder, disc, outline, plate, revolved, ring, single_body, turned, union

LUGS, LUG_SPAN, LOCK_TURN = 3, 40.0, 45.0  # degrees
RING_OUT, RING_IN = 22.4, 19.4  # the crown's ring below its face
HOLE = 22.6  # hole through the cover's top edge
POCKET = 24.4  # reach of the lugs' pockets
LIP = 1.4  # straight part of the edge the lugs lock under; below it leans at 45 degrees
LUG_PLAY = 0.2  # under the leaning edge, more than one printed layer
FACE_CHAMFER = 1.2  # leaves an upright edge to grip
LUG_TIP = POCKET - 0.25
CATCH_RADIUS, CATCH_PRESS = 0.8, 0.25  # a rib in each pocket that a lug presses past, so the crown stays locked
CATCH_BEHIND = 2.6  # degrees behind a locked lug
HEEL = 6.0  # degrees at a lug's back end that meet the catch; the rest is set back and turns freely
HEEL_PROUD = 0.3
LEAD_IN = ((3.0, 0.45), (3.0, 0.2))  # degrees at a lug's front end, and how much lower each stands
GRIP_RIBS, GRIP_RIB_RADIUS, GRIP_CRUSH = 6, 0.5, 0.10


def crown(body_top) -> Manifold:
    """`body_top` is the height of the cover's own top edge, which the crown's rim sits on."""
    r, top = d.OUTER_RADIUS, body_top + d.CROWN_THICK
    low = body_top - d.CROWN_SEAT + 0.05
    face = revolved([(0, body_top), (r, body_top), (r, top - FACE_CHAMFER), (r - FACE_CHAMFER, top), (0, top)])
    body = [face, ring(RING_IN, RING_OUT, low, body_top + 0.01)]
    for k in range(LUGS):
        body += [turned(piece, k * 360 / LUGS) for piece in _lug(body_top, low)]
    for k in range(GRIP_RIBS):
        at = RING_OUT - GRIP_RIB_RADIUS + (HOLE - RING_OUT) + GRIP_CRUSH
        body.append(turned(cylinder(GRIP_RIB_RADIUS, body_top - LIP, body_top + 0.01, at, 0, 32), 30 + k * 360 / GRIP_RIBS))
    return single_body("crown", union(body) - lettering.on_top(eclipse_art(), top))


def seat(body_top) -> Manifold:
    """What the cover's top edge must leave open for the crown."""
    low = body_top - d.CROWN_SEAT - 1
    cutters = [plate(disc(HOLE), low, body_top + 1)]
    spare = 1.5
    for k in range(LUGS):
        middle = k * 360 / LUGS
        # Drop in here, then turn: the pocket's far wall is the end of the turn.
        entry = middle + LOCK_TURN
        cutters.append(
            revolved(
                [(HOLE - 1, low), (POCKET, low), (POCKET, body_top + 1), (HOLE - 1, body_top + 1)],
                LUG_SPAN + 2 * spare,
                entry - LUG_SPAN / 2 - spare,
            )
        )
        cutters.append(
            revolved(
                [
                    (HOLE - 1, low),
                    (POCKET, low),
                    (POCKET, _lean(body_top, POCKET)),
                    (HOLE, _lean(body_top, HOLE)),
                    (HOLE - 1, _lean(body_top, HOLE)),
                ],
                LUG_SPAN + LOCK_TURN + 2 * spare,
                middle - LUG_SPAN / 2 - spare,
            )
        )
    catch_at = LUG_TIP - CATCH_PRESS + CATCH_RADIUS
    catches = [
        turned(cylinder(CATCH_RADIUS, low, body_top, catch_at, 0, 32), k * 360 / LUGS + LUG_SPAN / 2 + CATCH_BEHIND) for k in range(LUGS)
    ]
    return union(cutters) - union(catches)


def _lean(body_top, radius):
    """Height of the leaning face the lugs lock under."""
    return body_top - LIP - (radius - HOLE)


def _lug(body_top, low):
    """One lug in sectors, front to back in the direction it locks: lead-in steps, plain middle, heel."""
    at = -LUG_SPAN / 2
    for degrees, lower in LEAD_IN:
        yield revolved(_lug_profile(body_top - lower, low, LUG_TIP - HEEL_PROUD), degrees + 0.01, at)
        at += degrees
    yield revolved(_lug_profile(body_top, low, LUG_TIP - HEEL_PROUD), LUG_SPAN / 2 - at, at)
    yield revolved(_lug_profile(body_top, low, LUG_TIP), HEEL, LUG_SPAN / 2 - HEEL)


def _lug_profile(body_top, low, tip):
    return [
        (RING_IN + 1, low),
        (tip, low),
        (tip, max(low + 0.01, _lean(body_top, tip) - LUG_PLAY)),
        (RING_OUT, _lean(body_top, RING_OUT) - LUG_PLAY),
        (RING_IN + 1, _lean(body_top, RING_OUT) - LUG_PLAY),
    ]


def eclipse_art() -> CrossSection:
    """Totality: a dark disc inside a thin corona with long and short rays."""
    shapes = [disc(9.6) - disc(8.2)]
    for k in range(24):
        inner, outer = 11.4, (20.5 if k % 6 == 0 else 16.8 if k % 2 == 0 else 14.2)
        shapes.append(outline([(inner, -0.65), (outer, -0.45), (outer, 0.45), (inner, 0.65)]).rotate(k * 15))
    return CrossSection.compose(shapes)
