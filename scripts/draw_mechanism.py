"""Draw the drawer's springs at work: the real parts cut at arm height, with the arms bent as far as the track bends them.

python scripts/draw_mechanism.py OUTPUT.png
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import PathPatch
from matplotlib.path import Path as Outline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from eclipse14 import detent, drawer, frame
from eclipse14 import dimensions as d
from eclipse14.solids import outline

FRAME_COLOUR, DRAWER_COLOUR, SPRING_COLOUR = "#3c3d44", "#b99adf", "#6d28c9"
STATES = (("Home", 0.0), ("Sliding", 11.5), ("Open", d.TRAVEL))


def draw(axes, section, colour, order):
    for piece in section.decompose():
        points, codes = [], []
        for ring in piece.to_polygons():
            points += [*ring, ring[0]]
            codes += [Outline.MOVETO] + [Outline.LINETO] * (len(ring) - 1) + [Outline.CLOSEPOLY]
        axes.add_patch(PathPatch(Outline(points, codes), facecolor=colour, edgecolor="white", linewidth=0.5, zorder=order))


def bent_arm(bend):
    """The +Y arm from above, bent like a beam held at its root."""
    shape, _ = drawer._arm_plan()
    length = d.NOSE_OFFSET - d.ARM_ROOT

    def curve(points):
        t = np.clip((points[:, 0] - d.ARM_ROOT) / length, 0, None)
        sag = np.where(t < 1, t**2 * (3 - t) / 2, 1 + 1.5 * (t - 1))
        return np.column_stack([points[:, 0], points[:, 1] - bend * sag])

    fine = outline([(x, y) for ring in shape.to_polygons() for x, y in _dense(ring)])
    return fine.warp_batch(curve)


def _dense(ring, step=0.4):
    for a, b in zip(ring, np.roll(ring, -1, axis=0), strict=True):
        yield from a + (b - a) * np.linspace(0, 1, max(2, int(np.hypot(*(b - a)) / step)), endpoint=False)[:, None]


def main(output):
    height = d.drawer_floor(0) + d.ARM_HEIGHT / 2
    columns = frame.frame(1).slice(height)
    body = drawer.drawer("").slice(d.ARM_HEIGHT / 2)
    arms = outline([(d.ARM_ROOT, drawer.WEB_OUTSIDE), (11, drawer.WEB_OUTSIDE), (11, 21), (d.ARM_ROOT, 21)]) ^ body
    near_arm = [p for p in arms.decompose() if p.bounds()[3] > d.DRAWER_HALF_WIDTH + 0.5]
    for piece in near_arm:
        body = body - piece - piece.rotate(180)
    figure, panels = plt.subplots(1, 3, figsize=(15, 6.2), dpi=130)
    for axes, (title, along) in zip(panels, STATES, strict=True):
        draw(axes, columns, FRAME_COLOUR, 1)
        draw(axes, body.translate((along, 0)), DRAWER_COLOUR, 2)
        for side in (1, -1):
            bend = d.NOSE_FREE - detent.nose_tip(np.array([d.NOSE_OFFSET + side * along]))[0]
            draw(axes, bent_arm(bend).rotate(0 if side == 1 else 180).translate((along, 0)), SPRING_COLOUR, 3)
        axes.set_xlim(-26, 43)
        axes.set_ylim(-28, 28)
        axes.set_aspect("equal")
        axes.axis("off")
        axes.set_title(title, fontsize=17, pad=2)
    figure.tight_layout()
    figure.savefig(output, facecolor="white", bbox_inches="tight")


if __name__ == "__main__":
    main(sys.argv[1])
