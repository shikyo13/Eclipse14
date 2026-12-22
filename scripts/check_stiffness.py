"""Stress check of a drawer's spring arm: bent over the crest, and shoved against its stop.

    python scripts/check_stiffness.py

The part is cut into small bricks from its own layer outlines and solved as linear elastic PLA, held where the rest of
the drawer carries on. Plastic is assumed solid and equally stiff in every direction, 2800 N/mm2.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import cg

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from eclipse14 import detent, drawer  # noqa: E402
from eclipse14 import dimensions as d  # noqa: E402

POISSON = 0.35


def bricks(solid, box, size):
    """True where a brick's middle is inside the part. Indexed [x, y, z]."""
    counts = [int(round((box[i + 3] - box[i]) / size[i])) for i in range(3)]
    filled = np.zeros(counts, bool)
    for k in range(counts[2]):
        picture = Image.new("L", (counts[0], counts[1]), 0)
        pen = ImageDraw.Draw(picture)
        rings = solid.slice(box[2] + (k + 0.5) * size[2]).to_polygons()
        for ring in sorted(rings, key=lambda r: -abs(_area(r))):
            points = [((x - box[0]) / size[0] - 0.5, (y - box[1]) / size[1] - 0.5) for x, y in ring]
            pen.polygon(points, fill=1 if _area(ring) > 0 else 0)
        filled[:, :, k] = np.array(picture, bool).T
    return filled


def _area(ring):
    x, y = np.asarray(ring).T
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def _brick_matrices(size):
    """Stiffness of one brick, and the matrix that gives stress at its middle from its corner movements."""
    lam = detent.PLA_STIFFNESS * POISSON / ((1 + POISSON) * (1 - 2 * POISSON))
    mu = detent.PLA_STIFFNESS / (2 * (1 + POISSON))
    elastic = np.diag([2 * mu] * 3 + [mu] * 3)
    elastic[:3, :3] += lam
    corners = np.array([[x, y, z] for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)], float)

    def strain(point):
        slopes = np.empty((8, 3))
        for a in range(3):
            b, c = [i for i in range(3) if i != a]
            slopes[:, a] = corners[:, a] * (1 + corners[:, b] * point[b]) * (1 + corners[:, c] * point[c]) / 4 / size[a]
        matrix = np.zeros((6, 24))
        for i in range(3):
            matrix[i, i::3] = slopes[:, i]
        for row, (i, j) in enumerate(((0, 1), (1, 2), (0, 2)), 3):
            matrix[row, i::3], matrix[row, j::3] = slopes[:, j], slopes[:, i]
        return matrix

    gauss = 1 / np.sqrt(3)
    stiffness = sum(strain(p).T @ elastic @ strain(p) for p in corners * gauss) * np.prod(size) / 8
    return stiffness, elastic @ strain(np.zeros(3))


def solve(filled, size, held, loaded, axis):
    """Push the `loaded` corners with 1 N in all along `axis` (0 x, 1 y). Returns their movement that way and the
    stress in every brick."""
    nx, ny, nz = filled.shape
    index = np.arange((nx + 1) * (ny + 1) * (nz + 1)).reshape(nx + 1, ny + 1, nz + 1)
    where = np.argwhere(filled)
    offsets = np.array([[x, y, z] for z in (0, 1) for y in (0, 1) for x in (0, 1)])
    corners = np.stack([index[tuple((where + o).T)] for o in offsets], axis=1)
    used, compact = np.unique(corners, return_inverse=True)
    compact = compact.reshape(corners.shape)
    freedoms = (compact[:, :, None] * 3 + np.arange(3)).reshape(len(where), 24)
    one, stress_of = _brick_matrices(size)
    rows, columns = np.repeat(freedoms, 24, axis=1).ravel(), np.tile(freedoms, (1, 24)).ravel()
    whole = coo_matrix((np.tile(one.ravel(), len(where)), (rows, columns)), shape=(3 * len(used),) * 2).tocsr()
    grid = np.stack(np.unravel_index(used, index.shape), axis=1)
    fixed, pressed = held(grid), loaded(grid)
    if not pressed.any() or not fixed.any():
        raise ValueError("nothing is held or nothing is pressed")
    force = np.zeros(3 * len(used))
    force[np.flatnonzero(pressed) * 3 + axis] = 1 / pressed.sum()
    free = np.repeat(~fixed, 3)
    inner = whole[free][:, free]
    scale = diags(1 / np.sqrt(inner.diagonal()))
    answer, trouble = cg(scale @ inner @ scale, scale @ force[free], rtol=1e-6, maxiter=20000)
    if trouble:
        raise RuntimeError("the solve did not settle")
    movement = np.zeros(3 * len(used))
    movement[free] = scale @ answer
    stress = movement[freedoms] @ stress_of.T
    return movement[np.flatnonzero(pressed) * 3 + axis].mean(), stress, where


def von_mises(s):
    return np.sqrt(0.5 * ((s[:, 0] - s[:, 1]) ** 2 + (s[:, 1] - s[:, 2]) ** 2 + (s[:, 2] - s[:, 0]) ** 2) + 3 * (s[:, 3:] ** 2).sum(axis=1))


SIZE = (0.21, d.ARM_THICK / 6, 0.8)  # six bricks through the arm, ten up it
LOW_Y = drawer.ARM_INSIDE - 23 * SIZE[1]  # lined up with the arm
BOX = (-17.9, LOW_Y, 0.0, 10.24, LOW_Y + 41 * SIZE[1], 13.6)  # the arm, its root and the wall behind it
HARD_SHOVE = 40.0  # N, a firm push with a thumb after the drawer has reached its stop


def _held(filled):
    """Everything that carries on into the rest of the drawer."""

    def held(g):
        well_side = g[:, 1] <= 1
        above = g[:, 2] == filled.shape[2]
        beyond = (g[:, 0] == filled.shape[0]) & (g[:, 1] < (d.DRAWER_HALF_WIDTH - 2 - BOX[1]) / SIZE[1])
        corner = g[:, 0] == 0
        return well_side | above | beyond | corner

    return held


def _report(title, stress, where, load, skip):
    worst = np.argmax(np.where(skip(where), 0, von_mises(stress)))
    spot = np.array(BOX[:2]) + (where[worst, :2] + 0.5) * SIZE[:2]
    print(f"{title}: worst stress {von_mises(stress)[worst] * load:.0f} N/mm2 at x {spot[0]:.1f}, y {spot[1]:.1f}")


def bent_over_crest(filled, nose):
    def loaded(g):
        near = (np.abs(g[:, 0] - nose) <= 1) & (g[:, 2] <= d.ARM_HEIGHT / SIZE[2])
        return near & (g[:, 1] == g[near][:, 1].max())

    moved, stress, where = solve(filled, SIZE, _held(filled), loaded, 1)
    print(f"arm: {1 / moved:.2f} N/mm solved, {detent.arm_stiffness():.2f} N/mm by the formula the feel is drawn with")
    _report(
        f"bent {d.CREST_BEND} mm, pushing {d.CREST_BEND / moved:.1f} N", stress, where, d.CREST_BEND / moved, lambda w: w[:, 0] > nose - 4
    )


def shoved_at_stop(filled, nose):
    """The stop bears on the side of the round nose and pulls the arm along its length."""
    level = round((d.NOSE_FREE - d.NOSE_RADIUS - BOX[1]) / SIZE[1])

    def loaded(g):
        near = (g[:, 0] < nose) & (np.abs(g[:, 1] - level) <= 1) & (g[:, 2] <= d.ARM_HEIGHT / SIZE[2])
        return near & (g[:, 0] >= g[near][:, 0].min()) & (g[:, 0] <= g[near][:, 0].min() + 1)

    _, stress, where = solve(filled, SIZE, _held(filled), loaded, 0)
    _report(
        f"shoved {HARD_SHOVE:.0f} N against its stop",
        stress,
        where,
        HARD_SHOVE,
        lambda w: (np.abs(w[:, 0] - nose) < 8) & (w[:, 1] > level - 4),
    )


if __name__ == "__main__":
    part = bricks(drawer.drawer(""), BOX, SIZE)
    nose_at = round((d.NOSE_OFFSET - BOX[0]) / SIZE[0])
    bent_over_crest(part, nose_at)
    shoved_at_stop(part, nose_at)
