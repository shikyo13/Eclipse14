"""Parametric Eclipse 14, Botanical Luxe. CAD and optional Bambu project."""
import print_setup as c
a = c
from print_setup import plate_layout, png



import argparse
from dataclasses import dataclass
from datetime import date
import json
import math
from math import cos, degrees, radians, sin, sqrt
from pathlib import Path
import shutil
import sys
import uuid
import xml.etree.ElementTree as ET
import zipfile

import cadquery as cq
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'build'
PROJECT = OUT / 'Eclipse14-V5-X1C.3mf'
sys.path.insert(0, str(ROOT))

import helix_click as hc
import model as m

# --- V5 Geometry Constants ---
FOOT_EXT = 14.5                                       # extended dedicated grip base (z = -14.5 .. 0.0)
COLLAR_H = 1.70                                       # smooth Green upper index collar (z = -1.70 .. 0.0)
SLEEVE_TOP = -COLLAR_H                                # -1.70 mm
SLEEVE_BOT = -FOOT_EXT                                # -14.50 mm
GAP_Z_V4 = 0.25                                       # halves vertical rattle, raises drawer walls +0.5 mm
DRAWER_H_V4 = m.PITCH - m.SHELF - 2 * GAP_Z_V4        # 18.90 mm

# Magnet Spine & Tunnel (+Y column)
SPINE_SKIN_Y = 1.05                                   # solid inner wall between bay (17.80) and tunnel (18.85)
TUNNEL_Y0 = m.FACE_Y + SPINE_SKIN_Y                   # 18.85 mm
SPINE_THICK = 4.00
BACKING = 0.60
SLIDE_GAP = 0.23
TUNNEL_Y1 = TUNNEL_Y0 + SPINE_THICK + 2 * SLIDE_GAP
SPINE_HALF_X = 6.10
TUNNEL_HALF_X = SPINE_HALF_X + 0.25
BAR_HALF = 15.75
BAR_HEIGHT = 2.60
LOCK_Z = -9.30
ARM_WIDTH = 1.45
ARM_ROOT = 3.60
DETENT = 0.45
PULL_Z = -6.0
TUNNEL_TOP_Z = 6 * m.PITCH + m.SHELF + GAP_Z_V4 + m.MAGNET_Z + m.MAGNET_D / 2 + 2.2  # 144.45 mm

# Foot Boss & Knurled Sleeve Bayonet Lock (zero Z-bending tabs; locked rotationally by Spine key tongue!)
BOSS_R = 25.00
BOSS_LUG_R = 26.45                                    # 5 stout lugs on Green foot boss
SLEEVE_BORE_CLEAR = 26.65                             # main clearance bore inside Purple knurled sleeve
SLEEVE_SHELF_R = 25.20                                # inward bayonet shelf radius inside sleeve
FOOT_BAYO_ANGLES = (18.0, 162.0, 210.0, 270.0, 330.0) # 5 lugs, leaving +90 deg (+Y) wide open for Spine key!
FOOT_BAYO_SPAN = 24.0                                 # lug angular width (deg)
FOOT_BAYO_TWIST = 24.0                                # twist angle to lock sleeve onto boss (deg)

# Top Bayonet Medallion
BAYO_EARS = (30.0, 150.0, 270.0)
BAYO_EAR_SPAN = 34.0
BAYO_TWIST = 36.0
MEDALLION_R = 9.20
CROWN_SPLIT_H = 2.22                                  # top 2.22 mm of lid is Silk+ Purple (chamfer + crown face)
WORD_DEPTH = 0.84                                     # 2-wall deep flush purple inlaid ECLIPSE 14 lettering
WORD_SIZE = 5.80                                      # 4.17 mm cap height
WORD_STROKE_PAD = 0.085                               # +0.17 mm stroke weight -> every stroke >= 0.90 mm (2 nozzle loops!)

OPTICAL_KERN = {("P", "S"): -0.55, ("L", "I"): -0.20, ("I", "P"): -0.15, ("1", "4"): -0.20}

# Filaments (matching saved G10 presets with constant 65 C bed so Plate 3 never drops G10 temp mid-print!)
PURPLE_SLOT, GREEN_SLOT = 1, 2
PURPLE_PRESET = ("Bambu PLA Silk+ @BBL X1C", "#8671CB",
                 {"nozzle_temperature": "227", "nozzle_temperature_initial_layer": "227",
                  "hot_plate_temp": "65", "hot_plate_temp_initial_layer": "65",
                  "filament_max_volumetric_speed": "12"})
GREEN_PRESET = ("Bambu PLA Matte @BBL X1C", "#61C680",
                {"nozzle_temperature": "223", "nozzle_temperature_initial_layer": "223",
                 "hot_plate_temp": "65", "hot_plate_temp_initial_layer": "65",
                 "filament_max_volumetric_speed": "12"})

# Keep exact proven support baseline on the Frame!
FRAME_SETTINGS = {**a.FRAME_BASE, "support_threshold_angle": "26"}
LID_SETTINGS = {"seam_slope_type": "none"}

FLIP = np.diag([1.0, -1.0, -1.0])                     # 180 deg about X (roof-down / top-down)
FLAT_ON_PLUS_Y = np.array([[1.0, 0.0, 0.0],           # v @ this: +Y goes to -Z (flat on plate!), Z goes to +Y
                           [0.0, 0.0, -1.0],
                           [0.0, 1.0, 0.0]])


def drawer_z_v4(i: int) -> float:
    return i * m.PITCH + m.SHELF + GAP_Z_V4


def magnet_center_z(i: int) -> float:
    return drawer_z_v4(i) + m.MAGNET_Z


def clean_mesh(name: str, shape: cq.Solid, tol: float = 0.03, ang: float = 0.08) -> trimesh.Trimesh:
    if not shape.isValid() or len(shape.Solids()) != 1:
        raise ValueError(f"{name}: not one valid solid ({len(shape.Solids())} solids)")
    pts, faces = shape.tessellate(tol, ang)
    mesh = trimesh.Trimesh([p.toTuple() for p in pts], faces, process=True)
    mesh.update_faces(mesh.nondegenerate_faces(height=1e-9))
    mesh.remove_unreferenced_vertices()
    if not mesh.is_volume:
        mesh.merge_vertices()
        mesh.update_faces(mesh.unique_faces())
        mesh.update_faces(mesh.nondegenerate_faces(height=1e-8))
        mesh.remove_unreferenced_vertices()
        trimesh.repair.fill_holes(mesh)
        trimesh.repair.fix_winding(mesh)
        trimesh.repair.fix_normals(mesh)
    if not mesh.is_watertight:
        raise ValueError(f"{name}: mesh is not watertight")
    return mesh


def wrapped_text_kerned(text: str, size: float, radius: float, z: float, centre: float = 0.0, depth: float = m.ENGRAVE):
    letters, cursor, prev = [], 0.0, None
    for ch in text:
        if prev is not None:
            cursor += OPTICAL_KERN.get((prev, ch), 0.0)
        if ch == " ":
            cursor += size * 0.40
            prev = ch
            continue
        glyph = (cq.Workplane("YZ").workplane(offset=radius - 6)
                 .text(ch, size, 10.0, kind="bold", halign="center", valign="center", combine=False).vals())
        glyph = glyph[0] if len(glyph) == 1 else glyph[0].fuse(*glyph[1:])
        bb = glyph.BoundingBox()
        w = bb.ymax - bb.ymin
        letters.append((glyph.translate(cq.Vector(0, -(bb.ymin + bb.ymax) / 2, z)), cursor + w / 2))
        cursor += w + size * 0.15
        prev = ch
    total = cursor - size * 0.15
    band = m.shell_band(radius - depth, radius + 3.0, z - size, z + size)
    return [m.turned(g.intersect(band), centre + np.degrees((at - total / 2) / radius)) for g, at in letters]


def wrapped_wordmark_bold(text: str, size: float, stroke_pad: float, radius: float, z: float, depth: float) -> list[cq.Solid]:
    """FDM-optimized bold cylindrical wordmark where every purple stroke (including the diagonal of '4')
    AND every green inter-letter space is >= 0.90 mm wide (>= 2 full perimeter walls on a 0.4 mm nozzle)."""
    from shapely.geometry import Polygon

    def solid_to_2d_polys(shape: cq.Solid) -> list[Polygon]:
        pts, faces = shape.tessellate(0.01, 0.04)
        tm = trimesh.Trimesh([p.toTuple() for p in pts], faces)
        x_mid = float(tm.bounds[:, 0].mean())
        sec = tm.section(plane_origin=[x_mid, 0, 0], plane_normal=[1, 0, 0])
        T = np.array([
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
            [1.0, 0.0, 0.0, -x_mid],
            [0.0, 0.0, 0.0, 1.0],
        ])
        s2, _ = sec.to_2D(to_2D=T)
        return list(s2.polygons_full)

    def prism_from_poly_yz(poly: Polygon, x0: float, x1: float) -> cq.Solid:
        def make_wire(coords):
            vpts = [cq.Vector(x0, float(yv), float(zv)) for yv, zv in list(coords)[:-1]]
            edges = [cq.Edge.makeLine(vpts[k], vpts[(k + 1) % len(vpts)]) for k in range(len(vpts))]
            return cq.Wire.assembleEdges(edges)

        outer_w = make_wire(poly.exterior.coords)
        inner_ws = [make_wire(h.coords) for h in poly.interiors if Polygon(h).area > 0.08]
        face = cq.Face.makeFromWires(outer_w, inner_ws)
        return cq.Solid.extrudeLinear(face, cq.Vector(x1 - x0, 0.0, 0.0))

    kern = {("P", "S"): -0.35, ("L", "I"): 0.05, ("I", "P"): 0.12, ("1", "4"): 0.08}
    spacing = size * 0.185
    letters, cursor, prev = [], 0.0, None
    for ch in text:
        if prev is not None:
            cursor += kern.get((prev, ch), 0.0)
        if ch == " ":
            cursor += size * 0.44
            prev = ch
            continue
        raw = (cq.Workplane("YZ").workplane(offset=radius - 6.0)
               .text(ch, size, 10.0, kind="bold", halign="center", valign="center", combine=False).vals())
        raw_sol = raw[0] if len(raw) == 1 else raw[0].fuse(*raw[1:])
        polys = solid_to_2d_polys(raw_sol)
        padded = [p.buffer(stroke_pad, resolution=6, join_style=1).simplify(0.012, preserve_topology=True) for p in polys]
        ymin = min(p.bounds[0] for p in padded)
        ymax = max(p.bounds[2] for p in padded)
        w = ymax - ymin
        yc = (ymin + ymax) / 2.0
        sols = [prism_from_poly_yz(p, radius - 5.0, radius + 4.0).translate(cq.Vector(0.0, -yc, z)) for p in padded]
        g_sol = sols[0] if len(sols) == 1 else sols[0].fuse(*sols[1:])
        letters.append((g_sol, cursor + w / 2.0))
        cursor += w + spacing
        prev = ch

    total = cursor - spacing
    band = m.shell_band(radius - depth, radius + 3.0, z - size, z + size)
    return [m.turned(g.intersect(band), np.degrees((at - total / 2.0) / radius)) for g, at in letters]


# ---------------------------------------------------------------------------
# 1. Green Frame + Green 7-Socket Magnet Spine + Keyed Purple Knurled Sleeve
# ---------------------------------------------------------------------------

def boss_lug_solid(angle_deg: float) -> cq.Solid:
    """One radial bayonet lug on the Green foot boss (r = BOSS_R - 0.3 .. BOSS_LUG_R, z = -11.2 .. -6.2),
    with 45-deg upper and lower radial chamfers so it prints at 45 deg with zero overhangs!
    Its upper 45-deg shoulder (-7.65 .. -6.20) supports the Purple Sleeve's top shelf from underneath so the
    sleeve cannot pull down (-Z), while the -1.70 collar stops the sleeve from moving up (+Z)!"""
    dr = BOSS_LUG_R - BOSS_R                          # 1.45 mm
    z_lo, z_hi = -11.20, -6.20
    # Use m.sector + 45-deg conical bevel bounds so world Z is 100% explicit!
    raw_lug = m.sector(BOSS_R - 0.3, BOSS_LUG_R, angle_deg - FOOT_BAYO_SPAN / 2, angle_deg + FOOT_BAYO_SPAN / 2, z_lo, z_hi)
    keep_envelope = (cq.Workplane("XZ").polyline([
        (0.0, z_lo), (BOSS_R, z_lo), (BOSS_LUG_R, z_lo + dr),
        (BOSS_LUG_R, z_hi - dr), (BOSS_R, z_hi), (0.0, z_hi)
    ]).close().revolve(360, (0, 0, 0), (0, 1, 0)).val())
    return raw_lug.intersect(keep_envelope)


def keyway(sleeve=False):
    # The bar is a loose sliding fit in the frame. Its two ends index
    # the grip more closely to reduce backlash without binding the shaft.
    dx = 0.15 if sleeve else 0.25
    dy = 0.15 if sleeve else SLIDE_GAP + 0.08
    return m.box(-BAR_HALF-dx, BAR_HALF+dx, TUNNEL_Y0+SLIDE_GAP-dy, TUNNEL_Y1-SLIDE_GAP+dy,
                 SLEEVE_BOT - 1.0, SLEEVE_BOT + BAR_HEIGHT + 0.50).intersect(
        m.cyl(27.95, SLEEVE_BOT - 2, SLEEVE_BOT + 4))


def frame_solid() -> cq.Solid:
    """One tilted frame with a blind spine channel and full top disc."""
    c_cfg = m.CONCEPTS["push"]
    body_top = m.LEVELS * m.PITCH + m.SHELF
    cap_top = body_top + m.TOP_CAP
    window = m.box(-60, 60, -m.FACE_Y, m.FACE_Y, -1, body_top + 1)
    columns = m.lobed(-1, cap_top - 1, m.LOBE_R).cut(window)

    # Upper smooth Green index collar (-1.70 .. 0.0) + 0.40 mm shadow chamfer at z = 0
    collar = (cq.Workplane("XY").workplane(offset=SLEEVE_TOP).circle(c_cfg["outer"])
              .extrude(COLLAR_H).edges(">Z").chamfer(0.40).val())
    # Lower bayonet core boss (-14.50 .. -1.50) with 0.8 mm bottom chamfer
    boss = (cq.Workplane("XY").workplane(offset=SLEEVE_BOT).circle(BOSS_R)
            .extrude(FOOT_EXT - 1.50).edges("<Z").chamfer(0.80).val())
    lugs = [boss_lug_solid(ang) for ang in FOOT_BAYO_ANGLES]
    foot = collar.fuse(boss, *lugs)

    # Mirror both ends through X=0. The lower column starts every shelf
    # in the tilted print, including the full underside of the round cap.
    shelves = [m.double_d(m.FRAME_R, m.FACE_Y + 1.0, i*m.PITCH, i*m.PITCH+m.SHELF)
               for i in range(m.LEVELS+1)]

    cap = (cq.Workplane("XY").workplane(offset=body_top).circle(m.FRAME_R)
           .extrude(m.TOP_CAP).edges(">Z").chamfer(1.0).val())
    body = foot.fuse(columns, cap, *shelves).clean()
    body = body.fuse(m.helix_sector(body_top, cap_top - 1.0, m.KEY_PHASE, m.KEY_HALF, m.FRAME_R - 0.6, m.LOBE_R + m.LOBE_AMP)).clean()

    cuts = []
    # Top cap magnet slot (from -Y)
    z0_c, z1_c = body_top + m.CAP_SKIN, cap_top - m.CAP_SKIN
    half = (m.MAGNET_D + 0.3) / 2
    slot = m.box(-half, half, -40, 0, z0_c, z1_c).fuse(m.cyl(half, z0_c, z1_c))
    keep = [m.cyl(m.RIB_R, z0_c - 1, z1_c + 1, sgn * (half + m.RIB_R - 0.15), -(m.MAGNET_D / 2 + 1.0)) for sgn in (-1, 1)]
    cuts += [slot.cut(*keep), m.cyl_y(1.2, -0.1, 40, 0, (z0_c + z1_c) / 2)]

    # Top alignment arrow
    at = m.KEY_PHASE + m.HELIX_TURN * (cap_top - 1.0)
    arrow = (cq.Workplane("XY").workplane(offset=cap_top - m.ENGRAVE).polyline([(19.6, -1.6), (19.6, 1.6), (23.4, 0)])
             .close().extrude(m.ENGRAVE + 1).val())
    cuts.append(m.turned(arrow, at))

    # Lock / unlock micro-ticks on the Green smooth index collar right below the lid arrow!
    for da, wt in ((0.0, 0.85), (4.0, 0.55)):
        tick = m.box(c_cfg["outer"] - 0.55, c_cfg["outer"] + 1.0, -wt / 2, wt / 2, SLEEVE_TOP + 0.15, -0.42)
        cuts.append(m.turned(tick, m.KEY_PHASE + da))

    # Internal blind tunnel for 7-Socket Magnet Spine + bottom T-key pocket
    tunnel = m.box(-TUNNEL_HALF_X, TUNNEL_HALF_X, TUNNEL_Y0, TUNNEL_Y1, SLEEVE_BOT - 1.0, TUNNEL_TOP_Z)
    # The flat-printed arms engage shallow pockets reached only at full travel.
    # The rounded nose on each arm also cams it back in during extraction.
    pockets = [m.cyl_y(1.27, TUNNEL_Y0, TUNNEL_Y1, side * (SPINE_HALF_X + DETENT - 0.95), LOCK_Z)
               for side in (-1, 1)]
    foot_recess = keyway()
    cuts.extend(pockets)
    spine_push_hole = m.cyl(1.70, TUNNEL_TOP_Z - 2.0, cap_top + 1.0, 0.0, (TUNNEL_Y0 + TUNNEL_Y1) / 2)
    cuts += [tunnel, foot_recess, spine_push_hole]

    # Catch grooves & snap channels (-Y column)
    slack = GAP_Z_V4 + 0.35
    for i in range(m.LEVELS):
        dz = drawer_z_v4(i)
        ceiling = (i + 1) * m.PITCH
        cuts += [
            m.box(-m.STOP_X, 30, -m.FACE_Y - m.GROOVE_DEPTH, -m.FACE_Y + 0.1, dz + m.LUG_LOW[0] - slack, dz + m.LUG_LOW[1] + slack),
            *m.snap_channel(dz + m.SNAP_Z[0] - slack, ceiling - 0.2),
        ]

    return body.cut(*cuts).clean()


def magnet_spine_solid() -> cq.Solid:
    """Flat spine with relieved socket rims, in-plane flexures and a keyed foot."""
    y0 = TUNNEL_Y0 + SLIDE_GAP
    y1 = y0 + SPINE_THICK
    z_bot = SLEEVE_BOT + 0.15
    z_top = TUNNEL_TOP_Z - 0.45
    x = SPINE_HALF_X
    bar = m.box(-x, x, y0, y1, z_bot + 2, z_top)
    # The XZ workplane extrudes toward -Y. Start beyond the backing face.
    for sign in (-1, 1):
        wedge = (cq.Workplane("XZ").polyline([(sign*(x+1), z_top-2.8),
                     (sign*(x+1), z_top+1), (sign*(x-2.8), z_top+1)])
                 .close().extrude(SPINE_THICK + 2).translate((0, y1+1, 0)).val())
        bar = bar.cut(wedge)
        slot_x = x - ARM_WIDTH - 0.60
        gap = m.box(slot_x - 0.60, slot_x + 0.60, y0-1, y1+1, -11.55, ARM_ROOT)
        root = m.cyl_y(0.60, y0-1, y1+1, slot_x, ARM_ROOT)
        free_end = m.box(slot_x-0.60, x+1, y0-1, y1+1, -11.55, LOCK_Z - 1.02)
        nose = m.cyl_y(0.95, y0, y1, x + DETENT - 0.95, LOCK_Z)
        relief = gap.fuse(root, free_end)
        if sign < 0:
            relief, nose = relief.mirror("YZ"), nose.mirror("YZ")
        bar = bar.fuse(nose).cut(relief)
    t_crossbar = m.box(-BAR_HALF, BAR_HALF, y0, y1, z_bot, z_bot + BAR_HEIGHT).intersect(
        m.cyl(27.65, z_bot - 1, z_bot + BAR_HEIGHT + 1))
    # Push the spine down 12 mm from the cap, then pass the same
    # 2.5 mm hex key through the eye for a positive pull on the web.
    pull_eye = m.cyl_y(1.80, y0 - 1, y1 + 1, 0, PULL_Z)
    r_hole = m.MAGNET_D / 2 + 0.04
    cuts, nibs = [pull_eye], []
    for i in range(m.LEVELS):
        zc = magnet_center_z(i)
        cuts.append(m.cyl_y(r_hole, y0 - 0.5, y1 - BACKING, 0.0, zc))
        cuts.append(m.cyl_y(3.2, y1 - 1.0, y1 + 1.0, 0.0, zc))
        for ang in (55.0, 125.0, 235.0, 305.0):
            ra = radians(ang)
            nibs.append(m.cyl_y(0.55, y0 + 0.40, y1 - BACKING, (r_hole + 0.41) * cos(ra), zc + (r_hole + 0.41) * sin(ra)))

    return bar.fuse(t_crossbar).cut(*cuts).fuse(*nibs).clean()


def knurled_sleeve_mesh() -> trimesh.Trimesh:
    """Keyed Bayonet 38-Start Truncated Diamond-Knurled Base Grip Sleeve (Silk+ Purple).
    In assembled frame coordinates: z = -14.50 .. -1.75 mm (0.05 mm axial clearance below -1.70 collar), outer R = 29.80 mm.
    Prints flipped upside-down (`FLIP`) on Plate 2 so its flat top face (z = -1.75) lies on the G10 plate,
    its internal bayonet step slopes inward at 45 deg going up, and its bottom keyway notches sit at the top:
    100% support-free, zero raft scars, uniform 360-deg Silk+ diamond sheen!
    """
    z_bot = SLEEVE_BOT                                # -14.50
    z_top = SLEEVE_TOP - 0.05                         # -1.75
    r_outer = m.CONCEPTS["push"]["outer"]             # 29.80
    n_starts, depth = 38, 0.62

    # 1. Outer closed knurled cylinder from z_bot to z_top
    z_k0, z_k1 = z_bot + 1.45, z_top - 0.35
    zs = np.unique(np.concatenate([
        [z_bot, z_bot + 1.15, z_k0],
        np.linspace(z_k0, z_k1, 190),
        [z_k1, z_top]
    ]))
    n_theta = 684
    thetas = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    verts = []
    for z in zs:
        if z <= z_bot + 1.15 + 1e-9:
            rs = np.full(n_theta, (r_outer - 1.15) + (z - z_bot))
        elif z_k0 < z < z_k1:
            p1 = (n_starts * thetas / (2 * np.pi) + n_starts * z / (2 * np.pi * r_outer)) % 1.0
            p2 = (n_starts * thetas / (2 * np.pi) - n_starts * z / (2 * np.pi * r_outer)) % 1.0
            g1, g2 = np.abs(2.0 * p1 - 1.0), np.abs(2.0 * p2 - 1.0)
            cut = np.clip(np.maximum((1.0 - g1) * depth, (1.0 - g2) * depth), 0.10, depth)
            fade = min((z - z_k0) / depth, (z_k1 - z) / depth, 1.0)
            rs = r_outer - cut * fade
        else:
            rs = np.full(n_theta, r_outer)
        verts.append(np.column_stack([rs * np.cos(thetas), rs * np.sin(thetas), np.full(n_theta, z)]))

    ring_v = np.vstack(verts)
    nz = len(zs)
    bc, tc = len(ring_v), len(ring_v) + 1
    all_v = np.vstack([ring_v, [[0.0, 0.0, z_bot], [0.0, 0.0, z_top]]])
    faces = []
    j = np.arange(n_theta)
    jn = (j + 1) % n_theta
    for iz in range(nz - 1):
        r0, r1 = iz * n_theta, (iz + 1) * n_theta
        faces += [np.column_stack([r0 + j, r0 + jn, r1 + jn]), np.column_stack([r0 + j, r1 + jn, r1 + j])]
    faces.append(np.column_stack([np.full(n_theta, bc), jn, j]))
    tr = (nz - 1) * n_theta
    faces.append(np.column_stack([np.full(n_theta, tc), tr + j, tr + jn]))
    outer_tm = trimesh.Trimesh(all_v, np.vstack(faces), process=True)
    outer_tm.fix_normals()

    # Looking at the bottom, turn clockwise from the entry slots to lock.
    # The shelf widens outward in print orientation.
    bore_prof = [
        (0.0, z_top + 1.0),
        (SLEEVE_SHELF_R, z_top + 1.0),
        (SLEEVE_SHELF_R, -6.24),
        (SLEEVE_BORE_CLEAR, -7.69),
        (SLEEVE_BORE_CLEAR, z_bot - 1.0),
        (0.0, z_bot - 1.0),
    ]
    bore_cq = cq.Workplane("XZ").polyline(bore_prof).close().revolve(360, (0, 0, 0), (0, 1, 0)).val()
    entry_slots = []
    slot_span = FOOT_BAYO_SPAN + 3.5
    for ang in FOOT_BAYO_ANGLES:
        ea = ang + FOOT_BAYO_TWIST
        entry_slots.append(m.sector(SLEEVE_SHELF_R - 0.5, SLEEVE_BORE_CLEAR + 0.05,
                                    ea - slot_span / 2, ea + slot_span / 2, -7.95, z_top + 1.0))
    inner_cutter_cq = bore_cq.fuse(*entry_slots, keyway(sleeve=True))
    sleeve_tm = trimesh.boolean.difference([outer_tm, clean_mesh("sleeve_bore", inner_cutter_cq)], engine="manifold")
    if not sleeve_tm.is_volume or sleeve_tm.body_count != 1:
        raise RuntimeError("knurled_sleeve_mesh is not one closed solid!")
    return sleeve_tm


# ---------------------------------------------------------------------------
# 2. Lid (Multi-Part Green + Purple Crown & Inlaid Wordmark) & Medallion
# ---------------------------------------------------------------------------

def bayonet_heights(top: float) -> dict:
    floor = top - m.CONCEPTS["push"]["roof"] + m.COVER_SKIN
    magnet_low = floor + m.CAP_FLOAT
    disc = top - 1.40
    lug_z0 = floor + 0.35
    lug_z1 = lug_z0 + 1.65
    shelf_z = lug_z1 + 0.15
    return dict(floor=floor, magnet_low=magnet_low, magnet_top=magnet_low + m.MAGNET_T,
                disc=disc, top=top, lug_z0=lug_z0, lug_z1=lug_z1, shelf_z=shelf_z)


def bayonet_seat(top: float) -> cq.Solid:
    h = bayonet_heights(top)
    r_disc = MEDALLION_R + 0.15
    r_bore, r_lug = 7.45, 8.70
    profile = [
        (0, top + 1.0), (r_disc + 0.25, top + 1.0), (r_disc + 0.25, top),
        (r_disc, top - 0.25), (r_disc, h["disc"]),
        (r_bore, h["disc"]), (r_bore, h["floor"]), (0, h["floor"])
    ]
    base = cq.Workplane("XZ").polyline(profile).close().revolve(360, (0, 0, 0), (0, 1, 0)).val()
    slots = []
    for ang in BAYO_EARS:
        slots.append(m.sector(r_bore - 0.3, r_lug, ang - BAYO_EAR_SPAN / 2 - 2.0, ang + BAYO_EAR_SPAN / 2 + 2.0, h["floor"], h["disc"] + 0.2))
        slots.append(m.sector(r_bore - 0.3, r_lug, ang - BAYO_TWIST - BAYO_EAR_SPAN / 2 - 1.5, ang + BAYO_EAR_SPAN / 2, h["floor"], h["shelf_z"]))
    return base.fuse(*slots)


def bayonet_medallion_solid() -> cq.Solid:
    top = m.CONCEPTS["push"]["inner_top"] + m.CONCEPTS["push"]["roof"]
    h = bayonet_heights(top)
    disc = (cq.Workplane("XY").workplane(offset=h["disc"]).circle(MEDALLION_R).extrude(top - h["disc"])
            .edges(">Z").chamfer(0.35).val())
    crescent = m.cyl(5.6, top - 0.65, top + 1.0, 0.0, 0.0).cut(m.cyl(5.1, top - 1.0, top + 1.5, 1.5, 0.0))
    disc = disc.cut(crescent)
    cup = m.cyl(7.25, h["magnet_low"] + 0.05, h["disc"] + 0.05)
    pocket = m.cyl(m.CAP_CUP_IN, h["magnet_low"] - 1.0, h["magnet_top"] + 0.05)
    for k in range(3):
        ang = radians(30.0 + 120 * k)
        rr = m.CAP_CUP_IN + m.RIB_R - 0.22
        pocket = pocket.cut(m.cyl(m.RIB_R, h["magnet_low"] - 2, h["magnet_top"] + 1, rr * cos(ang), rr * sin(ang)))
    # Hidden side pry/push slots right behind the seated magnet's back face (at 54 deg & 174 deg, clear of bayonet lugs!)
    # so a small flat screwdriver or hex key pops the 16th magnet right out without putting a hole in the top purple face!
    reclaim_slots = [
        m.turned(m.box(m.CAP_CUP_IN - 1.4, 8.0, -1.3, 1.3, h["magnet_top"] - 0.35, h["magnet_top"] + 0.70), ang_s)
        for ang_s in (54.0, 174.0)
    ]
    cup = cup.cut(pocket, *reclaim_slots)
    lugs = [m.sector(7.0, 8.50, ang - BAYO_TWIST - BAYO_EAR_SPAN / 2, ang - BAYO_TWIST + BAYO_EAR_SPAN / 2,
                     h["lug_z0"], h["lug_z1"]) for ang in BAYO_EARS]
    return disc.fuse(cup, *lugs).clean()


def analytic_cone_x(profile_xr: list[tuple[float, float]], y: float = 0.0, z: float = 0.0) -> cq.Solid:
    """Exact analytical revolved solid (Geom_ConicalSurface / Geom_CylindricalSurface) around X axis."""
    return (cq.Workplane("XY").polyline(profile_xr).close()
            .revolve(360, (0, 0, 0), (1, 0, 0)).val()
            .translate(cq.Vector(0.0, y, z)))


def eclipse_window_b_rep(day: int, outer_r: float, zc: float) -> list[cq.Solid]:
    """Proven B-Rep window pass-through cutters (with rounded crescent horns so OCC B-Rep stays 100% valid!)."""
    from shapely.geometry import Point, box as rectangle
    R = m.ECLIPSE_R
    r_moon = R - m.ECLIPSE_RING
    step = m.ECLIPSE[day]
    sun = Point(0, 0).buffer(R, 32)
    if step is None:
        return [m.cyl_x(R, 20.0, outer_r + 2.0, 0.0, zc)]
    if step == "total":
        ring_2d = sun.difference(Point(0, 0).buffer(r_moon, 32)).difference(rectangle(-0.85, -R - 1, 0.85, R + 1))
        return [m.prism_x(pts, 20.0, outer_r + 2.0, zc) for pts in m.outlines(ring_2d, 0.25)]
    cres = sun.difference(Point(step * R, 0).buffer(R, 32))
    return [m.prism_x(pts, 20.0, outer_r + 2.0, zc) for pts in m.outlines(cres, 0.28)]


def eclipse_bevel_meshes(outer_r: float) -> list[trimesh.Trimesh]:
    """Exact 45-deg conical lens bevels + WED stepped floating-moon corona recess, applied cleanly via manifold3d!"""
    R = m.ECLIPSE_R
    r_moon = R - m.ECLIPSE_RING
    bevel = 1.15
    x_b0, x_b1 = outer_r - bevel, outer_r + 0.65
    out = []
    for i in range(m.LEVELS):
        day = m.LEVELS - 1 - i
        zc = drawer_z_v4(i) + DRAWER_H_V4 / 2
        step = m.ECLIPSE[day]
        cone_tm = clean_mesh(f"cone_{i}", analytic_cone_x([(x_b0, 0), (x_b0, R), (x_b1, R + bevel + 0.65), (x_b1, 0)], 0.0, zc), 0.025, 0.06)
        if step is None:
            out.append(cone_tm)
        elif step == "total":
            recess = 0.85
            x_r0 = outer_r - recess
            flare_tm = clean_mesh("tot_flare", analytic_cone_x([(x_r0, 0), (x_r0, R), (x_b1, R + recess + 0.65), (x_b1, 0)], 0.0, zc), 0.025, 0.06)
            keep_tm = clean_mesh("tot_keep", analytic_cone_x([
                (19.5, 0), (19.5, r_moon + recess), (x_r0, r_moon + recess),
                (outer_r, r_moon), (outer_r + 2.5, r_moon), (outer_r + 2.5, 0)
            ], 0.0, zc), 0.025, 0.06)
            out.append(trimesh.boolean.difference([flare_tm, keep_tm], engine="manifold"))
        else:
            moon_tm = clean_mesh(f"moon_{i}", m.cyl_x(R, 19.0, outer_r + 3.0, step * R, zc), 0.025, 0.06)
            out.append(trimesh.boolean.difference([cone_tm, moon_tm], engine="manifold"))
    return out


def lid_botanical_parts(spring=False) -> tuple[trimesh.Trimesh, trimesh.Trimesh, trimesh.Trimesh, cq.Solid]:
    """Builds the Botanical Luxe Lid and partitions it into 3 exact mating watertight meshes (in lid coordinates):
      - green_body_tm   (Matte Grass Green main shell with Helix side-click recesses)
      - purple_crown_tm (Silk+ Purple top 2.22 mm chamfer & crown face)
      - purple_word_tm  (Silk+ Purple 0.80 mm flush inlaid 'ECLIPSE 14' wordmark)
    Also returns the un-clicked B-Rep lid solid for STEP export.
    """
    c_cfg = m.CONCEPTS["push"]
    z0, inner_top = -c_cfg["neck"] + 0.2, c_cfg["inner_top"]
    top = inner_top + c_cfg["roof"]
    outer = c_cfg["outer"]

    shell = (cq.Workplane("XY").workplane(offset=z0).circle(outer).extrude(top - z0)
             .edges(">Z").chamfer(2.2).val())

    # Build base lid WITHOUT wordmark cut first so we can extract exact mating flush letter inlays!
    cuts = [
        m.lobed(z0 - 1, inner_top, m.LOBE_R + m.THREAD_GAP),
        m.helix_sector(z0 - 1, inner_top, m.KEY_PHASE, m.KEY_HALF + m.KEY_SLACK,
                       m.LOBE_R - m.LOBE_AMP - 0.3, m.LOBE_R + m.LOBE_AMP + m.THREAD_GAP + 0.15),
        *([m.cyl(5.6, top-0.48, top+1).cut(m.cyl(5.1, top-1, top+2, 1.5, 0))]
          if spring else [bayonet_seat(top), m.cyl(m.POKE_R, inner_top-0.5, inner_top+m.COVER_SKIN+0.1)]),
        m.shell_band(MEDALLION_R + 1.2, MEDALLION_R + 2.1, top - 0.45, top + 1.0),
    ]
    for i in range(m.LEVELS):
        zc = drawer_z_v4(i) + DRAWER_H_V4 / 2
        cuts += eclipse_window_b_rep(m.LEVELS - 1 - i, outer, zc)

    wide, deep = m.SEAM_GROOVE
    reach = 0.5
    cuts.append(cq.Workplane("XY").workplane(offset=z0 - 1)
                .polyline([(-outer - reach, -wide / 2 * (deep + reach) / deep),
                           (-outer - reach, wide / 2 * (deep + reach) / deep),
                           (-outer + deep, 0)]).close().extrude(top - z0 + 2).val())
    cuts += m.engraved([[(-1.6, 5.4), (1.6, 5.4), (0.0, 1.8)]], outer, z0, m.KEY_PHASE + m.HELIX_TURN * z0)

    lid_no_word_cq = shell.cut(*cuts).clean()

    # Flush 0.84 mm FDM-bolded wordmark cutters & exact inlaid letter solids (all 9 glyphs >= 0.90 mm stroke width!)
    word_cutters = wrapped_wordmark_bold("ECLIPSE 14", WORD_SIZE, WORD_STROKE_PAD, outer, inner_top - 4.7, depth=WORD_DEPTH)
    assert len(word_cutters) == 9, f"Expected 9 word_cutters, got {len(word_cutters)}"
    cyl_band = m.cyl(outer, inner_top - 11.0, inner_top).cut(m.cyl(outer - WORD_DEPTH - 0.5, inner_top - 12.0, inner_top + 1.0))
    inlay_solids = []
    for idx_c, wc_sol in enumerate(word_cutters):
        isols = wc_sol.intersect(cyl_band).clean().Solids()
        if len(isols) != 1:
            raise RuntimeError(f"Wordmark glyph {idx_c} produced {len(isols)} solids!")
        inlay_solids.append(isols[0])
    lid_engraved_cq = lid_no_word_cq.cut(*word_cutters).clean()

    # Convert to watertight mesh, cut 45-deg window lens bevels & WED floating-moon recess, and cut Helix side-click bore!
    lid_beveled_tm = trimesh.boolean.difference([clean_mesh("lid", lid_engraved_cq), *eclipse_bevel_meshes(outer)], engine="manifold")
    lid_clicked_tm = hc.cut_lid(lid_beveled_tm, "side")
    word_tm = trimesh.util.concatenate([clean_mesh(f"glyph_{idx}", g_sol, 0.015, 0.05)
                                        for idx, g_sol in enumerate(inlay_solids)])

    # Split top 2.22 mm Purple Crown cleanly along Z plane `top - CROWN_SPLIT_H`!
    z_split = top - CROWN_SPLIT_H
    green_body_tm = lid_clicked_tm.slice_plane([0, 0, z_split], [0, 0, -1], cap=True)
    purple_crown_tm = lid_clicked_tm.slice_plane([0, 0, z_split], [0, 0, 1], cap=True)
    for tag, tm in (("green_body", green_body_tm), ("purple_crown", purple_crown_tm), ("purple_word", word_tm)):
        if not tm.is_volume:
            raise RuntimeError(f"Lid sub-part {tag} is not a closed volume!")
    return green_body_tm, purple_crown_tm, word_tm, lid_engraved_cq


def drawer_v4_solid(day: str) -> cq.Solid:
    body = m.double_d(m.DRAWER_R, m.DRAWER_W / 2, 0, DRAWER_H_V4)
    cavity = m.double_d(m.DRAWER_R - m.WALL, m.DRAWER_W / 2 - m.WALL, m.FLOOR, DRAWER_H_V4 + 1.0)
    mag_block = m.box(m.BLOCK[0], m.BLOCK[1], m.BLOCK[2], m.DRAWER_W / 2 - 0.2, 0, DRAWER_H_V4 + 1.0)
    open_wells = cavity.cut(m.box(-m.DIVIDER / 2, m.DIVIDER / 2, -m.DRAWER_W, m.DRAWER_W, 0, DRAWER_H_V4 + 2.0), mag_block)

    slot = m.box(m.SLOT[0], m.SLOT[1], m.SLOT[2], m.SLOT[3], m.SLOT[4], DRAWER_H_V4 + 1.0)
    slot_y = (m.SLOT[2] + m.SLOT[3]) / 2
    poke = m.cyl(m.POKE_R, -1, m.SLOT[4] + 0.1, 0, slot_y)
    ribs = [m.cyl(0.6, m.SLOT[4], DRAWER_H_V4, x, m.SLOT[2] - 0.6 + m.SLOT_RIB) for x in (-2.5, 2.5)]

    zc = DRAWER_H_V4 / 2
    name_z = DRAWER_H_V4 - 0.85 - m.DAY_TEXT / 2
    ends = (m.engraved(m.sun_icon(), m.DRAWER_R, zc, depth=0.55)
            + wrapped_text_kerned(day, m.DAY_TEXT, m.DRAWER_R, name_z, 0.0, depth=0.55)
            + m.engraved(m.moon_icon(), m.DRAWER_R, zc, 180.0, depth=0.55)
            + wrapped_text_kerned(day, m.DAY_TEXT, m.DRAWER_R, name_z, 180.0, depth=0.55))

    flat = -m.DRAWER_W / 2
    def underside(z0, proud):
        out = flat - proud
        return (cq.Workplane("YZ").workplane(offset=-30)
                .polyline([(flat + 0.2, z0 - 0.2), (out - 0.2, z0 - 0.2), (out - 0.2, z0 + proud + 0.2)])
                .close().extrude(60).val())

    lug = m.box(m.STOP_X, m.STOP_X + m.LUG_LEN, flat - m.LUG_REACH, flat + 0.1, m.LUG_LOW[0], m.LUG_LOW[1]).cut(underside(m.LUG_LOW[0], m.LUG_REACH))
    outline = m.snap_profile(m.SNAP_H)
    bump = (cq.Workplane("XY").workplane(offset=m.SNAP_Z[0])
            .polyline([(outline[0][0], flat + 0.1)] + [(x, flat - p) for x, p in outline] + [(outline[-1][0], flat + 0.1)])
            .close().extrude(m.SNAP_Z[1] - m.SNAP_Z[0]).val()).cut(underside(m.SNAP_Z[0], m.SNAP_H))
    skids = [m.cyl(1.2, 1.0, DRAWER_H_V4 - 1.0, sx, m.DRAWER_W / 2 - 1.2 + 0.15) for sx in (-13.5, 13.5)]
    return body.cut(open_wells, slot, poke, *ends).fuse(lug, bump, *ribs, *skids).clean()


# ---------------------------------------------------------------------------
# 3. Multi-Plate / Multi-Part 3MF Packager + Painting
# ---------------------------------------------------------------------------

@dataclass
class SubPart:
    name: str
    mesh: trimesh.Trimesh
    extruder: int
    paint_supports_wanted: np.ndarray | None = None
    paint_supports_blocked: np.ndarray | None = None
    paint_seam: np.ndarray | None = None


@dataclass
class PlateObject:
    name: str
    plate: int
    extruder: int
    linear: np.ndarray
    subparts: list[SubPart]
    settings: dict | None = None


def mesh_xml_painted(mesh: trimesh.Trimesh, sup_want=None, sup_block=None, seam=None) -> str:
    want_set = set(int(i) for i in (sup_want if sup_want is not None else ()))
    block_set = set(int(i) for i in (sup_block if sup_block is not None else ()))
    seam_set = set(int(i) for i in (seam if seam is not None else ()))
    v_lines = [f'    <vertex x="{x:.8g}" y="{y:.8g}" z="{z:.8g}"/>' for x, y, z in mesh.vertices]
    t_lines = []
    for idx, (v1, v2, v3) in enumerate(mesh.faces):
        extra = ""
        if idx in want_set:
            extra += ' paint_supports="4"'
        elif idx in block_set:
            extra += ' paint_supports="8"'
        if idx in seam_set:
            extra += ' paint_seam="4"'
        t_lines.append(f'    <triangle v1="{v1}" v2="{v2}" v3="{v3}"{extra}/>')
    return "   <mesh>\n    <vertices>\n" + "\n".join(v_lines) + "\n    </vertices>\n    <triangles>\n" + "\n".join(t_lines) + "\n    </triangles>\n   </mesh>"


def esc(val) -> str:
    return str(val).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")


def write_multi_3mf(template_path: Path, output_path: Path, objects: list[PlateObject],
                    title: str, description: str, plate_names: dict[int, str]):
    from PIL import Image, ImageDraw

    plates = sorted(plate_names)
    groups = {p: [i for i, obj in enumerate(objects) if obj.plate == p] for p in plates}
    bounds = {}
    for i, obj in enumerate(objects):
        all_v = np.vstack([sp.mesh.vertices for sp in obj.subparts]) @ obj.linear
        bounds[i] = np.array([all_v.min(axis=0), all_v.max(axis=0)])

    positions = {i: pos for p, ids in groups.items() for i, pos in plate_layout(ids, bounds).items()}
    columns = math.ceil(math.sqrt(len(plates)))  # 2 columns for 3 plates!

    with zipfile.ZipFile(template_path) as src:
        proj_cfg = json.loads(src.read("Metadata/project_settings.config"))
        palette = proj_cfg["filament_colour"]

        HEAD = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
        )
        files = {}
        res_xml, items_xml, rels_xml, cfg_objs = [], [], [], []
        plate_insts = {p: [] for p in plates}
        next_id = 1

        for i, obj in enumerate(objects):
            member = f"3D/Objects/object_{i + 1}.model"
            sub_objs, sub_comps, sub_parts = [], [], []
            for k, sp in enumerate(obj.subparts):
                cid = next_id
                next_id += 1
                m_xml = mesh_xml_painted(sp.mesh, sp.paint_supports_wanted, sp.paint_supports_blocked, sp.paint_seam)
                sub_objs.append(f'  <object id="{cid}" p:UUID="{uuid.uuid4()}" type="model">\n{m_xml}\n  </object>')
                sub_comps.append(f'<component objectid="{cid}" p:path="/{member}" p:UUID="{uuid.uuid4()}"/>')
                pmeta = [
                    ("name", sp.name), ("matrix", "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"),
                    ("source_file", output_path.name), ("source_object_id", i), ("source_volume_id", k),
                    ("source_offset_x", 0), ("source_offset_y", 0), ("source_offset_z", 0),
                    ("extruder", sp.extruder),
                ]
                sub_parts.append(
                    f'    <part id="{cid}" subtype="normal_part">\n'
                    + "".join(f'      <metadata key="{mk}" value="{esc(mv)}"/>\n' for mk, mv in pmeta)
                    + f'      <mesh_stat face_count="{len(sp.mesh.faces)}" edges_fixed="0" degenerate_facets="0" '
                      'facets_removed="0" facets_reversed="0" backwards_edges="0"/>\n    </part>\n'
                )
            files[member] = (HEAD + ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n <resources>\n'
                             + "\n".join(sub_objs) + "\n </resources>\n <build/>\n</model>\n")

            pid = next_id
            next_id += 1
            res_xml.append(f'<object id="{pid}" type="model" p:UUID="{uuid.uuid4()}"><components>'
                           + "".join(sub_comps) + "</components></object>")
            p_row, p_col = divmod(obj.plate - 1, columns)
            xyz = positions[i] + np.array([307.2 * p_col, -307.2 * p_row, 0.0])
            xform_str = " ".join(f"{v:.11g}" for v in np.r_[obj.linear.ravel(), xyz])
            items_xml.append(f'<item objectid="{pid}" p:UUID="{uuid.uuid4()}" printable="1" transform="{xform_str}"/>')
            rels_xml.append(f'<Relationship Target="/{member}" Id="rel-{i + 1}" '
                            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
            ometa = [("name", obj.name), ("extruder", obj.extruder), *((obj.settings or {}).items())]
            cfg_objs.append(
                f'  <object id="{pid}">\n'
                + "".join(f'    <metadata key="{mk}" value="{esc(mv)}"/>\n' for mk, mv in ometa)
                + "".join(sub_parts) + "  </object>\n"
            )
            plate_insts[obj.plate].append(
                f'    <model_instance>\n      <metadata key="object_id" value="{pid}"/>\n'
                f'      <metadata key="instance_id" value="0"/>\n'
                f'      <metadata key="identify_id" value="{1000 + i}"/>\n    </model_instance>\n'
            )

        today = date.today().isoformat()
        files["3D/3dmodel.model"] = (
            HEAD + ' <metadata name="Application">BambuStudio-02.06.00.51</metadata>\n'
            ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
            f' <metadata name="Title">{esc(title)}</metadata>\n'
            f' <metadata name="Description">{esc(description)}</metadata>\n'
            f' <metadata name="CreationDate">{today}</metadata>\n <metadata name="ModificationDate">{today}</metadata>\n'
            ' <metadata name="Thumbnail_Middle">/Metadata/plate_1.png</metadata>\n'
            ' <metadata name="Thumbnail_Small">/Metadata/plate_1_small.png</metadata>\n'
            " <resources>\n  " + "\n  ".join(res_xml) + "\n </resources>\n"
            f' <build p:UUID="{uuid.uuid4()}">\n  ' + "\n  ".join(items_xml) + "\n </build>\n</model>\n"
        )
        files["3D/_rels/3dmodel.model.rels"] = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(rels_xml) + "</Relationships>\n"
        )
        plate_blocks = []
        for p in plates:
            plate_blocks.append(
                f'  <plate>\n    <metadata key="plater_id" value="{p}"/>\n'
                f'    <metadata key="plater_name" value="{esc(plate_names[p])}"/>\n'
                '    <metadata key="locked" value="false"/>\n'
                f'    <metadata key="thumbnail_file" value="Metadata/plate_{p}.png"/>\n'
                + "".join(plate_insts[p]) + "  </plate>\n"
            )
        files["Metadata/model_settings.config"] = (
            '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "".join(cfg_objs) + "".join(plate_blocks) + "</config>\n"
        )

        # Render multi-color isometric plate thumbnails accurately showing each subpart's real extruder color!
        eye = np.array([0.51, -0.73, 0.49])
        eye /= np.linalg.norm(eye)
        right = np.cross([0, 0, 1], eye)
        right /= np.linalg.norm(right)
        up = np.cross(eye, right)
        basis = np.column_stack([right, -up, eye])

        for p in plates:
            tris_l, dist_l, shade_l = [], [], []
            for idx in groups[p]:
                obj = objects[idx]
                for sp in obj.subparts:
                    v = sp.mesh.vertices @ obj.linear + positions[idx]
                    f = v[sp.mesh.faces]
                    norms = np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0])
                    mask = norms @ eye > 0
                    norms = norms[mask]
                    norms /= np.maximum(np.linalg.norm(norms, axis=1)[:, None], 1e-12)
                    proj = f[mask] @ basis
                    tris_l.append(proj[:, :, :2])
                    dist_l.append(proj[:, :, 2].mean(axis=1))
                    lt = np.maximum(0.0, norms @ [0.15, -0.45, 0.88]) * 0.49 + 0.47
                    rgb = bytes.fromhex(palette[sp.extruder - 1].lstrip("#")[:6])
                    shade_l.append((lt[:, None] * list(rgb)).clip(0, 255).astype(np.uint8))
            tris = np.concatenate(tris_l)
            lo_p, hi_p = tris.min(axis=(0, 1)), tris.max(axis=(0, 1))
            sc = 920 / max(hi_p - lo_p)
            pix = ((tris - (hi_p + lo_p) / 2) * sc + 512).round().astype(int)
            rgb_all = np.concatenate(shade_l).tolist()
            im = Image.new("RGB", (1024, 1024), (244, 246, 248))
            drw = ImageDraw.Draw(im)
            for ti in np.argsort(np.concatenate(dist_l)):
                drw.polygon(pix[ti].ravel().tolist(), fill=tuple(rgb_all[ti]))
            im512 = im.resize((512, 512), Image.Resampling.LANCZOS)
            files[f"Metadata/plate_{p}.png"] = png(im512)
            files[f"Metadata/plate_{p}_small.png"] = png(im512.resize((128, 128), Image.Resampling.LANCZOS))
            im512.save(output_path.parent / f"preview-plate_{p}.png")
            if p == 1:
                files["Auxiliaries/.thumbnails/thumbnail_3mf.png"] = png(im512)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as dst:
            for k in ("[Content_Types].xml", "Metadata/project_settings.config", "Metadata/slice_info.config", "_rels/.rels"):
                dst.writestr(k, src.read(k))
            for k, val in files.items():
                dst.writestr(k, val)

    return positions, columns


def frame_paint_v4(mesh: trimesh.Trimesh, shift: np.ndarray):
    """Support painting on the V5 tilted frame:
      wanted  = flat bottom face of the foot boss (z = -14.50 mm)
      blocked = spine tunnel & bottom T-slot, foot bayonet channels, catch column grooves/channels, and top magnet slot.
    """
    centres = (mesh.triangles_center + shift) @ c.TILT.T
    normals = mesh.face_normals @ c.TILT.T
    wanted = np.flatnonzero((normals[:, 2] < -0.99) & (np.abs(centres[:, 2] - SLEEVE_BOT) < 0.03))

    blocked = np.zeros(len(centres), bool)
    # 1. Spine tunnel, bottom T-crossbar recess, and top Ø3.4 mm spine push-out hole (+Y side)
    blocked |= (np.abs(centres[:, 0]) < 18.0) & (centres[:, 1] > m.FACE_Y - 0.2) & (centres[:, 2] <= m.CAP_TOP + 0.5)
    # 2. Foot boss radial bayonet lugs & undercuts (-14.0 .. -1.6) so no stray support lands on bayonet faces!
    r_xy = np.hypot(centres[:, 0], centres[:, 1])
    blocked |= (centres[:, 2] > SLEEVE_BOT + 0.4) & (centres[:, 2] < SLEEVE_TOP + 0.1) & (r_xy > BOSS_R - 0.5)
    # 3. Catch column grooves & snap channels (-Y column)
    for bay in range(m.LEVELS):
        blocked |= ((np.abs(centres[:, 0]) < 19.5) & (centres[:, 1] < -m.FACE_Y + 0.2) & (centres[:, 1] > -m.FACE_Y - 2.6)
                    & (centres[:, 2] > bay * m.PITCH + m.SHELF - 0.1) & (centres[:, 2] < (bay + 1) * m.PITCH + 0.1))
    # 4. Top cap magnet slot & pin hole
    blocked |= ((np.abs(centres[:, 0]) < 7.0) & (centres[:, 2] > m.BODY_TOP - 0.2)
                & (centres[:, 2] < m.CAP_TOP - 0.2) & (np.abs(centres[:, 1]) > 3.0))
    # Brace the outside near the cap, clear of the magnet slot.
    x, y, z = centres.T
    brace = (np.abs(x)>7) & (np.abs(x)<13) & (y<-21) & (z>145) & (z<152.6)
    wanted = np.union1d(wanted, np.flatnonzero(brace & (mesh.face_normals[:,2] < -0.4)))
    blocked[wanted] = False
    return wanted, np.flatnonzero(blocked)


def seam_paint_lid(mesh: trimesh.Trimesh):
    wide, deep = m.SEAM_GROOVE
    ctrs = mesh.triangles_center
    return np.flatnonzero((ctrs[:, 0] < -(m.CONCEPTS["push"]["outer"] - deep - 0.05)) & (np.abs(ctrs[:, 1]) < wide / 2 + 0.1))


def build_all(slice_dir: Path | None = None):
    (OUT / "CAD").mkdir(parents=True, exist_ok=True)

    print("1/5 Building V5 frame, magnet spine & keyed knurled sleeve...", flush=True)
    f_cq = frame_solid()
    spine_cq = magnet_spine_solid()
    sleeve_tm = knurled_sleeve_mesh()

    # Export B-Rep STEPs for CAD archive!
    cq.exporters.export(f_cq, str(OUT / "CAD" / "frame-upright.step"))
    cq.exporters.export(spine_cq, str(OUT / "CAD" / "magnet-spine.step"))

    # Add Helix side-click pads to frame, tilt 45 deg, seat 1 layer into bed, and compute support painting!
    f_upright_tm = hc.with_pads(clean_mesh("frame_v4", f_cq), "side")
    f_tilted = f_upright_tm.copy()
    f_tilted.vertices = f_tilted.vertices @ c.TILT
    lo, hi = f_tilted.bounds
    shift = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2] + a.BED_SEAT])
    f_tilted.vertices -= shift
    f_tilted = f_tilted.slice_plane([0, 0, 0], [0, 0, 1], cap=True)
    if not f_tilted.is_volume or f_tilted.body_count != 1:
        raise RuntimeError("Tilted V5 frame is not one closed volume!")
    wanted, blocked = frame_paint_v4(f_tilted, shift)

    spine_tm = clean_mesh("magnet_spine", spine_cq)
    # Center spine & sleeve around XY origin so plate_layout places them tightly & cleanly
    spine_centered = spine_tm.copy()
    spine_centered.apply_translation(-spine_centered.bounds.mean(axis=0))
    sleeve_centered = sleeve_tm.copy()
    sleeve_centered.apply_translation(-sleeve_centered.bounds.mean(axis=0))

    print("2/5 Building Botanical Luxe 2-color lid & quarter-turn bayonet medallion...", flush=True)
    lid_green_tm, lid_crown_tm, lid_word_tm, lid_cq = lid_botanical_parts()
    med_cq = bayonet_medallion_solid()
    med_tm = clean_mesh("bayonet_medallion", med_cq)
    cq.exporters.export(lid_cq, str(OUT / "CAD" / "lid.step"))
    cq.exporters.export(med_cq, str(OUT / "CAD" / "bayonet-medallion.step"))

    seam_green = seam_paint_lid(lid_green_tm)
    seam_crown = seam_paint_lid(lid_crown_tm)
    # Hide purple letter start/stop seams on the inner back face (against the green shell) so the outer lettering stays spotless!
    wc_word = lid_word_tm.triangles_center
    seam_word = np.flatnonzero(np.hypot(wc_word[:, 0], wc_word[:, 1]) < m.CONCEPTS["push"]["outer"] - WORD_DEPTH + 0.12)

    print("3/5 Building 7 low-rattle 18.9 mm drawers (SUN..SAT)...", flush=True)
    drawers_tm = {}
    for day in m.WEEKDAYS:
        d_cq = drawer_v4_solid(day)
        if day == "WED":
            cq.exporters.export(d_cq, str(OUT / "CAD" / "drawer-WED.step"))
        drawers_tm[day] = clean_mesh(f"drawer_{day}", d_cq)

    print("4/5 Running model-level kinematic & interference checks...", flush=True)
    # Verify:
    # 1. Spine inside upright frame: 0.0 mm3 clash!
    # 2. Knurled sleeve locked on upright frame: 0.0 mm3 clash with frame AND 0.0 mm3 clash with spine;
    #    twisted 5 deg WITH spine installed -> MUST CLASH (> 2.0 mm3, locked by spine T-crossbar!);
    #    pulled -0.5 mm down while locked -> MUST CLASH (> 5.0 mm3, held by 5 bayonet shelves!).
    # 3. Check loaded magnet clearance and retention below.
    def ov(x, y):
        overlap = trimesh.boolean.intersection([x, y], engine="manifold")
        return 0.0 if overlap.is_empty else float(overlap.volume)
    f_bare_tm = clean_mesh("f_bare", f_cq)
    c_spine_frame = ov(spine_tm, f_bare_tm)
    c_sleeve_frame = ov(sleeve_tm, f_bare_tm)
    c_sleeve_spine = ov(sleeve_tm, spine_tm)
    sleeve_twisted = sleeve_tm.copy()
    sleeve_twisted.apply_transform(trimesh.transformations.rotation_matrix(radians(5.0), [0, 0, 1]))
    c_sleeve_locked_rot = ov(sleeve_twisted, spine_tm)
    sleeve_pulled = sleeve_tm.copy()
    sleeve_pulled.apply_translation([0, 0, -0.5])
    c_sleeve_locked_ax = ov(sleeve_pulled, f_bare_tm)

    assert c_spine_frame < 0.01, f"Spine clashed with frame: {c_spine_frame}"
    assert c_sleeve_frame < 0.01, f"Sleeve clashed with frame: {c_sleeve_frame}"
    assert c_sleeve_spine < 0.01, f"Sleeve clashed with spine: {c_sleeve_spine}"
    assert c_sleeve_locked_rot > 1.5, f"Spine T-key did not lock sleeve rotation ({c_sleeve_locked_rot})!"
    assert c_sleeve_locked_ax > 5.0, f"Bayonet lugs did not lock sleeve axially ({c_sleeve_locked_ax})!"

    # Check the actual seven loaded seats, including the measured disc thickness.
    seat_y = TUNNEL_Y0 + SLIDE_GAP + SPINE_THICK - BACKING
    discs = trimesh.util.concatenate([
        clean_mesh("disc", m.cyl_y(m.MAGNET_D / 2, seat_y - 3.18, seat_y, 0, magnet_center_z(i)))
        for i in range(m.LEVELS)])
    magnet_clash = ov(discs, f_bare_tm)
    assert magnet_clash < 0.01
    assert discs.bounds[0,1] - spine_tm.bounds[0,1] >= 0.19
    assert ov(discs.copy().apply_translation([0,-0.65,0]), f_bare_tm) > 10
    # Only the spring noses may contact the channel during the final push.
    withdrawing = spine_tm.copy().apply_translation([0,0,-1.60])
    clash = trimesh.boolean.intersection([withdrawing, f_bare_tm], engine="manifold")
    assert clash.volume > 0.1 and np.min(abs(clash.vertices[:,0])) > TUNNEL_HALF_X - 0.02
    assert np.max(abs(clash.vertices[:,2] - LOCK_Z + 1.60)) < 1.0
    arm_length = ARM_ROOT - LOCK_Z
    deflection = spine_tm.section(plane_origin=[0,0,LOCK_Z],plane_normal=[0,0,1]).bounds[1,0] - TUNNEL_HALF_X
    # Each flat-printed arm takes the radial reaction at the nose and
    # bends in the plate plane. A simple beam estimate excludes root concentration.
    root_cut = spine_tm.section(plane_origin=[0,0,ARM_ROOT], plane_normal=[0,0,1])
    rail = root_cut.vertices[root_cut.vertices[:,0] > 4.0,0]
    root_width = np.ptp(rail)
    assert abs(root_width - ARM_WIDTH) < 0.02
    strain = 1.5 * deflection * root_width / arm_length**2
    # Check that both sides of each release cam taper back inside the bore.
    for z in (LOCK_Z - 0.84, LOCK_Z + 0.84):
        profile = spine_tm.section(plane_origin=[0,0,z], plane_normal=[0,0,1])
        assert np.max(abs(profile.vertices[:,0])) < TUNNEL_HALF_X
    # Entry orientation and final twist must both clear the five sleeve lugs.
    for turn in (-FOOT_BAYO_TWIST, -FOOT_BAYO_TWIST/2):
        part = sleeve_tm.copy().apply_transform(trimesh.transformations.rotation_matrix(radians(turn), [0,0,1]))
        assert ov(part, f_bare_tm) < 0.01
        if turn == -FOOT_BAYO_TWIST:
            assert ov(part.apply_translation([0,0,-5.5]), f_bare_tm) < 0.01
    assert 0.15 < deflection < 0.25 and 0 < strain < 0.006
    print(f"Loaded spine clash {magnet_clash:.5f} mm3, arm deflection {deflection:.3f} mm, estimated strain {strain:.2%}")
    # A 3 mm round gauge bounds a 2.5 mm hex key across corners.
    ymid = (TUNNEL_Y0 + TUNNEL_Y1) / 2
    push = clean_mesh("push", m.cyl(1.5, TUNNEL_TOP_Z-12, m.CAP_TOP+5, 0, ymid))
    pull = clean_mesh("pull", m.cyl_y(1.5, 0, 40, 0, PULL_Z-12))
    assert ov(push, f_bare_tm) < 0.01
    assert ov(pull, spine_tm.copy().apply_translation([0,0,-12])) < 0.01
    assert ov(pull, f_bare_tm) + ov(pull, sleeve_tm) < 0.01
    for angle in (-0.65, 0.65):
        turn = trimesh.transformations.rotation_matrix(radians(angle), [0,0,1])
        assert ov(sleeve_tm.copy().apply_transform(turn), spine_tm) > 0.01
    assert ov(sleeve_tm.copy().apply_translation([0,0,-0.22]), f_bare_tm) > 0.1
    # Export STLs
    f_tilted.export(OUT / "CAD" / "frame-as-printed.stl")
    spine_tm.export(OUT / "CAD" / "magnet-spine.stl")
    sleeve_tm.export(OUT / "CAD" / "knurled-base-sleeve.stl")
    med_tm.export(OUT / "CAD" / "bayonet-medallion.stl")
    lid_green_tm.export(OUT / "CAD" / "lid-green-body.stl")
    lid_crown_tm.export(OUT / "CAD" / "lid-purple-crown.stl")
    lid_word_tm.export(OUT / "CAD" / "lid-purple-wordmark.stl")
    for day, dtm in drawers_tm.items():
        dtm.export(OUT / "CAD" / f"drawer-{day}.stl")

    if not c.TEMPLATE.is_file():
        if slice_dir is not None:
            raise FileNotFoundError("Set ECLIPSE_TEMPLATE to an X1C project to slice")
        print("CAD complete. Set ECLIPSE_TEMPLATE for local Bambu packaging.")
        return OUT / "CAD"
    print("5/5 Packaging 3-plate Botanical Luxe 3MF...", flush=True)
    plate_names = {
        1: "Plate 1 - Frame and Spine (Green)",
        2: "Plate 2 - Drawers, Knurl Grip and Medallion (Purple)",
        3: "Plate 3 - Botanical Luxe 2-Color Lid",
    }
    objs = [
        # Plate 1 (Green)
        PlateObject(
            "Frame, V5 seamless, 45 deg on raft & tree supports", 1, GREEN_SLOT, np.eye(3),
            [SubPart("Frame V5", f_tilted, GREEN_SLOT, wanted, blocked, None)],
            FRAME_SETTINGS,
        ),
        PlateObject(
            "Magnet spine, 7 sockets, flat (no supports)", 1, GREEN_SLOT, FLAT_ON_PLUS_Y,
            [SubPart("Magnet spine", spine_centered, GREEN_SLOT)],
            None,
        ),
        # Plate 2 (Purple)
        *[PlateObject(f"Drawer {day}", 2, PURPLE_SLOT, np.eye(3),
                      [SubPart(f"Drawer {day}", dtm, PURPLE_SLOT)], None)
          for day, dtm in drawers_tm.items()],
        PlateObject(
            "Diamond-knurled base grip, top down", 2, PURPLE_SLOT, FLIP,
            [SubPart("Diamond-knurled base grip", sleeve_centered, PURPLE_SLOT)],
            None,
        ),
        PlateObject(
            "Bayonet top medallion, face down", 2, PURPLE_SLOT, FLIP,
            [SubPart("Bayonet top medallion", med_tm, PURPLE_SLOT)],
            None,
        ),
        # Plate 3 (2-Color AMS Lid)
        PlateObject(
            "Botanical Luxe Lid, roof down (Green + Purple inlays)", 3, GREEN_SLOT, FLIP,
            [
                SubPart("Lid main body (Green)", lid_green_tm, GREEN_SLOT, None, None, seam_green),
                SubPart("Crown chamfer & face (Purple)", lid_crown_tm, PURPLE_SLOT, None, None, seam_crown),
                SubPart("ECLIPSE 14 inlaid wordmark (Purple)", lid_word_tm, PURPLE_SLOT, None, None, seam_word),
            ],
            LID_SETTINGS,
        ),
    ]

    tmp_tpl = OUT / "tpl.tmp.3mf"  # local template, never distributed
    shutil.copyfile(c.TEMPLATE, tmp_tpl)
    try:
        c.use_filament_preset(tmp_tpl, PURPLE_SLOT, PURPLE_PRESET[0], *PURPLE_PRESET[1:])
        c.use_filament_preset(tmp_tpl, GREEN_SLOT, GREEN_PRESET[0], *GREEN_PRESET[1:])
        write_multi_3mf(
            tmp_tpl, PROJECT, objs,
            "ECLIPSE 14 | V5 Botanical Luxe",
            "Matte Grass Green seamless frame, magnet spine & lid with Silk+ Purple diamond-knurled grip, crown, inlaid text, medallion & drawers.",
            plate_names,
        )
    finally:
        tmp_tpl.unlink(missing_ok=True)

    # Keep the tested frame raft and use the prime tower on the inlaid lid.
    c.set_process(PROJECT, {
        **c.PROCESS,
        **a.BASELINE_SUPPORT,
        "enable_support": "0",
        "raft_layers": "0",
        "brim_type": "no_brim",
        "sparse_infill_pattern": "gyroid",
        "enable_prime_tower": "1",
        "prime_tower_width": "30",
    })

    # V4 owners can keep their seven drawers, lid and medallion.
    upgrade = OUT / "Eclipse14-Upgrade-X1C.3mf"
    write_multi_3mf(PROJECT, upgrade, [objs[0], objs[1], objs[9]],
                    "Eclipse 14 V5 upgrade", "Use with the V4 drawers, medallion and lid.",
                    {1: plate_names[1], 2: "Plate 2 - Replacement base grip (Purple)"})
    facts = dict(
        edition="V5 Botanical Luxe",
        printed_parts=len(objs),
        frame_tilted_extents_mm=[round(float(v), 1) for v in f_tilted.extents],
        frame_shift_mm=[round(float(v), 4) for v in shift],
        bottom_face_painted_mm2=round(float(f_tilted.area_faces[wanted].sum()), 1),
        blocker_triangles=int(len(blocked)),
        spine_extents_mm=[round(float(v), 1) for v in spine_tm.extents],
        knurl_sleeve_mm=[round(float(v), 1) for v in sleeve_tm.extents],
        drawer_mm=[round(float(v), 1) for v in drawers_tm["WED"].extents],
        medallion_mm=[round(float(v), 1) for v in med_tm.extents],
        kinematic_checks=dict(
            loaded_magnets_vs_frame_mm3=round(magnet_clash, 5),
            catch_travel_mm=round(float(deflection), 3),
            estimated_root_strain=round(float(strain), 5),
            spine_vs_frame_mm3=round(c_spine_frame, 4),
            sleeve_vs_frame_mm3=round(c_sleeve_frame, 4),
            sleeve_vs_spine_mm3=round(c_sleeve_spine, 4),
            sleeve_rot_lock_clash_mm3=round(c_sleeve_locked_rot, 2),
            sleeve_axial_lock_clash_mm3=round(c_sleeve_locked_ax, 2),
        ),
        filaments={"1": PURPLE_PRESET[0], "2": GREEN_PRESET[0]},
    )

    if slice_dir is not None:
        print("Running headless Bambu Studio slice across all 3 plates...", flush=True)
        res = c.slice_check(PROJECT, slice_dir)
        facts["slicer"] = {}
        for pl, p_name in zip(res["sliced_plates"], plate_names.values()):
            grams = round(sum(f["total_used_g"] for f in pl["filaments"]), 1)
            secs = round(pl["total_predication"])
            warn = pl.get("warning_message") or "none"
            facts["slicer"][p_name] = dict(seconds=secs, grams=grams, filaments=pl["filaments"], warning=warn)
            print(f"  {p_name}: {secs} s ({secs/3600:.2f} h), {grams} g, warning: {warn}", flush=True)

    (OUT / "facts.json").write_text(json.dumps(facts, indent=2))
    print("Wrote", PROJECT, flush=True)
    return PROJECT


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--slice", type=Path, help="Scratch folder for Bambu Studio headless slice")
    build_all(ap.parse_args().slice)
