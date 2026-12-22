"""The fluted foot. It is the grip for twisting the cover, and prints flat on its base."""

from manifold3d import Manifold

from . import dimensions as d
from . import joint, lettering
from .solids import cylinder, disc, revolved, single_body, turned, union

BASE_CHAMFER, RIM_CHAMFER = 0.8, 0.35
FLUTES, FLUTE_RADIUS, FLUTE_AT = 36, 1.65, d.OUTER_RADIUS + 0.95


def foot() -> Manifold:
    low, r = -d.FOOT_HEIGHT, d.OUTER_RADIUS
    body = revolved([(0, low), (r - BASE_CHAMFER, low), (r, low + BASE_CHAMFER), (r, -RIM_CHAMFER), (r - RIM_CHAMFER, 0), (0, 0)])
    flute = cylinder(FLUTE_RADIUS, low - 1, 1, FLUTE_AT, 0, 48)
    body -= union([turned(flute, k * 360 / FLUTES) for k in range(FLUTES)])
    body -= joint.socket(joint.FOOT).mirror((0, 0, 1))
    crescent = (disc(9.0) - disc(8.0, 3.6, 0)).offset(-0.4).offset(0.4)
    body -= lettering.on_top(crescent.mirror((1, 0)), lettering.ENGRAVE).mirror((0, 0, 1)).translate((0, 0, low + 0.0))
    return single_body("foot", body)
