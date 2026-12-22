"""Read sliced G-code back as printed lines, placed in each part's own coordinates."""

import re
from collections import defaultdict

import numpy as np

MOVE = re.compile(r"([XYE])(-?[\d.]+)")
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
                span = float(np.hypot(nx - x, ny - y))
                along = np.linspace(0, 1, max(2, int(span / STEP) + 1))[:, None]
                points[height].append(np.array([x, y]) + along * np.array([nx - x, ny - y]))
                lengths[kind] += span / 1000
            x, y = nx, ny
    return {h: np.vstack(p) for h, p in points.items()}, dict(lengths)


class Printed:
    """One part on a plate. `shift` is its place on the bed and `turn_back` maps bed coordinates to its own."""

    def __init__(self, points, shift, turn_back=lambda p: p):
        self.heights = np.array(sorted(points))
        self.points, self.shift, self.turn_back = points, shift, turn_back

    def within(self, box, heights):
        """Share of the layers between `heights` that have a printed line through `box` (x0, x1, y0, y1)."""
        layers = [h for h in self.heights if heights[0] <= h <= heights[1]]
        hits = 0
        for h in layers:
            p = self.turn_back(self.points[h] - BED_OFFSET - self.shift[:2])
            hits += bool(np.any((p[:, 0] > box[0]) & (p[:, 0] < box[1]) & (p[:, 1] > box[2]) & (p[:, 1] < box[3])))
        return hits / max(len(layers), 1)
