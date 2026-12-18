"""Full-size Eclipse 14 V5 Premium with integral drawer springs and no hardware."""
import argparse
import json
from pathlib import Path
import shutil
import zipfile

import cadquery as cq
import numpy as np
import trimesh as tm

import eclipse as e
import travel as t
import model as m
import print_setup as p
import helix_click as hc

OUT = e.OUT / "premium"
PROJECT = OUT / "Eclipse14-V5-Premium-X1C.3mf"
BLACK, VIOLET = 1, 2


def check_fit(frame, cover, drawer):
    """Check the seated twist, both hard stops and the independent center spring."""
    def pose(z):
        rotation = tm.transformations.rotation_matrix(np.radians(z*m.HELIX_TURN), [0,0,1])
        return cover.copy().apply_transform(rotation).apply_translation([0,0,z])
    closed = pose(-hc.Z_RIM)
    assert t.overlap(frame,closed) < 0.01
    for level in range(m.LEVELS):
        tray = drawer.copy().apply_translation([0,0,e.drawer_z_v4(level)])
        assert t.overlap(closed,tray) < 0.01
    dz = e.drawer_z_v4(3)
    tray = drawer.copy().apply_translation([0,0,dz])
    assert t.overlap(frame,tray) < 0.01
    for side in (-1,1):
        def contact(shift):
            moved = tray.copy().apply_translation([side*shift,0,0])
            return tm.boolean.intersection([frame,moved],engine="manifold")
        for x in (3,12,17.8):
            clash = contact(x)
            assert clash.volume > 1 and clash.bounds[0,1] > m.FACE_Y-0.01
            assert clash.bounds[1,2] <= dz+11.01
        assert contact(18.5).bounds[0,1] < -17
        assert t.overlap(closed,tray.copy().apply_translation([side*3,0,0])) > 1
    for lift in (4,73.5,147):
        assert t.overlap(frame,pose(lift)) < 0.01
    print("Frame, closed cover, drawer travel and flexure contact checked.")


def pack(objects, scratch):
    if not p.TEMPLATE.is_file():
        if scratch:
            raise FileNotFoundError("Supply an X1C project via ECLIPSE_TEMPLATE")
        return
    tmp = OUT/"preset.tmp.3mf"
    shutil.copyfile(p.TEMPLATE,tmp)
    try:
        # Use a common bed temperature through the inlay and slow the accent PLA.
        common = dict(hot_plate_temp="60", hot_plate_temp_initial_layer="60",
                      nozzle_temperature="220", nozzle_temperature_initial_layer="220")
        p.use_filament_preset(tmp, BLACK, "PolyLite PLA @BBL X1C", "#171719",
                              dict(common,filament_max_volumetric_speed="10"))
        p.use_filament_preset(tmp, VIOLET, "Generic PLA", "#7640A8",
                              dict(common,filament_max_volumetric_speed="6",additional_cooling_fan_speed="20"))
        with zipfile.ZipFile(tmp) as src:
            cfg = json.loads(src.read("Metadata/project_settings.config"))
        flush = cfg["flush_volumes_matrix"]
        count = len(cfg["filament_colour"])
        assert len(flush)==count*count and count>=2
        flush[1],flush[count] = "420","310"
        p.set_process(tmp,{**p.PROCESS, **p.BASELINE_SUPPORT, **p.finish(),
                           "enable_support":"0", "brim_type":"no_brim", "enable_prime_tower":"1",
                           "prime_tower_width":"30","flush_volumes_matrix":flush})
        e.write_multi_3mf(tmp,PROJECT,objects,"Eclipse 14 V5 Premium",
                          "Full-size mechanical edition. Black housing and violet accents.",
                          {1:"Frame and fluted grip",2:"Seven spring drawers",3:"Inlaid twist cover"})
    finally:
        tmp.unlink(missing_ok=True)
    if scratch:
        report_slice(PROJECT, scratch)


def report_slice(project, scratch):
    result = p.slice_check(project, scratch)
    if len(result.get("sliced_plates", [])) != 3:
        raise RuntimeError(result.get("error_string") or "Expected three Premium plates")
    for plate in result["sliced_plates"]:
        print(project.stem, round(plate["total_predication"]), plate["filaments"], plate.get("warning_message"))


def tune(source, target, solid=False):
    """Keep the packaged meshes, paint, poses and material limits unchanged."""
    from xml.etree import ElementTree as ET
    common = dict(layer_height="0.16", wall_loops="3", top_shell_layers="7",
                  bottom_shell_layers="6", sparse_infill_pattern="zig-zag",
                  sparse_infill_density="100%" if solid else "15%")
    for key, speed in dict(outer_wall_speed=70, inner_wall_speed=145,
            top_surface_speed=48, initial_layer_speed=30, initial_layer_infill_speed=50,
            internal_solid_infill_speed=145, sparse_infill_speed=165, gap_infill_speed=65,
            default_acceleration=5000, outer_wall_acceleration=1800,
            inner_wall_acceleration=4200, top_surface_acceleration=1500).items():
        common[key] = [str(speed)]*2
    frame = dict(outer_wall_speed=90, inner_wall_speed=150, top_surface_speed=55,
                 outer_wall_acceleration=2500)
    drawer = dict(outer_wall_speed=65, inner_wall_speed=100, top_surface_speed=45,
                  wall_loops=4, outer_wall_acceleration=2000)
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item)
            if item.filename == "Metadata/model_settings.config":
                root = ET.fromstring(data)
                names = []
                for obj in root.findall("object"):
                    name = obj.find("metadata[@key='name']").get("value")
                    names.append(name)
                    changes = frame if name=="Frame" else drawer if name in m.WEEKDAYS else {}
                    for key,value in changes.items():
                        obj.insert(2,ET.Element("metadata",key=key,value=str(value)))
                assert names == ["Frame","Twist cover",*m.WEEKDAYS]
                data = ET.tostring(root,encoding="utf-8",xml_declaration=True)
            dst.writestr(item,data)
    p.set_process(target,common)


def build(scratch=None):
    OUT.mkdir(parents=True,exist_ok=True)
    def export(name,solid):
        cq.exporters.export(solid,str(OUT/(name+".step")))
        return e.clean_mesh(name,solid)

    frame = hc.with_pads(export("frame",t.frame(m.LEVELS,premium=True)),"side")
    tilted,shift,wanted,blocked = t.print_frame(frame,m.LEVELS,premium=True)
    (OUT/"shift.json").write_text(json.dumps(shift.tolist()))
    frame.export(OUT/"frame.stl")
    print("Frame ready.")
    shell,crown,word,base = e.lid_botanical_parts(spring=True)
    cq.exporters.export(base,str(OUT/"cover.step"))
    for label,mesh in [("shell",shell),("crown",crown),("word",word)]:
        mesh.export(OUT/(label+".stl"))
    # Inlays and crown are all outside the twist and slide envelopes.
    assert np.hypot(*word.vertices[:,:2].T).min() > m.LOBE_R+m.LOBE_AMP+1
    assert crown.bounds[0,2] > m.CAP_TOP+hc.Z_RIM
    print("Crown and inlays ready.")
    drawers = [export(day,t.drawer(day,premium=True)) for day in m.WEEKDAYS]
    check_fit(frame,shell,drawers[3])
    inside = np.hypot(*word.triangles_center[:,:2].T) < t.R-e.WORD_DEPTH+0.12
    objects = [
        e.PlateObject("Frame",1,BLACK,np.eye(3),[e.SubPart("Frame",tilted,BLACK,wanted,blocked)],
                      {**e.FRAME_SETTINGS,"support_type":"tree(manual)"}),
        e.PlateObject("Twist cover",3,BLACK,e.FLIP,
                     [e.SubPart("Shell",shell,BLACK,None,None,e.seam_paint_lid(shell)),
                      e.SubPart("Crown",crown,VIOLET,None,None,e.seam_paint_lid(crown)),
                      e.SubPart("Inlaid lettering",word,VIOLET,None,None,np.flatnonzero(inside))],e.LID_SETTINGS)]
    for label,drawer in zip(m.WEEKDAYS,drawers):
        objects.append(e.PlateObject(label,2,VIOLET,np.eye(3),[e.SubPart(label,drawer,VIOLET)],None))
    pack(objects,scratch)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slice",type=Path,help="Empty local slice directory")
    parser.add_argument("--retune", choices=("balanced", "solid"),
                        help="Reuse the existing Premium 3MF and change only print settings")
    args = parser.parse_args()
    scratch = args.slice.resolve() if args.slice else None
    if args.retune:
        if not PROJECT.is_file():
            parser.error("Generate the base project with ECLIPSE_TEMPLATE and python premium.py first")
        variant = OUT / f"Eclipse14-V5-Premium-{args.retune.title()}-X1C.3mf"
        tune(PROJECT, variant, solid=args.retune == "solid")
        if scratch:
            report_slice(variant, scratch)
    else:
        build(scratch)
