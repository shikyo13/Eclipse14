"""Pictures of the design, rendered in Blender.

    python scripts/render.py OUTPUT_FOLDER [--views closed open parts print]

Set BLENDER to the program if it is not on the PATH."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from eclipse14 import cap, cover, crown, drawer, foot, frame  # noqa: E402
from eclipse14 import dimensions as d  # noqa: E402
from eclipse14.screw import screwed
from eclipse14.stl import write_stl

BODY, ACCENT = (0.018, 0.018, 0.022), (0.20, 0.045, 0.42)
SCENE = Path(__file__).with_name("blender_scene.py")


def tower(pushed=None):
    """Frame, foot, cap and drawers, with drawer `pushed[0]` (level) moved pushed[1] mm."""
    pieces = [("frame", frame.frame(), BODY), ("foot", foot.foot(), ACCENT), ("cap", cap.cap(), ACCENT)]
    for level in range(d.LEVELS):
        along = pushed[1] if pushed and pushed[0] == level else 0.0
        pieces.append((f"drawer{level}", drawer.drawer(d.day_at(level)).translate((along, 0, d.drawer_floor(level))), ACCENT))
    return pieces


def lid():
    return [
        ("cover", screwed(cover.cover(), -d.COVER_LIFT), BODY),
        ("crown", screwed(crown.crown(cover.edge_top()), -d.COVER_LIFT), ACCENT),
    ]


def moved(pieces, by, about_z=0.0):
    return [(name, solid.rotate((0, 0, about_z)).translate(by), colour) for name, solid, colour in pieces]


def plates():
    """Both print plates as they lie on the bed, side by side."""
    import build
    from eclipse14.bambu_project import bed_places

    items, names = build.week()
    places = bed_places(items, names)
    tint = {build.BODY: BODY, build.ACCENT: ACCENT}
    return [
        (item.name, item.solid.translate(tuple(places[i] + [(item.plate - 1) * 262.0, 0, 0])), tint[item.filament])
        for i, item in enumerate(items)
    ]


VIEWS = {
    "plates": lambda: (plates(), dict(turn=-90, lift=38, size=(1900, 1000))),
    "closed": lambda: (tower() + lid(), dict(turn=-32, lift=14, size=(1100, 1500))),
    "open": lambda: (moved(tower((4, d.TRAVEL)), (0, 0, 0)), dict(turn=-38, lift=18, size=(1100, 1500))),
    "side": lambda: (moved(tower((2, -d.TRAVEL)), (0, 0, 0)), dict(turn=-80, lift=12, size=(1100, 1500))),
    "pair": lambda: (
        moved(tower() + lid(), (-10, -38, 0)) + moved(tower((4, d.TRAVEL)), (0, 38, 0)),
        dict(turn=-32, lift=15, size=(1700, 1500)),
    ),
}


def render(view, output):
    pieces, camera = VIEWS[view]()
    with tempfile.TemporaryDirectory() as folder:
        listing = []
        for index, (name, solid, colour) in enumerate(pieces):
            path = Path(folder) / f"{index}-{name}.stl"
            write_stl(path, solid)
            listing.append(dict(path=str(path), colour=colour, name=name))
        job = Path(folder) / "job.json"
        job.write_text(json.dumps(dict(parts=listing, camera=camera, output=str(output))))
        blender = os.environ.get("BLENDER", "blender")
        done = subprocess.run([blender, "-b", "--factory-startup", "-P", str(SCENE), "--", str(job)], capture_output=True, text=True)
        if not Path(output).is_file():
            raise RuntimeError(done.stdout[-2000:] + done.stderr[-2000:])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path)
    parser.add_argument("--views", nargs="+", choices=VIEWS, default=["pair"])
    chosen = parser.parse_args()
    chosen.output.mkdir(parents=True, exist_ok=True)
    for name in chosen.views:
        render(name, (chosen.output / f"{name}.png").resolve())
        print(chosen.output / f"{name}.png")
