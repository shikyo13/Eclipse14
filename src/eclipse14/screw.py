"""The seven-ridge screw the cover glides down, and the key that lets it start one way only."""

from math import ceil

import numpy as np
from manifold3d import CrossSection

from . import dimensions as d
from .solids import outline, polar

SLICE = 0.6  # mm between the twisted cross sections
SIDES = 336  # points round the ridges


def ridged(z0, z1, radius):
    """A column with seven rounded ridges that climb at the screw's lead. Its phase depends only on height, so any two
    pieces made here match wherever they meet."""
    angles = np.linspace(0, 360, SIDES, endpoint=False)
    reach = radius + d.RIDGE_HEIGHT * np.cos(np.radians(d.RIDGES * angles))
    shape = outline(np.column_stack([reach * np.cos(np.radians(angles)), reach * np.sin(np.radians(angles))]))
    return _twisted(shape, z0, z1)


def key_sector(z0, z1, inner, outer, half_angle):
    """A piece of ring that follows the screw, centred on the keyed trough."""
    near = np.linspace(d.KEY_ANGLE - half_angle, d.KEY_ANGLE + half_angle, 33)
    points = [polar(outer, a) for a in near] + [polar(inner, a) for a in near[::-1]]
    return _twisted(outline(points), z0, z1)


def _twisted(shape: CrossSection, z0, z1):
    height = z1 - z0
    turned = shape.rotate(d.TURN * z0)
    return turned.extrude(height, ceil(height / SLICE), d.TURN * height).translate((0, 0, z0))


def screwed(solid, lift):
    """Raise a part along the screw."""
    return solid.rotate((0, 0, d.TURN * lift)).translate((0, 0, lift))
