"""Words and icons as flat outlines, and the cutters that engrave them."""

from functools import lru_cache
from math import cos, radians, sin

import numpy as np
from manifold3d import CrossSection, FillRule, Manifold
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath

from .solids import disc, outline, plate

FONT = FontProperties(family="DejaVu Sans", weight="bold")  # ships with matplotlib, so every build matches
ENGRAVE = 0.5  # deep enough to read once a 0.4 mm nozzle has rounded the edges
LETTER_SPACE = 0.10  # extra space between letters, in letter heights


@lru_cache(None)
def word(text, height):
    """A word centred on the origin, `height` tall in its capitals."""
    letters, cursor = [], 0.0
    capital = TextPath((0, 0), "E", size=100, prop=FONT).get_extents().height
    for character in text:
        if character == " ":
            cursor += 45
            continue
        path = TextPath((0, 0), character, size=100, prop=FONT)
        shape = CrossSection([p[:-1] for p in path.to_polygons()], fillrule=FillRule.EvenOdd)
        left, _, right, _ = shape.bounds()
        letters.append(shape.translate((cursor - left, 0)))
        cursor += right - left + capital * LETTER_SPACE
    joined = CrossSection.compose(letters)
    left, low, right, high = joined.bounds()
    scale = height / capital
    return joined.translate((-(left + right) / 2, -capital / 2)).scale((scale, scale))


def sun(radius=3.6):
    """A disc with eight short rays."""
    rays = []
    for k in range(8):
        a = radians(22.5 + 45 * k)
        inner, outer = 0.74 * radius, 0.9 * radius
        ends = [disc(0.125 * radius, r * cos(a), r * sin(a), 32) for r in (inner, outer)]
        rays.append(CrossSection.batch_hull(ends))
    return CrossSection.compose([disc(0.52 * radius, sides=64)] + rays)


def moon(radius=3.6):
    """A crescent with rounded horns."""
    crescent = disc(radius, sides=96) - disc(0.86 * radius, 0.5 * radius, 0.17 * radius, 96)
    return crescent.offset(-0.3).offset(0.3)


def on_flat(shape, face_x, height, side=1, depth=ENGRAVE):
    """Cutter for a flat end that faces +X (side 1) or -X (side -1). It reads the right way round from outside."""
    cutter = shape.extrude(depth + 1.0).transform(np.array([[0, 0, 1, face_x - depth], [1, 0, 0, 0], [0, 1, 0, height]], float))
    return cutter if side == 1 else cutter.rotate((0, 0, 180))


def on_round(shape, radius, height, facing=0.0, depth=ENGRAVE) -> Manifold:
    """Cutter for a round wall, centred on the direction `facing` in degrees."""
    flat = shape.extrude(depth + 1.0).refine_to_length(0.6)

    def wrap(points):
        around = points[:, 0] / radius + radians(facing)
        reach = radius - depth + points[:, 2]
        return np.column_stack([reach * np.cos(around), reach * np.sin(around), points[:, 1] + height])

    return flat.warp_batch(wrap)


def on_top(shape, height, depth=ENGRAVE):
    return plate(shape, height - depth, height + 1.0)


def arrow(width=3.2, length=3.6):
    """A pointer whose tip is down."""
    return outline([(-width / 2, length / 2), (width / 2, length / 2), (0, -length / 2)])
