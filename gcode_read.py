import re
import zipfile
from collections import defaultdict

import numpy as np

DY = -2.0                      # printer coordinates sit 2 mm lower in y than the project's plate coordinates
PLATE = 307.2                  # spacing of the plates in the project file


def placements(project):
    """Where each object of a project sits, as plate x and y of its transform, in the project's own order. (The
    app's saved copy stores each object centred with its own z offset: only x and y are used.)"""
    items = re.findall(r'<item objectid="(\d+)"[^>]*transform="([^"]+)"', zipfile.ZipFile(project).read("3D/3dmodel.model").decode())
    return [np.array(list(map(float, t.split()))[9:11]) for _, t in items]


def local(spots, index, plate):
    """Where object `index` sits on its own plate, in printer x and y (plates are laid out two to a row)."""
    row, col = divmod(plate - 1, 2)
    return np.r_[spots[index] - [PLATE * col, -PLATE * row] + [0, DY], 0.0]


def read(path):
    """Printed lines by height, and where each unbroken run of printing starts (height, kind, x, y). Curved moves
    (G2, G3) are cut into short straight pieces along the arc; read as one straight line from start to end, a half
    circle round a hole looks like a line across it."""
    layers, starts = defaultdict(list), []
    z, feature, x, y, printing = None, "", None, None, False
    for raw in open(path, errors="replace"):
        line = raw.strip()
        if line.startswith("; Z_HEIGHT:"):
            z = round(float(line.split(":")[1]), 2)
            printing = False
        elif line.startswith("; FEATURE:"):
            feature = line.split(":", 1)[1].strip()
        else:
            mm = re.match(r"G([0-3]) (.*)", line)
            if not mm:
                continue
            v = {}
            for t in mm.group(2).split(";")[0].split():
                try:
                    v[t[0]] = float(t[1:])
                except ValueError:
                    pass
            nx, ny = v.get("X", x), v.get("Y", y)
            moved = x is not None and (nx, ny) != (x, y)
            if z is not None and moved and v.get("E", 0) > 0 and feature != "Custom":
                if not printing:
                    starts.append((z, feature, x, y))
                printing = True
                if mm.group(1) in "23" and ("I" in v or "J" in v):
                    cx, cy = x + v.get("I", 0.0), y + v.get("J", 0.0)
                    radius = np.hypot(x - cx, y - cy)
                    a0, a1 = np.arctan2(y - cy, x - cx), np.arctan2(ny - cy, nx - cx)
                    sweep = (a0 - a1) % (2 * np.pi) if mm.group(1) == "2" else (a1 - a0) % (2 * np.pi)
                    n = max(int(np.ceil(sweep * radius / 0.5)), 1)
                    turn = -sweep if mm.group(1) == "2" else sweep
                    px, py = x, y
                    for k in range(1, n + 1):
                        qx, qy = cx + radius * np.cos(a0 + turn * k / n), cy + radius * np.sin(a0 + turn * k / n)
                        layers[z].append((feature, px, py, qx, qy))
                        px, py = qx, qy
                else:
                    layers[z].append((feature, x, y, nx, ny))
            elif moved:
                printing = False
            x, y = nx, ny
    return layers, starts


def packed(layers, keep=None):
    """Layers as arrays, optionally only the lines whose middle passes keep(x, y)."""
    segs = {}
    for zz, rows in layers.items():
        s = np.array([r[1:] for r in rows])
        kinds = [r[0] for r in rows]
        if keep is not None:
            pick = keep((s[:, 0] + s[:, 2]) / 2, (s[:, 1] + s[:, 3]) / 2)
            s, kinds = s[pick], [k for k, p in zip(kinds, pick) if p]
        if len(s):
            segs[zz] = (s, kinds)
    return np.array(sorted(segs)), segs


def near(heights, segs, p, reach, dz):
    """Printed line passing within `reach` mm of a point in plan, on layers within dz of its height, by kind."""
    got = defaultdict(float)
    for zz in heights[(heights >= p[2] - dz) & (heights <= p[2] + dz)]:
        s, kinds = segs[zz]
        d = s[:, 2:] - s[:, :2]
        length = np.hypot(d[:, 0], d[:, 1])
        t = np.clip(((p[0] - s[:, 0]) * d[:, 0] + (p[1] - s[:, 1]) * d[:, 1]) / np.maximum(length ** 2, 1e-12), 0, 1)
        dist = np.hypot(s[:, 0] + t * d[:, 0] - p[0], s[:, 1] + t * d[:, 1] - p[1])
        for i in np.flatnonzero(dist <= reach):
            got[kinds[i]] += min(length[i], 2 * reach)
    return dict(got)


def seam_starts(starts, centre, flipped, radii, kind="Outer wall"):
    """Where each unbroken run of a round part's outside wall starts, in the part's own x and y (a part printed
    turned over about x has its y reversed), for runs within `radii` (r0, r1) of its axis. By layer."""
    by_layer = defaultdict(list)
    for zz, k, x, y in starts:
        if k != kind:
            continue
        px, py = x - centre[0], (y - centre[1]) * (-1 if flipped else 1)
        if radii[0] < np.hypot(px, py) < radii[1]:
            by_layer[zz].append((px, py))
    return by_layer
