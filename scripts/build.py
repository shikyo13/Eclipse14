"""Build the organizer: STL files, and a Bambu Studio project when a template is supplied.

    python scripts/build.py                                  the seven-day tower, into build/week
    python scripts/build.py --size fit-test                  one day, with drawers in three spring strengths
    python scripts/build.py --slice SCRATCH_FOLDER           also slice it and print times and weights

ECLIPSE_TEMPLATE names an existing X1 Carbon project to take the printer profile from. To print with your own spools,
pass --filaments FILE.json: a list of two entries, body then accent, each with "preset", "colour" and "changes".
ECLIPSE_PRESETS names a folder with your own Bambu Studio filament presets, if a preset is one of yours.
"""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from eclipse14 import cap, cover, crown, drawer, foot, frame  # noqa: E402
from eclipse14 import dimensions as d  # noqa: E402
from eclipse14.bambu_project import Item, slice_project, write_project
from eclipse14.bambu_settings import Filament
from eclipse14.stl import write_stl  # noqa: E402

BODY, ACCENT = 1, 2  # filaments
FILAMENTS = [Filament("Bambu PLA Matte @BBL X1C", "#17171B"), Filament("Generic PLA", "#7A35C8", dict(filament_max_volumetric_speed="10"))]
PROCESS = {
    "layer_height": "0.16",
    "initial_layer_print_height": "0.2",
    "wall_loops": "3",
    "wall_generator": "arachne",
    "top_shell_layers": "6",
    "bottom_shell_layers": "5",
    "sparse_infill_density": "15%",
    "sparse_infill_pattern": "gyroid",
    "top_surface_pattern": "monotonicline",
    "enable_support": "0",
    "raft_layers": "0",
    "brim_type": "no_brim",
    "enable_prime_tower": "0",
    "seam_slope_type": "none",
    "elefant_foot_compensation": "0.15",
    "reduce_crossing_wall": "1",
    "outer_wall_speed": "110",
    "inner_wall_speed": "200",
    "top_surface_speed": "90",
    "internal_solid_infill_speed": "200",
    "sparse_infill_speed": "250",
    "gap_infill_speed": "110",
    "initial_layer_speed": "40",
    "initial_layer_infill_speed": "70",
    "default_acceleration": "8000",
    "outer_wall_acceleration": "4000",
    "inner_wall_acceleration": "6000",
    "top_surface_acceleration": "2500",
}
FRAME_SETTINGS = {"brim_type": "outer_only", "brim_width": "4", "brim_object_gap": "0.1"}


def flipped(solid):
    return solid.rotate((180, 0, 0))


def in_seam_groove(centres):
    from eclipse14.cover import GROOVE_DEEP, GROOVE_WIDE

    return (centres[:, 0] < -(d.OUTER_RADIUS - GROOVE_DEEP - 0.05)) & (abs(centres[:, 1]) < GROOVE_WIDE / 2 + 0.1)


def week():
    top = cover.edge_top()
    items = [
        Item("Frame", frame.as_printed(frame.frame()), 1, BODY, FRAME_SETTINGS),
        Item("Cover", flipped(cover.cover()), 1, BODY, seam=in_seam_groove),
        Item("Foot", foot.foot(), 2, ACCENT),
        Item("Crown", flipped(crown.crown(top)), 2, ACCENT),
        Item("Cap", flipped(cap.cap()), 2, ACCENT),
    ]
    items += [Item(f"Drawer {day}", drawer.drawer(day), 2, ACCENT) for day in d.DAYS]
    return items, {1: "Frame and cover", 2: "Drawers, foot, cap and crown"}


SPRING_CHOICES = (("SOFT", 6.0), ("MID", 8.0), ("FIRM", 10.0))  # arm heights


def fit_test():
    """A one-day organizer to try before the full print: every joint and click, and three spring strengths."""
    items = [
        Item("Frame", frame.as_printed(frame.frame(1)), 1, BODY, FRAME_SETTINGS),
        Item("Foot", foot.foot(), 1, BODY),
        Item("Cap", flipped(cap.cap(1)), 1, BODY),
        Item("Cover", flipped(cover.cover(1)), 2, BODY, seam=in_seam_groove),
        Item("Crown", flipped(crown.crown(cover.edge_top(1))), 2, BODY),
    ]
    items += [Item(f"Drawer {label.lower()}", drawer.drawer(label, height), 1, BODY) for label, height in SPRING_CHOICES]
    return items, {1: "One day, three spring strengths", 2: "Its cover and crown"}


SIZES = {"week": week, "fit-test": fit_test}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--size", choices=SIZES, default="week")
    parser.add_argument("--slice", type=Path, metavar="SCRATCH_FOLDER")
    parser.add_argument("--filaments", type=Path, metavar="FILE")
    chosen = parser.parse_args()
    parts, plate_names = SIZES[chosen.size]()
    folder = ROOT / "build" / chosen.size
    folder.mkdir(parents=True, exist_ok=True)
    for earlier in folder.glob("*.stl"):
        earlier.unlink()
    for part in parts:
        write_stl(folder / f"{part.name.lower().replace(' ', '-')}.stl", part.solid)
    print(f"{len(parts)} parts written to {folder}")
    template = os.environ.get("ECLIPSE_TEMPLATE")
    if not template:
        sys.exit(0 if not chosen.slice else "set ECLIPSE_TEMPLATE to an X1 Carbon project to slice")
    project = folder / f"Eclipse14-{chosen.size}.3mf"
    filaments = [Filament(**entry) for entry in json.loads(chosen.filaments.read_text())] if chosen.filaments else FILAMENTS
    write_project(
        template, project, parts, plate_names, filaments, PROCESS, f"Eclipse 14, {chosen.size}", os.environ.get("ECLIPSE_PRESETS")
    )
    print(project)
    if chosen.slice:
        report = slice_project(project, chosen.slice)
        for number, plate in enumerate(report.get("sliced_plates", []), 1):
            seconds, grams = plate["total_predication"], sum(f["total_used_g"] for f in plate["filaments"])
            time = f"{int(seconds // 3600)} h {int(seconds % 3600 // 60)} min"
            print(f"plate {number}, {plate_names[number]}: {time}, {grams:.0f} g, warning: {plate.get('warning_message') or 'none'}")
        if not report.get("sliced_plates"):
            print(report.get("error_string"), report)
