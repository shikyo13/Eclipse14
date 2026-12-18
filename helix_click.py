import json
from functools import lru_cache
from math import atan, cos, degrees, radians, sin
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh

import model as m

ROOT = Path(__file__).resolve().parent
MEASURED = json.loads((ROOT / "click.json").read_text())
PAD_ALONG, PAD_ACROSS = 2.92, 2.65           # measured footprint (round the wall x up the wall)
PAD_ROUND_SIDE, PAD_ROUND_TOP = 0.6, 0.55    # corner and top rounding: the measured top is 1.84 x 1.35 mm
HELIX_H, PRESS, SPARE = 0.90, 0.744, 0.141   # pad height; how far it presses past the edge; spare when seated
GAP = m.THREAD_GAP                           # lid bore off the frame's ridge
R_RIDGE = m.LOBE_R + m.LOBE_AMP              # frame surface along a ridge of its screw
R_BORE = R_RIDGE + GAP                       # the lid's bore over that ridge: the edge's level
SIDE_Z, SIDE_RIDGES = 3.0, (2, 5)            # pad height above the foot; which ridges (on the columns' outsides)
SIDE_H = GAP + PRESS                         # 1.094 mm
CHANNEL_HALF = 2.2                           # half-width of the recess, edge and channel across the pad's path
FACE_R, FACE_ANGLES = 28.3, (80.0, 260.0)    # face pads: radius of their middles and where they stand
FACE_HALF = 1.9                              # half-width of the face recess across the ring (it opens to the outside)
Z_RIM = -m.CONCEPTS["push"]["neck"] + 0.2


# The Helix pad (flat top 1.84 mm long) is longer than its round-bottomed recess (2.76 mm at the edge, 0.76 mm at
# the bottom): in the Helix it wedges in and the tray's 0.157 mm of float takes that up. On the lid it would stop
# the lid short of the foot (check: 0.85 mm3 of pad inside the lid at the seat, 2026-11-27). So the recess is
# stretched along the turn (1.45 still grazed the pad's top by 0.03 mm; 1.75 leaves 0.05 mm) until the pad drops
# fully in with the Helix's 0.141 mm to spare at its tip; its depth, the edge
# and the chamfer stay the Helix's.
RECESS_STRETCH = 1.75


def recess_profile():
    """The Helix recess across, from its deepest point (s, depth below the edge), positive s toward its exit,
    then the edge and the chamfer, as one list. The deepest point is at s = 0; the recess is RECESS_STRETCH
    times its measured width."""
    rec = np.array(MEASURED["recess"]["recess_toward_window"])
    s0 = rec[np.argmax(rec[:, 1]), 0]
    rec[:, 0] -= s0
    rec[:, 0] *= RECESS_STRETCH
    end = rec[-1, 0]
    edge = MEASURED["recess"]["edge_width_mm"]
    cham = np.array(MEASURED["recess"]["chamfer"])
    cham[:, 0] += end
    return rec, end, edge, cham


def heightfield(xs, ys, top, bottom):
    """A closed mesh: the surface z = top[j, i] over the grid (xs[i], ys[j]), walls round its edge and a flat
    floor at z = bottom. Fine grids lay onto a cylinder without standing off it."""
    nx, ny = len(xs), len(ys)
    X, Y = np.meshgrid(xs, ys)
    up = np.column_stack([X.ravel(), Y.ravel(), np.maximum(top, bottom + 0.01).ravel()])
    down = np.column_stack([X.ravel(), Y.ravel(), np.full(nx * ny, bottom)])
    verts = np.vstack([up, down])
    idx = np.arange(nx * ny).reshape(ny, nx)
    faces = []
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    faces += [np.column_stack([a, b, c]), np.column_stack([a, c, d])]                       # top, facing up
    o = nx * ny
    faces += [np.column_stack([a + o, c + o, b + o]), np.column_stack([a + o, d + o, c + o])]  # floor, facing down
    ring = list(idx[0, :]) + list(idx[1:, -1]) + list(idx[-1, -2::-1]) + list(idx[-2:0:-1, 0])
    for p, q in zip(ring, ring[1:] + ring[:1]):
        faces.append(np.array([[p, p + o, q + o], [p, q + o, q]]))
    mesh = trimesh.Trimesh(verts, np.vstack(faces), process=True)
    mesh.fix_normals()
    if not mesh.is_volume:
        raise ValueError("height map did not close")
    return mesh


def pad_local(height, sink=0.6, step=0.04):
    """The Helix pad in its own axes, x across, y along, z out of the surface it stands on: a rounded block
    PAD_ACROSS x PAD_ALONG with corners rounded PAD_ROUND_SIDE and its top edge PAD_ROUND_TOP, sides straight
    below that, as measured."""
    ha, hb = PAD_ACROSS / 2, PAD_ALONG / 2
    xs = np.arange(-ha - 2 * step, ha + 2 * step + 1e-9, step)
    ys = np.arange(-hb - 2 * step, hb + 2 * step + 1e-9, step)
    X, Y = np.meshgrid(xs, ys)
    return heightfield(xs, ys, pad_height(X, Y, height, -sink), -sink)


def pad_height(x, y, height, outside=0.0):
    """Height of the pad at (x across, y along) from its middle; `outside` beyond its footprint."""
    ha, hb, rc, rt = PAD_ACROSS / 2, PAD_ALONG / 2, PAD_ROUND_SIDE, PAD_ROUND_TOP
    qx, qy = np.abs(x) - (ha - rc), np.abs(y) - (hb - rc)
    sdf = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rc
    d = -sdf                                                     # distance in from the footprint's edge
    z = np.where(d >= rt, height, height - rt + np.sqrt(np.clip(rt ** 2 - (rt - d) ** 2, 0, None)))
    return np.where(d >= 0, z, outside)


def side_floor(s):
    """Floor of the side recess, edge, chamfer and channel, out from the frame's ridge, at s along the exit."""
    rec, end, edge, cham = recess_profile()
    floor = GAP + PRESS + SPARE                                   # recess bottom and channel floor
    s_last, d_last = cham[-1]
    slope = (cham[-1, 1] - cham[-4, 1]) / (cham[-1, 0] - cham[-4, 0])
    ps = np.r_[rec[:, 0], end + edge, cham[:, 0], s_last + (floor - GAP - d_last) / slope, 9.0]
    pw = np.r_[GAP + rec[:, 1], GAP, GAP + cham[:, 1], floor, floor]
    order = np.argsort(ps)
    return np.interp(s, ps[order], pw[order])


def side_cutter_local(step=0.04):
    """Recess, edge, chamfer and channel as one cutter in the pad's axes (x across, y toward the exit, z out),
    z measured from the frame's ridge surface."""
    rec, _, _, _ = recess_profile()
    xs = np.arange(-CHANNEL_HALF, CHANNEL_HALF + 1e-9, 0.1)
    ys = np.arange(rec[0, 0], 9.0 + 1e-9, step)
    X, Y = np.meshgrid(xs, ys)
    return heightfield(xs, ys, side_floor(Y), -1.0)


def face_cutter_local(step=0.04):
    """The face recess in its own axes: x across the ring (radial), y along the turn, z up into the lid from its
    bottom edge: the Helix recess, 0.157 mm deeper so the pad has the Helix's spare."""
    rec, _, _, _ = recess_profile()
    xs = np.arange(-FACE_HALF, FACE_HALF + 1e-9, 0.1)
    ys = np.arange(rec[0, 0], rec[-1, 0] + 1e-9, step)
    X, Y = np.meshgrid(xs, ys)
    return heightfield(xs, ys, 0.157 + np.interp(Y, rec[:, 0], rec[:, 1]), -1.0)


def fine_mesh(mesh):
    return mesh


def side_bend(points, ridge):
    """Lay points given in a side pad's axes onto the frame: x across the path, y along the exit (down the
    thread), z out from the ridge. The ridge's line on the frame is the screw's own path."""
    k = radians(m.HELIX_TURN)                                    # radians per mm
    beta = atan(R_BORE * k)                                      # path's angle from the axis at the edge's level
    a, b = sin(beta), cos(beta)
    theta0 = radians(ridge * 360 / 7 + m.HELIX_TURN * SIDE_Z)
    x, y, z = points.T
    t = -a * y - b * x                                           # round the bore, at the edge's radius
    axial = -b * y + a * x
    theta = theta0 + t / R_BORE
    r = R_RIDGE + z
    return np.column_stack([r * np.cos(theta), r * np.sin(theta), SIDE_Z + axial])


def face_bend(points, angle):
    x, y, z = points.T
    theta = radians(angle) + y / FACE_R
    r = FACE_R + x
    return np.column_stack([r * np.cos(theta), r * np.sin(theta), z])


def placed(mesh, fn):
    out = mesh.copy()
    out.vertices = fn(out.vertices)
    if not out.is_volume:
        raise ValueError("click piece is not closed after laying it on the part")
    return out


@lru_cache(None)
def pads(style):
    """The two pads, as meshes in frame coordinates."""
    if style == "side":
        local = fine_mesh(pad_local(SIDE_H))
        return tuple(placed(local, lambda p, r=r: side_bend(p, r)) for r in SIDE_RIDGES)
    local = fine_mesh(pad_local(HELIX_H))
    return tuple(placed(local, lambda p, a=a: face_bend(p, a)) for a in FACE_ANGLES)


@lru_cache(None)
def lid_cutters(style):
    """The cutters for the lid, as meshes in the lid's own (drawn) coordinates: made at the seated pose and moved
    up the screw by the 0.2 mm the lid is drawn above its seat."""
    if style == "side":
        local = fine_mesh(side_cutter_local())
        seated = [placed(local, lambda p, r=r: side_bend(p, r)) for r in SIDE_RIDGES]
    else:
        local = fine_mesh(face_cutter_local())
        seated = [placed(local, lambda p, a=a: face_bend(p, a)) for a in FACE_ANGLES]
    out = []
    for c in seated:
        c = c.copy()
        c.apply_transform(trimesh.transformations.rotation_matrix(radians(m.HELIX_TURN * Z_RIM), [0, 0, 1]))
        c.apply_translation([0, 0, Z_RIM])
        out.append(c)
    return tuple(out)


def pad_points(style):
    """A point just under the top of each pad, frame coordinates."""
    if style == "side":
        return np.vstack([side_bend(np.array([[0.0, 0.0, SIDE_H - 0.05]]), r) for r in SIDE_RIDGES])
    return np.vstack([face_bend(np.array([[0.0, 0.0, HELIX_H - 0.05]]), a) for a in FACE_ANGLES])


def with_pads(frame_mesh, style):
    mesh = trimesh.boolean.union([frame_mesh, *pads(style)], engine="manifold")
    tops = pad_points(style)
    if not mesh.is_volume or mesh.body_count != 1 or not mesh.contains(tops).all() or frame_mesh.contains(tops).any():
        raise ValueError(f"the {style} pads did not join the frame")
    return mesh


def cut_lid(lid_mesh, style):
    mesh = trimesh.boolean.difference([lid_mesh, *lid_cutters(style)], engine="manifold")
    if not mesh.is_volume or mesh.body_count != 1:
        raise ValueError(f"the lid with its {style} recesses is not one closed body")
    return mesh
