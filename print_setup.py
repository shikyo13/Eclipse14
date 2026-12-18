import io, json, os, subprocess
from pathlib import Path
import numpy as np
import trimesh
ROOT = Path(__file__).resolve().parent
TEMPLATE = Path(os.environ.get("ECLIPSE_TEMPLATE", ROOT / "template.3mf"))
USER_FILAMENTS = Path(os.environ.get("ECLIPSE_FILAMENTS", ROOT / "filament"))
STUDIO = "C:/Program Files/Bambu Studio/bambu-studio.exe"

# Changes from the Helix template's 0.20 mm Standard process, each for a reason in these parts.
PROCESS = {
    "wall_generator": "arachne",      # 1.2 mm drawer walls are 2.9 line widths: Arachne fills them, Classic leaves gap fill
    "wall_loops": "3",                # groove stop faces and screw lobes are wall plastic, not infill
    "seam_slope_type": "external",    # scarf seam: no seam bump on the outer faces that slide
    "seam_slope_conditional": "1",    # only where the corner is shallow enough for it to help
    "seam_placement_away_from_overhangs": "1",
    "top_surface_pattern": "monotonicline",   # shelf tops are the drawers' sliding floor
    "thick_bridges": "0",
    # Supports on, but only where painted: no enforcers means no supports, and painting needs nothing else.
    "enable_support": "1",
    "support_type": "tree(manual)",
    # Hybrid tree makes the exact top gap; the default organic style rounds it to 0.2 or 0.4 mm
    # (Bambu developer, bambulab/BambuStudio#12669, 2026-10-20).
    "support_style": "tree_hybrid",
    "support_top_z_distance": "0.26",
    "support_object_xy_distance": "0.45",
    # Painted brim: only where brim ears are painted.
    "brim_type": "brim_ears",
    "raft_layers": "0",
}
TILT = trimesh.transformations.rotation_matrix(np.radians(45), [1, 0, 0])[:3, :3].T
def finish(flex=False):
    """X1C 0.4 mm. Keep the first layer robust and resolve edges above it."""
    result = {
        "layer_height": "0.16" if flex else "0.12",
        "initial_layer_print_height": "0.2",
        "wall_loops": "3" if flex else "4",
        "top_shell_layers": "6" if flex else "9",
        "bottom_shell_layers": "5" if flex else "8",
        "sparse_infill_density": "15%" if flex else "22%",
        "sparse_infill_pattern": "gyroid",
        "resolution": "0.008",
        "top_surface_pattern": "monotonicline",
        "reduce_crossing_wall": "1",
        "seam_slope_type": "none",
        "wall_generator": "arachne",
        "elefant_foot_compensation": "0.15",
    }
    # The two entries correspond to Standard and High Flow extruder variants.
    for key, rigid, soft in (
        ("outer_wall_speed", 35, 23), ("inner_wall_speed", 65, 32),
        ("top_surface_speed", 28, 20), ("initial_layer_speed", 22, 15),
        ("initial_layer_infill_speed", 35, 22), ("gap_infill_speed", 40, 22),
        ("sparse_infill_speed", 95, 32), ("internal_solid_infill_speed", 75, 28),
        ("bridge_speed", 25, 18), ("small_perimeter_speed", "70%", "80%"),
        ("default_acceleration", 3000, 1300), ("outer_wall_acceleration", 1000, 650),
        ("inner_wall_acceleration", 2200, 1000), ("top_surface_acceleration", 900, 600),
    ):
        result[key] = [str(soft if flex else rigid)]*2
    return result


def set_process(project, changes):
    """Rewrite the plate's process settings inside the packaged 3MF."""
    import shutil
    import zipfile
    temp = project.with_suffix(".tmp")
    with zipfile.ZipFile(project) as source, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            data = source.read(item.filename)
            if item.filename == "Metadata/project_settings.config":
                settings = json.loads(data)
                missing = [k for k in changes if k not in settings]
                if missing:
                    raise KeyError(f"template has no setting {missing}")
                settings.update(changes)
                # Bambu Studio's app reloads the named system preset when it opens a project and keeps only
                # the settings listed here as changed (entry 0 is the process). The command-line slicer does
                # not, so a slice alone cannot show this; list every changed key or the app drops it.
                changed = settings["different_settings_to_system"]
                keys = [k for k in changed[0].split(";") if k]
                changed[0] = ";".join(sorted(set(keys) | set(changes)))
                data = json.dumps(settings, indent=4).encode()
            target.writestr(item, data)
    shutil.move(temp, project)


PROFILES = Path("C:/Program Files/Bambu Studio/resources/profiles/BBL/filament")
PRESET_META = {"name", "inherits", "from", "version", "instantiation", "setting_id", "filament_extruder_variant",
               "compatible_printers", "compatible_printers_condition", "compatible_prints", "compatible_prints_condition", "description"}


def _merge(parent, child):
    """A preset over its parent. A list entry "nil" keeps the parent's entry at that place."""
    out = dict(parent)
    for key, value in child.items():
        if isinstance(value, list) and isinstance(out.get(key), list):
            base = out[key]
            value = [base[min(i, len(base) - 1)] if v == "nil" else v for i, v in enumerate(value)]
        out[key] = value
    return out


def filament_preset(name):
    system = {}
    for path in PROFILES.rglob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and "name" in data:
            system[data["name"]] = data

    def resolve(preset_name):
        data = system[preset_name]
        return _merge(resolve(data["inherits"]), data) if data.get("inherits") else dict(data)

    user_path = USER_FILAMENTS / f"{name}.json"
    if user_path.is_file():
        user = json.loads(user_path.read_text(encoding="utf-8"))
        own = sorted(k for k in user if k not in PRESET_META and k != "filament_settings_id")
        return _merge(resolve(user["inherits"]), user), user["inherits"], own
    return resolve(name), name, []


def use_filament_preset(project, slot, name, colour, changes=None):
    """Put filament preset `name` (resolved by filament_preset) on project filament `slot`, recoloured, with
    `changes` on top. Every per-filament setting the project holds is written, so the command-line slicer and the
    app agree; the preset's name, the system preset it rests on and its changed keys are recorded the way the app
    records them (filament_settings_id, inherits_group and different_settings_to_system, entry `slot`)."""
    import shutil
    import zipfile
    settings, base, own = filament_preset(name)
    changes = dict(changes or {})
    temp = project.with_suffix(".tmp")
    with zipfile.ZipFile(project) as source, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            data = source.read(item.filename)
            if item.filename == "Metadata/project_settings.config":
                s = json.loads(data)
                count = len(s["filament_colour"])
                owners = [int(i) for i in s["filament_self_index"]]
                variants = s["filament_extruder_variant"]
                written = []
                for key, value in {**settings, **changes}.items():
                    if key in PRESET_META or key not in s or not isinstance(s[key], list):
                        continue
                    values = value if isinstance(value, list) else [value]
                    entries = s[key]
                    if len(entries) == count:
                        entries[slot - 1] = values[0]
                    elif len(entries) == len(owners):
                        k = 0
                        for i, owner in enumerate(owners):
                            if owner == slot:
                                entries[i] = values[min(k, len(values) - 1)]
                                k += 1
                    else:
                        continue
                    written.append(key)
                for key in ("filament_colour", "filament_multi_colour"):
                    s[key][slot - 1] = colour
                s["filament_settings_id"][slot - 1] = name
                # Bambu stores the preset identifier separately from its display name.
                if settings.get("filament_id") and "filament_ids" in s:
                    s["filament_ids"][slot - 1] = settings["filament_id"]
                s["inherits_group"][slot] = base
                s["different_settings_to_system"][slot] = ";".join(sorted(set(own) | set(changes)))
                data = json.dumps(s, indent=4).encode()
            target.writestr(item, data)
    shutil.move(temp, project)
    return written


def slice_check(project, work):
    """Headless Bambu Studio slice, the command already used in this project. Returns its result.json."""
    work.mkdir(parents=True, exist_ok=True)
    with (work / "cli.log").open("wb") as log:
        done = subprocess.run([STUDIO, "--slice", "0", "--outputdir", str(work), str(project)], cwd=work,
                              stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    result = work / "result.json"
    if not result.is_file():
        raise SystemExit(f"slicer wrote no result (exit {done.returncode}); see {work / 'cli.log'}")
    return json.loads(result.read_text())
BED_SEAT = 0.2      # the frame sits one layer into the bed, so its foot's first layer lands on the plate
BASELINE_SUPPORT = {"enable_support": "1", "support_type": "tree(auto)", "support_style": "tree_hybrid",
                    "support_top_z_distance": "0.26", "support_object_xy_distance": "0.45",
                    "support_on_build_plate_only": "1"}
FRAME_BASE = {**BASELINE_SUPPORT, "raft_layers": "2", "raft_contact_distance": "0"}
def plate_layout(indices, bounds):
    # A 12 mm edge gap accommodates the original 5 mm brim. The X1C front
    # keepout ends at Y=28; the source wipe tower starts at Y=212.7.
    left, right, front, back = 12, 244, 34, 205
    gap = 12
    rows = []
    for i in sorted(indices, key=lambda i: -(bounds[i][1, 1] - bounds[i][0, 1])):
        w, d, _ = np.diff(bounds[i], axis=0)[0]
        row = next((r for r in rows if r[0] + gap + w <= right - left), None)
        if row is None:
            row = [0., d, []]
            rows.append(row)
        row[0] += (gap if row[2] else 0) + w
        row[2].append((i, w))
    depth = sum(r[1] for r in rows) + gap * (len(rows) - 1)
    if depth > back - front or max(r[0] for r in rows) > right - left:
        raise ValueError(f"Assigned parts need another plate: {indices}")
    y = front + (back - front - depth) / 2
    positions = {}
    for width, d, entries in rows:
        x = left + (right - left - width) / 2
        for i, w in entries:
            positions[i] = np.array([x, y, 0]) - bounds[i][0]
            x += w + gap
        y += d + gap
    return positions
def png(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
