"""The cover's closing click.

Two rounded pads on the frame, 3 mm above the foot, drop into two recesses in the cover's bore. The shapes and the
0.744 mm press are measured from the Helix 7 pill tower, whose click this copies; nothing bends, the plastic gives a
little where the two meet. Below each recess a channel follows the screw to the cover's rim, so the cover glides on
and meets the click only over its last 2.5 mm.
"""

import json
from math import atan, cos, radians, sin
from pathlib import Path

import numpy as np

from . import dimensions as d
from .screw import screwed
from .solids import from_arrays

MEASURED = json.loads((Path(__file__).parent / "helix_click_measured.json").read_text())
PAD_ALONG, PAD_ACROSS = 2.92, 2.65
PAD_ROUND_SIDE, PAD_ROUND_TOP = 0.6, 0.55
PRESS, SPARE = 0.744, 0.141  # how far a pad presses past the edge; room left once it is home
PAD_HEIGHT = d.SCREW_GAP + PRESS
PAD_Z, PAD_RIDGES = 3.0, (2, 5)
CHANNEL_HALF = 2.2
# The measured recess is shorter than the pad's flat top. Stretched along the turn, the pad drops fully in and the
# cover closes onto the foot; depth, edge and chamfer stay as measured.
RECESS_STRETCH = 1.75
RIDGE_TOP = d.RIDGE_RADIUS + d.RIDGE_HEIGHT
BORE_AT_RIDGE = RIDGE_TOP + d.SCREW_GAP
GRID = 0.05


def pads():
    """The two pads, in tower coordinates."""
    half_across, half_along = PAD_ACROSS / 2 + 2 * GRID, PAD_ALONG / 2 + 2 * GRID
    xs = np.arange(-half_across, half_across + 1e-9, GRID)
    ys = np.arange(-half_along, half_along + 1e-9, GRID)
    vertices, faces = _height_field(xs, ys, _pad_surface(*np.meshgrid(xs, ys)), -0.6)
    return [from_arrays(_on_ridge(vertices, ridge), faces) for ridge in PAD_RIDGES]


def recesses():
    """Cutters for the recess, edge, chamfer and channel, in the coordinates of the cover as drawn."""
    start = _recess_profile()[0][0, 0]
    xs = np.linspace(-CHANNEL_HALF, CHANNEL_HALF, 23)
    ys = np.arange(start, 9.0 + 1e-9, GRID)
    vertices, faces = _height_field(xs, ys, _channel_floor(np.meshgrid(xs, ys)[1]), -1.0)
    return [screwed(from_arrays(_on_ridge(vertices, ridge), faces), d.COVER_LIFT) for ridge in PAD_RIDGES]


def _pad_surface(x, y):
    qx = np.abs(x) - (PAD_ACROSS / 2 - PAD_ROUND_SIDE)
    qy = np.abs(y) - (PAD_ALONG / 2 - PAD_ROUND_SIDE)
    outside = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - PAD_ROUND_SIDE
    inside = -outside
    round_edge = PAD_HEIGHT - PAD_ROUND_TOP + np.sqrt(np.clip(PAD_ROUND_TOP**2 - (PAD_ROUND_TOP - inside) ** 2, 0, None))
    top = np.where(inside >= PAD_ROUND_TOP, PAD_HEIGHT, round_edge)
    return np.where(inside >= 0, top, -0.6)


def _recess_profile():
    """The measured recess from its deepest point toward its exit, its edge width, and the chamfer after it."""
    recess = np.array(MEASURED["recess"]["recess_toward_window"])
    recess[:, 0] = (recess[:, 0] - recess[np.argmax(recess[:, 1]), 0]) * RECESS_STRETCH
    chamfer = np.array(MEASURED["recess"]["chamfer"])
    chamfer[:, 0] += recess[-1, 0]
    return recess, MEASURED["recess"]["edge_width_mm"], chamfer


def _channel_floor(along):
    recess, edge, chamfer = _recess_profile()
    deepest = d.SCREW_GAP + PRESS + SPARE
    slope = (chamfer[-1, 1] - chamfer[-4, 1]) / (chamfer[-1, 0] - chamfer[-4, 0])
    runs_out = chamfer[-1, 0] + (deepest - d.SCREW_GAP - chamfer[-1, 1]) / slope
    at = np.r_[recess[:, 0], recess[-1, 0] + edge, chamfer[:, 0], runs_out, 9.0]
    depth = np.r_[d.SCREW_GAP + recess[:, 1], d.SCREW_GAP, d.SCREW_GAP + chamfer[:, 1], deepest, deepest]
    order = np.argsort(at)
    return np.interp(along, at[order], depth[order])


def _on_ridge(points, ridge):
    """Lay points drawn flat (x across the pad's path, y along it, z out from the ridge) onto a ridge of the screw."""
    path = atan(BORE_AT_RIDGE * radians(d.TURN))
    x, y, z = points.T
    around = -sin(path) * y - cos(path) * x
    angle = radians(ridge * 360 / d.RIDGES + d.TURN * PAD_Z) + around / BORE_AT_RIDGE
    radius = RIDGE_TOP + z
    return np.column_stack([radius * np.cos(angle), radius * np.sin(angle), PAD_Z - cos(path) * y + sin(path) * x])


def _height_field(xs, ys, top, bottom):
    """Vertices and faces of a closed block whose top follows `top` over a grid."""
    nx, ny = len(xs), len(ys)
    flat_x, flat_y = (g.ravel() for g in np.meshgrid(xs, ys))
    upper = np.column_stack([flat_x, flat_y, np.maximum(top, bottom + 0.01).ravel()])
    lower = np.column_stack([flat_x, flat_y, np.full(nx * ny, bottom)])
    grid = np.arange(nx * ny).reshape(ny, nx)
    a, b, c, e = grid[:-1, :-1].ravel(), grid[:-1, 1:].ravel(), grid[1:, 1:].ravel(), grid[1:, :-1].ravel()
    under = nx * ny
    faces = [np.column_stack(f) for f in ((a, b, c), (a, c, e), (a + under, c + under, b + under), (a + under, e + under, c + under))]
    rim = np.r_[grid[0, :], grid[1:, -1], grid[-1, -2::-1], grid[-2:0:-1, 0]]
    after = np.roll(rim, -1)
    faces += [np.column_stack([rim, rim + under, after + under]), np.column_stack([rim, after + under, after])]
    return np.vstack([upper, lower]), np.vstack(faces)
