"""The cap on top of the frame: a full circle of ridges that guides the cover on, with the key that lets it start one
way only. A sun and a moon on top show which way round the drawers go. It prints upside down."""

from manifold3d import Manifold

from . import dimensions as d
from . import joint, lettering
from .screw import key_sector, ridged
from .solids import disc, single_body, union

EDGE_STEPS, EDGE = 5, 0.9  # rounded upper edge
CORONA_OUT, CORONA_WIDE = 13.2, 1.2
MARK_AT, MARK_RADIUS = 18.4, 3.2  # sun over the day ends of the drawers, moon over the night ends


def cap(levels=d.LEVELS) -> Manifold:
    low = d.body_top(levels)
    top = low + d.CAP_TOP - d.BODY_TOP
    parts = [
        ridged(low, top - EDGE, d.RIDGE_RADIUS),
        key_sector(low, top - EDGE, d.RIDGE_RADIUS - 2, d.RIDGE_RADIUS + d.RIDGE_HEIGHT, d.KEY_HALF),
    ]
    for k in range(EDGE_STEPS):
        z0, z1 = top - EDGE + EDGE * k / EDGE_STEPS, top - EDGE + EDGE * (k + 1) / EDGE_STEPS
        parts.append(ridged(z0 - 1e-3, z1, d.RIDGE_RADIUS - EDGE * (k + 1) / EDGE_STEPS))
    body = union(parts) - joint.socket(joint.CAP).translate((0, 0, low))
    arrow = lettering.arrow().rotate(90).translate((21.4, 0)).rotate(d.KEY_ANGLE + d.TURN * top)
    corona = disc(CORONA_OUT) - disc(CORONA_OUT - CORONA_WIDE)
    day, night = lettering.sun(MARK_RADIUS).translate((MARK_AT, 0)), lettering.moon(MARK_RADIUS).translate((-MARK_AT, 0))
    body -= union([lettering.on_top(shape, top) for shape in (arrow, corona, day, night)])
    return single_body("cap", body)
