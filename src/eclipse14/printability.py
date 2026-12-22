"""Does a part, turned the way it prints, build on itself? Each layer is compared with the one below."""

from dataclasses import dataclass

import numpy as np
from manifold3d import CrossSection, JoinType

LAYER = 0.16
SPECK = 0.05  # mm2; smaller slivers print as nothing


@dataclass
class Unsupported:
    height: float
    area: float
    box: tuple  # x0, y0, x1, y1
    floating: bool  # touches nothing below at all, so there is nothing to start from
    reach: float  # how far it sticks out past what is below


def overhangs(solid, layer=LAYER, steepest=55.0):
    """Every region that sticks out further than an overhang of `steepest` degrees from upright allows."""
    x0, y0, z0, x1, y1, z1 = solid.bounding_box()
    allowed = layer * np.tan(np.radians(steepest)) + 0.02
    below = solid.slice(z0 + layer / 2)
    found = []
    for middle in np.arange(z0 + 1.5 * layer, z1, layer):
        here = solid.slice(middle)
        for piece in here.decompose():
            if piece.area() > SPECK and (piece ^ below).area() < SPECK / 5:
                found.append(_describe(piece, middle - z0, True, below))
        if not found or found[-1].height != middle - z0 or not found[-1].floating:
            out = here - below.offset(allowed, JoinType.Round, 2.0, 24)
            for piece in out.decompose():
                if piece.area() > SPECK:
                    found.append(_describe(piece, middle - z0, False, below))
        below = here
    return found


def _describe(piece: CrossSection, height, floating, below):
    box = piece.bounds()
    reach = 0.0
    grown = piece
    for step in np.arange(0.2, 12.0, 0.2):
        grown = piece - below.offset(step, JoinType.Round, 2.0, 24)
        if grown.area() < SPECK / 5:
            break
        reach = step
    return Unsupported(round(float(height), 2), round(piece.area(), 2), tuple(round(v, 1) for v in box), floating, round(float(reach), 1))


def grouped(found, near=0.8):
    """Join reports that belong to one feature climbing through several layers."""
    groups = []
    for item in found:
        for group in groups:
            last = group[-1]
            if (
                item.height - last.height < near
                and item.box[0] < last.box[2] + 1
                and last.box[0] < item.box[2] + 1
                and item.box[1] < last.box[3] + 1
                and last.box[1] < item.box[3] + 1
            ):
                group.append(item)
                break
        else:
            groups.append([item])
    return groups


def report(name, solid, **options):
    lines = []
    for group in grouped(overhangs(solid, **options)):
        kind = "FLOATS" if any(item.floating for item in group) else "overhang"
        size = f"{len(group)} layers, {max(i.area for i in group)} mm2, reach {max(i.reach for i in group)} mm"
        x0, y0, x1, y1 = group[0].box
        lines.append(f"{name}: {kind} from {group[0].height} mm, {size}, at x {x0}..{x1}, y {y0}..{y1}")
    return lines
