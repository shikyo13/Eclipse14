"""Read a sliced project back and check what the printer will actually lay down.

python scripts/build.py [--size week|fit-test] --slice FOLDER
python scripts/check_slice.py FOLDER [--size week|fit-test]
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "src")]
import build  # noqa: E402
from eclipse14 import cover, detent, drawer  # noqa: E402
from eclipse14 import dimensions as d  # noqa: E402
from eclipse14.bambu_project import bed_places  # noqa: E402
from eclipse14.toolpaths import Printed, printed_points  # noqa: E402

WALL_GAP = 3.0  # degrees between neighbouring points of an unbroken outer wall
LINE = 0.25  # half a printed line: how far plastic spreads from the path's middle


def turn(box, side):
    """The same box on the +Y side (1), or turned half a turn onto the -Y side (-1)."""
    return box if side == 1 else (-box[1], -box[0], -box[3], -box[2])


def main(folder, size="week"):
    items, plates = build.SIZES[size]()
    levels = d.LEVELS if size == "week" else 1
    arm_heights = {f"Drawer {day}": d.ARM_HEIGHT for day in d.DAYS} | {f"Drawer {label.lower()}": h for label, h in build.SPRING_CHOICES}
    places = bed_places(items, plates)
    failures = []

    def expect(what, good, detail=""):
        print(f"  {'ok   ' if good else 'WRONG'} {what} {detail}")
        if not good:
            failures.append(what)

    report = json.loads((folder / "result.json").read_text())
    warnings = [plate.get("warning_message") for plate in report["sliced_plates"] if plate.get("warning_message")]
    expect("no slicer warnings", not warnings, str(warnings or ""))
    printed = {}
    for plate in plates:
        path = folder / f"plate_{plate}.gcode"
        points, lengths = printed_points(path)
        loads = re.findall(r"^M620 S(\d+)A", path.read_text(errors="replace"), re.M)
        expect(f"plate {plate}: one filament", len({t for t in loads if int(t) < 16}) == 1, str(loads))
        expect(f"plate {plate}: no support", not any(kind.startswith("Support") for kind in lengths))
        for i, item in enumerate(items):
            if item.plate == plate:
                printed[item.name] = Printed(points, places[i])

    print("drawers")
    middle = (drawer.ARM_INSIDE + drawer.ARM_OUTSIDE) / 2
    for name in (item.name for item in items if item.name in arm_heights):
        part = printed[name]
        arm = (0.8, arm_heights[name] - 0.4)
        beams = [part.within((-10, 3, middle - 0.7, middle + 0.7), arm), part.within((-3, 10, -middle - 0.7, -middle + 0.7), arm)]
        gaps = [
            part.within(turn((x0, x1, drawer.web_outside_at(x0) + LINE + 0.05, drawer.ARM_INSIDE - LINE - 0.05), side), arm)
            for side in (1, -1)
            for x0, x1 in ((-13, -8), (0, 6))
        ]
        tips = [
            part.within((d.NOSE_OFFSET - 0.6, d.NOSE_OFFSET + 0.6, d.NOSE_FREE - 0.5, d.NOSE_FREE), arm),
            part.within((-d.NOSE_OFFSET - 0.6, 0.6 - d.NOSE_OFFSET, -d.NOSE_FREE, 0.5 - d.NOSE_FREE), arm),
        ]
        expect(
            f"{name}: both arms printed, free of the drawer, with their noses",
            min(beams) == 1 and max(gaps) == 0 and min(tips) == 1,
            f"{beams} {gaps} {tips}",
        )

    print("frame, lying on its day side: bed x runs up the tower, height is the way through")
    part = printed["Frame"]
    through = lambda x: d.SHELF_END - x  # height on the bed of a place along the slide
    for level in range(levels):
        low = d.drawer_floor(level)
        bay = part.within(
            (low + LINE, low + d.DRAWER_HEIGHT - LINE, LINE - d.DRAWER_HALF_WIDTH, d.DRAWER_HALF_WIDTH - LINE), (0.3, 2 * d.SHELF_END)
        )  # above the brim
        glide = sorted((-7.0, -3.5))  # where a nose runs free, on the +Y side
        track = [
            part.within(
                (low + 0.5, low + d.TALLEST_ARM - 0.5, *sorted((side * (d.COLUMN_FACE + LINE), side * (d.NOSE_FREE - LINE)))),
                sorted(through(side * x) for x in glide),
            )
            for side in (1, -1)
        ]
        shelf = part.within((level * d.PITCH, level * d.PITCH + d.SHELF, -5, 5), (0.4, 2 * d.SHELF_END - 0.4))
        expect(
            f"bay {level + 1} from the bottom: empty, both tracks clear where a nose runs free, shelf whole",
            bay == 0 and max(track) == 0 and shelf == 1,
            f"{bay:.3f} {track} {shelf:.2f}",
        )
    stop = [
        part.within(
            (
                d.drawer_floor(levels // 2) + 1,
                d.drawer_floor(levels // 2) + 8,
                *sorted((side * (d.COLUMN_FACE + 0.1), side * (d.NOSE_FREE - 0.4))),
            ),
            sorted((through(side * (detent.stop_wall() - 0.1)), through(side * (detent.stop_wall() - detent.STOP_WALL + 0.1)))),
        )
        for side in (1, -1)
    ]
    expect("stop walls printed on both columns", min(stop) > 0.6, str(stop))

    print("cap and foot")
    outside = {
        "Cap": (d.RIDGE_RADIUS - d.RIDGE_HEIGHT - 0.6, d.RIDGE_RADIUS + d.RIDGE_HEIGHT),
        "Foot": (d.OUTER_RADIUS - 1.6, d.OUTER_RADIUS),
    }
    for name, item in ((item.name, item) for item in items if item.name in outside):
        low, high = item.solid.bounding_box()[2], item.solid.bounding_box()[5]
        gap = printed[name].widest_gap(outside[name], (1.2, high - low - 0.6))
        expect(f"{name.lower()}: wall closed all the way round", gap < WALL_GAP, f"{gap:.1f} degrees")

    open_windows = [level for level in range(levels) if levels == d.LEVELS and cover.PHASES[levels - 1 - level] is None]
    if open_windows:
        print("cover, crown end down")
        part = printed["Cover"]
        for level in open_windows:
            height = cover.edge_top() - (d.drawer_floor(level) + d.DRAWER_HEIGHT / 2)
            expect(f"window {d.day_at(level)} open", part.within((26, 30, -3.4, 3.4), (height - 2.0, height + 2.0)) == 0)
    print("everything as drawn" if not failures else f"{len(failures)} problems")
    return len(failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--size", choices=build.SIZES, default="week")
    chosen = parser.parse_args()
    sys.exit(1 if main(chosen.folder, chosen.size) else 0)
