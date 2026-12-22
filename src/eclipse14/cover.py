"""The twist-on cover: a ridged bore that glides down the frame, seven eclipse windows, and the closing click."""

from manifold3d import CrossSection, Manifold

from . import cover_click, crown, lettering
from . import dimensions as d
from .screw import key_sector, ridged
from .solids import bar_x, cylinder_x, disc, outline, plate, revolved, single_body, union

ROOF_CLEARANCE = 0.8  # over the cap when closed
SUN = 4.4  # radius of a window
# Where the moon's centre stands in front of the sun, in sun radii, from Sunday down to Saturday. None: no moon.
PHASES = (None, -1.25, -0.55, "total", 0.55, 1.25, None)
CORONA = 1.3  # width of the ring of light at totality
TIE_HALF = 0.85  # half width of the posts that hold the dark disc at totality
HORN = 0.28  # radius left on a crescent's horns
BEVEL = 1.15  # sloped rim outside each window
TIE_RECESS = 0.85  # the posts sit back from the surface, so the ring looks unbroken
GROOVE_WIDE, GROOVE_DEEP = 1.2, 0.8  # seam groove down the back
RIM_CHAMFER = 0.4
NAME, NAME_HEIGHT, NAME_BELOW, NAME_DEPTH = "ECLIPSE 14", 5.0, 6.0, 0.7
ARROW_AT = 3.6


def ceiling(levels=d.LEVELS):
    return d.body_top(levels) + d.CAP_TOP - d.BODY_TOP + ROOF_CLEARANCE


def edge_top(levels=d.LEVELS):
    """Height of the cover's own top edge, where the crown sits."""
    return ceiling(levels) + d.CROWN_SEAT


def cover(levels=d.LEVELS, name=NAME) -> Manifold:
    """Drawn COVER_LIFT up its screw from closed, so its rim clears the foot by that much."""
    rim, roof, top, r = d.COVER_LIFT, ceiling(levels), edge_top(levels), d.OUTER_RADIUS
    shell = revolved([(0, rim), (r - RIM_CHAMFER, rim), (r, rim + RIM_CHAMFER), (r, top), (0, top)])
    cuts = [
        ridged(rim - 1, roof, d.RIDGE_RADIUS + d.SCREW_GAP),
        key_sector(rim - 1, roof, d.RIDGE_RADIUS - 1, d.RIDGE_RADIUS + d.RIDGE_HEIGHT + d.SCREW_GAP + 0.15, d.KEY_HALF + d.KEY_SLACK),
        crown.seat(top),
        *cover_click.recesses(),
        _seam_groove(rim, top),
    ]
    for level in range(levels):
        cuts.append(window(PHASES[levels - 1 - level] if levels == d.LEVELS else "total", d.drawer_floor(level) + d.DRAWER_HEIGHT / 2))
    cuts.append(lettering.on_round(lettering.arrow(), r, rim + ARROW_AT, d.KEY_ANGLE + d.TURN * rim))
    if name:
        cuts.append(lettering.on_round(lettering.word(name, NAME_HEIGHT), r, roof - NAME_BELOW, depth=NAME_DEPTH))
    return single_body("cover", shell - union(cuts))


def window(phase, height) -> Manifold:
    """One eclipse window, right through the wall, with its sloped rim."""
    inside, outside = d.RIDGE_RADIUS - 6, d.OUTER_RADIUS + 2
    sun = disc(SUN, sides=128)
    if phase is None:
        return _through(sun, inside, outside, height) + _rim(SUN, height)
    if phase == "total":
        return _totality(sun, inside, outside, height)
    crescent = sun - disc(SUN, phase * SUN, 0, 128)
    moon = cylinder_x(SUN, inside, outside + 2, phase * SUN, height)
    return _through(crescent.offset(-HORN).offset(HORN), inside, outside, height) + (_rim(SUN, height) - moon)


def _through(shape: CrossSection, x0, x1, height):
    """A flat outline in (y, height) pushed through the wall along X."""
    return bar_x(shape, x0, x1).translate((0, 0, height))


def _rim(radius, height, deep=BEVEL):
    """A cone that opens outward at 45 degrees from `deep` below the surface."""
    out = 0.65
    return cylinder_x(radius, d.OUTER_RADIUS - deep, d.OUTER_RADIUS + out, 0, height, end_radius=radius + deep + out)


def _totality(sun, inside, outside, height):
    dark = SUN - CORONA
    ring_of_light = sun - disc(dark, sides=128) - outline([(-TIE_HALF, -9), (TIE_HALF, -9), (TIE_HALF, 9), (-TIE_HALF, 9)])
    through = _through(ring_of_light.offset(-0.25).offset(0.25), inside, outside, height)
    # The dark disc flares toward the posts at 45 degrees, so it prints without support.
    keep = cylinder_x(dark + TIE_RECESS, d.OUTER_RADIUS - TIE_RECESS, d.OUTER_RADIUS, 0, height, end_radius=dark) + cylinder_x(
        dark, d.OUTER_RADIUS - 0.01, d.OUTER_RADIUS + 2, 0, height
    )
    return through + (_rim(SUN, height, TIE_RECESS) - keep)


def _seam_groove(rim, top):
    """A groove down the back that hides where each printed layer starts."""
    r, over = d.OUTER_RADIUS, 0.5
    wide = GROOVE_WIDE / 2 * (GROOVE_DEEP + over) / GROOVE_DEEP
    return plate([(-r - over, -wide), (-r + GROOVE_DEEP, 0), (-r - over, wide)], rim - 1, top + 1)
