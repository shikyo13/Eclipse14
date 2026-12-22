"""Write a Bambu Studio project: parts laid out on plates, filament presets, and per-part print settings.

An existing X1 Carbon project supplies the printer profile. Everything else comes from here, so the file opens the
same way in the app as it slices from the command line.
"""

import json
import math
import shutil
import subprocess
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import numpy as np
from manifold3d import Manifold
from PIL import Image

from .bambu_settings import STUDIO, apply_filament, apply_process
from .plate_picture import plate_picture, png
from .solids import arrays

PLATE_STEP = 307.2  # Bambu lays plates out on a grid with this spacing
BED = (12.0, 244.0, 34.0, 244.0)  # usable left, right, front, back on the X1 Carbon
PART_GAP = 9.0
SETTINGS = "Metadata/project_settings.config"


@dataclass
class Item:
    """One part, already turned the way it prints."""

    name: str
    solid: Manifold
    plate: int
    filament: int
    settings: dict = field(default_factory=dict)
    seam: object = None  # function of triangle centres, true where the seam belongs


def bed_places(items, plates):
    """Where each item lands on its plate."""
    meshes = [arrays(item.solid) for item in items]
    places = {}
    for plate in plates:
        places.update(_lay_out([i for i, item in enumerate(items) if item.plate == plate], meshes))
    return places


def write_project(template, output, items, plates, filaments, process, title, user_presets=None):
    """Write `items` to `output`. `plates` maps plate numbers to names. Returns the bed position of each item."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    meshes = [arrays(item.solid) for item in items]
    places = bed_places(items, plates)
    with zipfile.ZipFile(template) as source:
        settings = json.loads(source.read(SETTINGS))
        keep = {name: source.read(name) for name in ("[Content_Types].xml", "Metadata/slice_info.config", "_rels/.rels")}
    for slot, filament in enumerate(filaments, 1):
        apply_filament(settings, slot, filament, user_presets)
    apply_process(settings, process)
    files = {**keep, SETTINGS: json.dumps(settings, indent=4), **_model_files(items, meshes, places, plates, title, output.name)}
    palette = [f.colour for f in filaments]
    for plate in plates:
        picture = plate_picture([(meshes[i], places[i], palette[item.filament - 1]) for i, item in enumerate(items) if item.plate == plate])
        files[f"Metadata/plate_{plate}.png"] = png(picture)
        files[f"Metadata/plate_{plate}_small.png"] = png(picture.resize((128, 128), Image.Resampling.LANCZOS))
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
        for name, data in files.items():
            target.writestr(name, data)
    return places


def slice_project(project, folder):
    """Slice every plate with Bambu Studio's command line. Returns its report."""
    folder = Path(folder)
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    with (folder / "slicer.log").open("wb") as log:
        subprocess.run(
            [str(STUDIO), "--slice", "0", "--outputdir", str(folder), str(Path(project).resolve())],
            cwd=folder,
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
    report = folder / "result.json"
    if not report.is_file():
        raise RuntimeError(f"the slicer wrote no result; see {folder / 'slicer.log'}")
    return json.loads(report.read_text())


def _lay_out(chosen, meshes):
    """Rows of parts, deepest first, centred on the plate. Returns each part's shift."""
    left, right, front, back = BED
    rows = []
    for i in sorted(chosen, key=lambda i: -np.ptp(meshes[i][0][:, 1])):
        wide, deep, _ = np.ptp(meshes[i][0], axis=0)
        row = next((r for r in rows if r["wide"] + PART_GAP + wide <= right - left), None)
        if row is None:
            row = dict(wide=-PART_GAP, deep=deep, parts=[])
            rows.append(row)
        row["wide"] += PART_GAP + wide
        row["parts"].append((i, wide))
    total = sum(r["deep"] for r in rows) + PART_GAP * (len(rows) - 1)
    if total > back - front:
        raise ValueError("these parts do not fit on one plate")
    places, y = {}, front + (back - front - total) / 2
    for row in rows:
        x = left + (right - left - row["wide"]) / 2
        for i, wide in row["parts"]:
            places[i] = np.array([x, y, 0.0]) - meshes[i][0].min(axis=0)
            x += wide + PART_GAP
        y += row["deep"] + PART_GAP
    return places


HEAD = (
    '<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
    'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
    'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
)


def _model_files(items, meshes, places, plates, title, file_name):
    files, resources, build, relations, configs = {}, [], [], [], []
    on_plate = {plate: [] for plate in plates}
    columns = math.ceil(math.sqrt(len(plates)))
    for i, item in enumerate(items):
        part_id, object_id, member = 2 * i + 1, 2 * i + 2, f"3D/Objects/object_{i + 1}.model"
        vertices, faces = meshes[i]
        files[member] = (
            f'{HEAD} <metadata name="BambuStudio:3mfVersion">1</metadata>\n <resources>\n  <object id="{part_id}" p:UUID="{uuid.uuid4()}" '
            f'type="model">\n{_mesh_xml(vertices, faces, item.seam)}\n  </object>\n </resources>\n <build/>\n</model>\n'
        )
        resources.append(
            f'<object id="{object_id}" type="model" p:UUID="{uuid.uuid4()}"><components><component objectid="{part_id}" '
            f'p:path="/{member}" p:UUID="{uuid.uuid4()}"/></components></object>'
        )
        row, column = divmod(item.plate - 1, columns)
        shift = places[i] + [PLATE_STEP * column, -PLATE_STEP * row, 0]
        build.append(
            f'<item objectid="{object_id}" p:UUID="{uuid.uuid4()}" printable="1" transform="1 0 0 0 1 0 0 0 1 '
            + " ".join(f"{v:.8g}" for v in shift)
            + '"/>'
        )
        relations.append(
            f'<Relationship Target="/{member}" Id="rel-{i + 1}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        )
        settings = _metadata([("name", item.name), ("extruder", item.filament), *item.settings.items()], 4)
        part = _metadata(
            [
                ("name", item.name),
                ("matrix", "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"),
                ("source_file", file_name),
                ("source_object_id", i),
                ("source_volume_id", 0),
                ("source_offset_x", 0),
                ("source_offset_y", 0),
                ("source_offset_z", 0),
                ("extruder", item.filament),
            ],
            6,
        )
        configs.append(
            f'  <object id="{object_id}">\n{settings}    <part id="{part_id}" subtype="normal_part">\n{part}'
            f'      <mesh_stat face_count="{len(faces)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" '
            'backwards_edges="0"/>\n    </part>\n  </object>\n'
        )
        instance = _metadata([("object_id", object_id), ("instance_id", 0), ("identify_id", 1000 + i)], 6)
        on_plate[item.plate].append(f"    <model_instance>\n{instance}    </model_instance>\n")
    today = date.today().isoformat()
    facts = {
        "Application": "BambuStudio-02.06.00.51",
        "BambuStudio:3mfVersion": "1",
        "Title": title,
        "CreationDate": today,
        "ModificationDate": today,
        "Thumbnail_Middle": "/Metadata/plate_1.png",
        "Thumbnail_Small": "/Metadata/plate_1_small.png",
    }
    files["3D/3dmodel.model"] = (
        HEAD
        + "".join(f' <metadata name="{k}">{_escape(v)}</metadata>\n' for k, v in facts.items())
        + " <resources>\n  "
        + "\n  ".join(resources)
        + f'\n </resources>\n <build p:UUID="{uuid.uuid4()}">\n  '
        + "\n  ".join(build)
        + "\n </build>\n</model>\n"
    )
    files["3D/_rels/3dmodel.model.rels"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(relations)
        + "</Relationships>\n"
    )
    blocks = ""
    for plate, name in plates.items():
        facts = [("plater_id", plate), ("plater_name", name), ("locked", "false"), ("thumbnail_file", f"Metadata/plate_{plate}.png")]
        blocks += f"  <plate>\n{_metadata(facts, 4)}" + "".join(on_plate[plate]) + "  </plate>\n"
    files["Metadata/model_settings.config"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "".join(configs) + blocks + "</config>\n"
    )
    return files


def _metadata(pairs, indent):
    return "".join(f'{" " * indent}<metadata key="{key}" value="{_escape(value)}"/>\n' for key, value in pairs)


def _escape(value):
    return str(value).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")


def _mesh_xml(vertices, faces, seam):
    painted = seam(vertices[faces].mean(axis=1)) if seam else np.zeros(len(faces), bool)
    points = "\n".join(f'     <vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}"/>' for x, y, z in vertices)
    triangles = "\n".join(
        f'     <triangle v1="{a}" v2="{b}" v3="{c}"' + (' paint_seam="4"/>' if p else "/>")
        for (a, b, c), p in zip(faces, painted, strict=True)
    )
    return f"   <mesh>\n    <vertices>\n{points}\n    </vertices>\n    <triangles>\n{triangles}\n    </triangles>\n   </mesh>"
