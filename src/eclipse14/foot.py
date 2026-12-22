"""The knurled foot. It is the grip for twisting the cover, and prints flat on its base."""

import numpy as np
from manifold3d import Manifold

from . import dimensions as d
from . import joint, lettering
from .solids import disc, from_arrays, revolved, single_body

BASE_CHAMFER, RIM_CHAMFER = 0.8, 0.35
# Two sets of grooves cross at 45 degrees and leave diamonds.
GROOVES = 38  # in each set
KNURL_DEEP = 0.62
DIAMOND_FLAT = 0.10  # taken off each diamond's point, so it is kind to fingers
SMOOTH_BELOW, SMOOTH_ABOVE = 1.45, 0.9  # plain bands at the base and at the rim that meets the cover
POINTS_ROUND, POINTS_UP = 20 * GROOVES, 170


def foot() -> Manifold:
    low, r = -d.FOOT_HEIGHT, d.OUTER_RADIUS
    body = revolved(
        [(0, low), (r - BASE_CHAMFER, low), (r, low + BASE_CHAMFER), (r, -RIM_CHAMFER), (r - RIM_CHAMFER, 0), (0, 0)], sides=POINTS_ROUND
    )
    body ^= _knurled(low, 0.0)
    body -= joint.socket(joint.FOOT).mirror((0, 0, 1))
    crescent = (disc(9.0) - disc(8.0, 3.6, 0)).offset(-0.4).offset(0.4)
    body -= lettering.on_top(crescent.mirror((1, 0)), lettering.ENGRAVE).mirror((0, 0, 1)).translate((0, 0, low))
    return single_body("foot", body)


def _knurled(low, high):
    """A round bar, a little longer than the foot, with the knurl cut into its side."""
    from_z, to_z = low + SMOOTH_BELOW, high - SMOOTH_ABOVE
    heights = np.r_[low - 1, np.linspace(from_z, to_z, POINTS_UP), high + 1]
    turn = np.linspace(0, 2 * np.pi, POINTS_ROUND, endpoint=False)
    across, up = np.meshgrid(GROOVES * turn / (2 * np.pi), heights)
    climb = GROOVES * up / (2 * np.pi * d.OUTER_RADIUS)  # as many grooves up as across makes 45 degrees
    # Distance from the nearest groove of each set: 0 in a groove, 1 midway between two.
    to_groove = np.minimum(*(np.abs(2 * ((across + way * climb) % 1) - 1) for way in (1, -1)))
    cut = np.maximum((1 - to_groove) * KNURL_DEEP, DIAMOND_FLAT)
    cut = np.minimum(cut, np.clip(np.minimum(up - from_z, to_z - up), 0, None))  # runs out at 45 degrees into the bands
    return _lathe(d.OUTER_RADIUS - cut, turn, heights)


def _lathe(radii, turn, heights):
    """A closed solid from a radius for every direction at every height."""
    rows, around = radii.shape
    side = np.column_stack([(radii * np.cos(turn)).ravel(), (radii * np.sin(turn)).ravel(), np.repeat(heights, around)])
    ends = [[0, 0, heights[0]], [0, 0, heights[-1]]]
    here = np.arange(around)
    after = np.roll(here, -1)
    start = np.arange(rows - 1)[:, None] * around
    a, b, above_a, above_b = ((start + shift).ravel() for shift in (here, after, here + around, after + around))
    top = (rows - 1) * around
    faces = [
        np.column_stack([a, b, above_b]),
        np.column_stack([a, above_b, above_a]),
        np.column_stack([np.full(around, rows * around), after, here]),
        np.column_stack([np.full(around, rows * around + 1), top + here, top + after]),
    ]
    return from_arrays(np.vstack([side, ends]), np.vstack(faces))
