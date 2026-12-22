"""Read sliced G-code back as printed lines, placed in each part's own coordinates."""

import re
from collections import defaultdict

import numpy as np

MOVE = re.compile(r"([XYEIJ])(-?[\d.]+)")
STEP = 0.2  # mm between samples along a printed line
BED_OFFSET = np.array([0.0, -2.0])  # the X1 Carbon's own coordinates sit 2 mm lower in y than the project's plate


def printed_points(gcode):
    """{layer height: array of (x, y)} sampled along every printed line of a plate, and {kind: metres}."""
    points, lengths = defaultdict(list), defaultdict(float)
    x = y = height = None
    kind = ""
    for line in open(gcode, errors="replace"):
        if line.startswith("; Z_HEIGHT:"):
            height = round(float(line.split(":")[1]), 2)
        elif line.startswith("; FEATURE:"):
            kind = line.split(":", 1)[1].strip()
        elif line[:3] in ("G1 ", "G2 ", "G3 ", "G0 "):
            words = dict(MOVE.findall(line.split(";")[0]))
            nx, ny = float(words.get("X", x or 0)), float(words.get("Y", y or 0))
            if height is not None and x is not None and float(words.get("E", 0)) > 0 and (nx, ny) != (x, y):
                path, span = _path((x, y), (nx, ny), words, line[:2])
                points[height].append(path)
                lengths[kind] += span / 1000
            x, y = nx, ny
    return {h: np.vstack(p) for h, p in points.items()}, dict(lengths)


def _path(start, end, words, move):
    """Points along one move and its length. G2 turns clockwise and G3 the other way, round a centre given by I and J."""
    start, end = np.array(start), np.array(end)
    if move not in ("G2", "G3") or not ("I" in words or "J" in words):
        span = float(np.hypot(*(end - start)))
        return start + np.linspace(0, 1, max(2, int(span / STEP) + 1))[:, None] * (end - start), span
    centre = start + [float(words.get("I", 0)), float(words.get("J", 0))]
    radius = float(np.hypot(*(start - centre)))
    first, last = (float(np.arctan2(*(p - centre)[::-1])) for p in (start, end))
    sweep = (last - first) % (2 * np.pi) - (2 * np.pi if move == "G2" else 0)
    span = abs(sweep) * radius
    angles = first + np.linspace(0, 1, max(2, int(span / STEP) + 1)) * sweep
    return centre + radius * np.column_stack([np.cos(angles), np.sin(angles)]), span


class Printed:
    """One part on a plate. `shift` is its place on the bed and `turn_back` maps bed coordinates to its own."""

    def __init__(self, points, shift, turn_back=lambda p: p):
        self.heights = np.array(sorted(points))
        self.points, self.shift, self.turn_back = points, shift, turn_back

    def layers(self, heights):
        """The printed points of each layer between `heights`, in the part's own coordinates."""
        for h in self.heights:
            if heights[0] <= h <= heights[1]:
                yield self.turn_back(self.points[h] - BED_OFFSET - self.shift[:2])

    def widest_gap(self, radii, heights):
        """Largest gap, in degrees, in the printed lines that run round the part between two radii, over all layers."""
        widest = 0.0
        for p in self.layers(heights):
            radius = np.hypot(p[:, 0], p[:, 1])
            around = np.sort(np.degrees(np.arctan2(p[:, 1], p[:, 0]))[(radius > radii[0]) & (radius < radii[1])])
            widest = max(widest, float(np.max(np.diff(np.r_[around, around[0] + 360]))) if len(around) else 360.0)
        return widest

    def within(self, box, heights):
        """Share of the layers between `heights` that have a printed line through `box` (x0, x1, y0, y1)."""
        layers = list(self.layers(heights))
        hits = 0
        for p in layers:
            hits += bool(np.any((p[:, 0] > box[0]) & (p[:, 0] < box[1]) & (p[:, 1] > box[2]) & (p[:, 1] < box[3])))
        return hits / max(len(layers), 1)
