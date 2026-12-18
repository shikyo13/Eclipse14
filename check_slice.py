"""Comprehensive G-code verifier for Eclipse 14 V5 'Botanical Luxe' across all 3 sliced plates.

  python check_slice.py <slice_folder> [project.3mf]
"""
from __future__ import annotations

from collections import Counter, defaultdict
import json
from math import cos, radians, sin
from pathlib import Path
import re
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import print_setup as c
import gcode_read as g
import helix_click as hcl
import model as m
import eclipse as v4

folder = Path(sys.argv[1])
project = Path(sys.argv[2]) if len(sys.argv) > 2 else v4.PROJECT
spots = g.placements(project)

# Object indices in eclipse.build_all():
# 0: Frame (plate 1), 1: Spine (plate 1), 2..8: Drawers SUN..SAT (plate 2),
# 9: Knurled sleeve (plate 2), 10: Bayonet medallion (plate 2), 11: Botanical Luxe Lid (plate 3)
FRAME_IDX, SPINE_IDX = 0, 1
DRAWER_IDX0 = 2
SLEEVE_IDX, MED_IDX = 9, 10
LID_IDX = 11

problems = []


def expect(label: str, good: bool, detail: str = "") -> bool:
    if not good:
        problems.append(label)
        print(f"   WRONG: {label} {detail}")
    return good


def local_3plate(index: int, plate: int) -> np.ndarray:
    """2-column grid layout for 3 plates (plate 1: row 0 col 0, plate 2: row 0 col 1, plate 3: row 1 col 0)."""
    row, col = divmod(plate - 1, 2)
    return np.r_[spots[index] - [g.PLATE * col, -g.PLATE * row] + [0.0, g.DY], 0.0]


def gcode_meta(path: Path) -> dict:
    text = path.read_text(errors="replace")
    beds = [int(x) for x in re.findall(r"^M1[49]0 S(\d+)", text, re.M) if int(x) > 0]
    nozzles = [int(x) for x in re.findall(r"^M10[49] S(\d+)", text, re.M) if int(x) >= 180]
    # M620 S<n>A marks real filament tool loads (S255 is end unload)
    tools = []
    z_cur = 0.0
    for line in text.splitlines():
        if line.startswith("; Z_HEIGHT:"):
            z_cur = round(float(line.split(":")[1]), 2)
        else:
            mt = re.match(r"^M620 S(\d+)A", line)
            if mt and int(mt.group(1)) < 16:
                tools.append((z_cur, int(mt.group(1)) + 1))
    presets = re.search(r"^; filament_settings_id = (.*)$", text, re.M)
    return dict(beds=beds, nozzles=nozzles, tools=tools, presets=presets.group(1) if presets else "")


# ===========================================================================
# 1. Header, Filament, Swap & Constant-Bed-Temp Checks Across All 3 Plates
# ===========================================================================
m1 = gcode_meta(folder / "plate_1.gcode")
print(f"PLATE 1 (Green Frame & Spine): tools={m1['tools']}, beds={set(m1['beds'])}, last_noz={m1['nozzles'][-1] if m1['nozzles'] else None}")
expect("plate 1 single-color Green (slot 2, 1 load)", [t for _, t in m1["tools"]] == [v4.GREEN_SLOT], str(m1["tools"]))
expect("plate 1 constant 65 C bed", set(m1["beds"]) == {65}, str(set(m1["beds"])))
expect("plate 1 nozzle 223 C", m1["nozzles"] and 223 in m1["nozzles"], str(m1["nozzles"][-4:]))

m2 = gcode_meta(folder / "plate_2.gcode")
print(f"PLATE 2 (Purple Drawers, Knurl & Medallion): tools={m2['tools']}, beds={set(m2['beds'])}, last_noz={m2['nozzles'][-1] if m2['nozzles'] else None}")
expect("plate 2 single-color Purple (slot 1, 1 load)", [t for _, t in m2["tools"]] == [v4.PURPLE_SLOT], str(m2["tools"]))
expect("plate 2 constant 65 C bed", set(m2["beds"]) == {65}, str(set(m2["beds"])))
expect("plate 2 nozzle 227 C", m2["nozzles"] and 227 in m2["nozzles"], str(m2["nozzles"][-4:]))

m3 = gcode_meta(folder / "plate_3.gcode")
swaps_p3 = len(m3["tools"])
max_swap_z = max((z for z, _ in m3["tools"]), default=0.0)
print(f"PLATE 3 (2-Color Lid): {swaps_p3} tool loads, first={m3['tools'][0] if m3['tools'] else None}, last_swap_z={max_swap_z:.2f} mm, beds={set(m3['beds'])}")
expect("plate 3 starts with Purple crown on bed (slot 1)", bool(m3["tools"]) and m3["tools"][0][1] == v4.PURPLE_SLOT)
expect("plate 3 uses both Purple (1) and Green (2)", {t for _, t in m3["tools"]} == {v4.PURPLE_SLOT, v4.GREEN_SLOT})
expect("plate 3 finishes in Green with zero swaps above Z=15 mm", m3["tools"][-1][1] == v4.GREEN_SLOT and max_swap_z < 15.0, f"max_swap_z={max_swap_z}")
expect("plate 3 reasonable swap count (15..40)", 15 <= swaps_p3 <= 40, f"swaps={swaps_p3}")
expect("plate 3 constant 65 C bed (zero G10 thermal drop!)", set(m3["beds"]) == {65}, str(set(m3["beds"])))

# ===========================================================================
# 2. Plate 1: Frame & Magnet Spine Toolpath Audit
# ===========================================================================
layers1, _ = g.read(folder / "plate_1.gcode")
frame_at = local_3plate(FRAME_IDX, 1)
spine_at = local_3plate(SPINE_IDX, 1)

in_spine = lambda x, y: (np.abs(x - spine_at[0]) < 20.0) & (np.abs(y - spine_at[1]) < 84.0)
f_heights, f_segs = g.packed(layers1, lambda x, y: ~in_spine(x, y))
s_heights, s_segs = g.packed(layers1, in_spine)

facts = json.loads((v4.OUT / "facts.json").read_text())
shift = np.array(facts["frame_shift_mm"])
body_zs = [zz for zz in f_heights if any(not k.startswith("Support") for k in f_segs[zz][1])]
lift = body_zs[0] - 0.2
print(f"FRAME V5: first frame layer at {body_zs[0]} mm (raft lift {lift:.2f} mm), top {f_heights[-1]} mm")


def frame_pt(p):
    return np.asarray(p) @ c.TILT - shift + frame_at + [0.0, 0.0, lift]


def to_frame(pts):
    return (np.asarray(pts) - frame_at - [0.0, 0.0, lift] + shift) @ c.TILT.T


def is_plastic(pf, reach=0.28, dz=0.25):
    got = g.near(f_heights, f_segs, frame_pt(pf), reach, dz)
    return bool({k for k in got if not k.startswith("Support")}), bool({k for k in got if k.startswith("Support")})


# Check all 7 bays: snap lips, channels, grooves, bay middles, matching Day and Night shelves, and Spine tunnel!
foot_x, top_x, land_x, lead_x = m.lip_x()
face_y = -m.FACE_Y
spots_checked = 0
for bay in range(m.LEVELS):
    dz = v4.drawer_z_v4(bay)
    ceiling = (bay + 1) * m.PITCH
    slack = v4.GAP_Z_V4 + 0.35
    zc = (dz + m.SNAP_Z[0] - slack + ceiling - 0.2) / 2
    zl = dz + (m.LUG_LOW[0] + m.LUG_LOW[1]) / 2
    expect(f"bay {bay}: snap lip plastic", is_plastic([(top_x + land_x) / 2, face_y - 0.45, zc])[0])
    expect(f"bay {bay}: lug groove end plastic", is_plastic([-m.STOP_X - 1.2, face_y - m.GROOVE_DEPTH / 2, zl])[0])
    for x_ch in (-14.0, foot_x - 0.6, lead_x + 1.2):
        pl, sp = is_plastic([x_ch, face_y - m.SNAP_CHANNEL / 2, zc])
        expect(f"bay {bay}: channel empty at x={x_ch:.1f}", not pl and not sp)
    expect(f"bay {bay}: bay middle empty", not g.near(f_heights, f_segs, frame_pt([0, 0, dz + 9.0]), 4.0, 2.0))
    # Spine tunnel empty at magnet center!
    pl_t, sp_t = is_plastic([0.0, (v4.TUNNEL_Y0 + v4.TUNNEL_Y1) / 2, v4.magnet_center_z(bay)], 1.0, 0.4)
    expect(f"bay {bay}: internal spine tunnel empty", not pl_t and not sp_t)
    # Unbroken outer +Y helical perimeter wall outside tunnel (minimum screw trough is r = 25.60 mm)!
    expect(f"bay {bay}: seamless +Y outer wall plastic", is_plastic([0.0, 25.4, v4.magnet_center_z(bay)], 0.8, 0.4)[0])
    for side in (-1, 1):
        # Probe both real outer arcs, including the top bay's ceiling.
        expect(f"bay {bay}: roof arc {side:+d}", is_plastic([side * 25.05, 0.0, ceiling + m.SHELF/2], 0.45, 0.25)[0])
    spots_checked += 10
print(f"   all {m.LEVELS} bays, spine tunnel, seamless +Y wall, matching Day and Night roofs checked ({spots_checked} probes)")

# Walk every support segment on Plate 1: verify 0 intrusion & verify foot + top cap contact!
in_way, touch = defaultdict(float), defaultdict(float)
for zz in f_heights:
    s, kinds = f_segs[zz]
    pick = np.array([k.startswith("Support") for k in kinds])
    if not pick.any() or zz < body_zs[0]:
        continue
    seg = s[pick]
    length = np.hypot(seg[:, 2] - seg[:, 0], seg[:, 3] - seg[:, 1])
    steps = np.maximum(np.ceil(length / 0.25).astype(int), 1)
    idx = np.repeat(np.arange(len(seg)), steps)
    t = (np.concatenate([np.arange(n) for n in steps]) + 0.5) / steps[idx]
    pts = np.column_stack([seg[idx, 0] + t * (seg[idx, 2] - seg[idx, 0]),
                           seg[idx, 1] + t * (seg[idx, 3] - seg[idx, 1]),
                           np.full(len(idx), zz - 0.1)])
    fx, fy, fz = to_frame(pts).T
    piece = (length / steps)[idx]
    span = np.hypot(fx, fy) < 25.0
    # Check spine tunnel intrusion inside the column (above the bottom foot T-recess mouth z = -12.0 mm, which sits open on the supported bottom face)!
    hit_tun = (np.abs(fx) < v4.TUNNEL_HALF_X - 0.1) & (fy > v4.TUNNEL_Y0 + 0.1) & (fy < v4.TUNNEL_Y1 - 0.1) & (fz > v4.SLEEVE_BOT + 2.5) & (fz < v4.TUNNEL_TOP_Z)
    if hit_tun.any():
        in_way["spine tunnel"] += piece[hit_tun].sum()
    for bay in range(m.LEVELS):
        dz, ceiling = v4.drawer_z_v4(bay), (bay + 1) * m.PITCH
        hit_bay = span & (np.abs(fy) < m.FACE_Y - 0.08) & (fz > bay * m.PITCH + m.SHELF + 0.08) & (fz < ceiling - 0.08)
        if hit_bay.any():
            in_way[f"bay {bay}"] += piece[hit_bay].sum()
    contact = np.array(kinds)[pick][idx] == "Support interface"
    for name, hit in (("foot bottom face", fz < -2.0), ("round top cap", fz > m.BODY_TOP)):
        if (hit & contact).any():
            touch[name] += piece[hit & contact].sum()

for k_way, v_len in in_way.items():
    expect(f"no support inside {k_way}", v_len < 1.0, f"{v_len:.1f} mm")
print(f"   support interface contact: foot={touch['foot bottom face']:.0f} mm, round top cap={touch['round top cap']:.0f} mm")
expect("support props foot bottom face", touch["foot bottom face"] > 8000)
expect("support props top round cap", touch["round top cap"] > 80)

# Top Ø3.4 mm Spine push-out pin hole open & free of support!
pl_ph, sp_ph = is_plastic([0.0, (v4.TUNNEL_Y0 + v4.TUNNEL_Y1) / 2, m.BODY_TOP + m.TOP_CAP / 2], 0.55, 0.3)
expect("top Ø3.4 mm spine push-out hole open", not pl_ph and not sp_ph)

# Click pads on V5 frame
for p in hcl.pad_points("side"):
    rr = np.hypot(p[0], p[1])
    high = p.copy()
    high[:2] *= (rr - 0.2) / rr
    expect("frame side-click pad printed", is_plastic(high, 0.32, 0.18)[0])

# Magnet Spine on Plate 1: zero supports, printed from 0.2 to 4 mm, 7 sockets open, bridges solid!
spine_sup = sum(1 for zz in s_heights for k in s_segs[zz][1] if k.startswith("Support"))
expect("magnet spine has zero supports", spine_sup == 0, f"{spine_sup}")
expect("magnet spine printed flat at designed thickness", abs(s_heights[-1] - v4.SPINE_THICK) < 0.12 and s_heights[0] <= 0.25, f"{s_heights[0]}..{s_heights[-1]}")
spine_mid = (v4.SLEEVE_BOT + 0.15 + v4.TUNNEL_TOP_Z - 0.45) / 2
eye_y = spine_at[1] + v4.PULL_Z - spine_mid
expect("pull eye open", not any(g.near(s_heights, s_segs, [spine_at[0], eye_y, z], 1.30, 0.04) for z in s_heights))
for i in range(m.LEVELS):
    y = spine_at[1] + v4.magnet_center_z(i) - spine_mid
    def hit(dx, z):
        return bool(g.near(s_heights, s_segs, [spine_at[0] + dx, y, z], 0.25, 0.04))
    expect(f"socket {i} has a clear push hole", not any(hit(0, z) for z in s_heights))
    expect(f"socket {i} has three backing layers", all(hit(3.95, z) for z in (0.2, 0.4, 0.6)))
    expect(f"socket {i} has full magnet depth", not any(hit(3.95, z) for z in s_heights if z > 0.65))
    expect(f"socket {i} has two rails", all(hit(dx, 2.0) for dx in (-5.10, 5.10)))
for side in (-1, 1):
    y = spine_at[1] + v4.LOCK_Z - spine_mid
    for z in (0.4, 2.0, 3.8):
        expect("spring relief open", not g.near(s_heights,s_segs,[spine_at[0]+side*4.05,y,z],0.28,0.04))
        expect("retention tip present", bool(g.near(s_heights,s_segs,[spine_at[0]+side*6.4,y,z],0.25,0.04)))
print(f"SPINE: printed {s_heights[0]} to {s_heights[-1]} mm, support lines={spine_sup}")

# ===========================================================================
# 3. Plate 2: 7 Drawers, Knurled Sleeve & Bayonet Medallion
# ===========================================================================
layers2, _ = g.read(folder / "plate_2.gcode")
h2, s2 = g.packed(layers2)
sup2 = sum(1 for zz in h2 for k in s2[zz][1] if k.startswith("Support"))
expect("plate 2 has zero supports", sup2 == 0, f"{sup2}")
expect("plate 2 reaches 18.9 mm drawer height", abs(h2[-1] - v4.DRAWER_H_V4) < 0.21, f"top={h2[-1]}")

# Check knurled sleeve height (~12.75 mm) and open center bore
sl_at = local_3plate(SLEEVE_IDX, 2)
sl_zs = [zz for zz in h2 if g.near(h2, s2, [sl_at[0] + 28.0, sl_at[1], zz], 2.5, 0.05)]
sl_bore = g.near(h2, s2, [sl_at[0], sl_at[1], 6.0], 20.0, 1.0)
expect("knurled sleeve printed to ~12.8 mm", bool(sl_zs) and abs(max(sl_zs) - 12.75) < 0.3, str(max(sl_zs) if sl_zs else None))
expect("knurled sleeve bore clear", not sl_bore, str(sl_bore))

# Check medallion disc & open magnet cup
med_at = local_3plate(MED_IDX, 2)
expect("medallion disc printed on bed", bool(g.near(h2, s2, [med_at[0] + 4.0, med_at[1], 0.4], 0.8, 0.25)))
expect("medallion magnet cup open", not g.near(h2, s2, [med_at[0], med_at[1], 3.2], 3.0, 0.2))
print(f"PLATE 2 GEOMETRY: drawers top={h2[-1]} mm, knurled sleeve top={max(sl_zs):.2f} mm, supports={sup2}")

# ===========================================================================
# 4. Plate 3: Botanical Luxe 2-Color Lid (Seam, Windows, Floating WED, Click)
# ===========================================================================
layers3, starts3 = g.read(folder / "plate_3.gcode")
lid_at = local_3plate(LID_IDX, 3)
OUTER = m.CONCEPTS["push"]["outer"]
in_lid = lambda x, y: np.hypot(x - lid_at[0], y - lid_at[1]) < OUTER + 1.5  # excludes prime tower!
h3, s3 = g.packed(layers3, in_lid)
sup3 = sum(1 for zz in h3 for k in s3[zz][1] if k.startswith("Support"))
expect("lid has zero supports", sup3 == 0, f"{sup3}")

lid_top = m.CONCEPTS["push"]["inner_top"] + m.CONCEPTS["push"]["roof"]
lid_pt = lambda p: np.array([lid_at[0] + p[0], lid_at[1] - p[1], lid_top - p[2]])
lid_has = lambda p, r=0.4, dz=0.15: g.near(h3, s3, lid_pt(p), r, dz)

# Bore clear, bayonet seat open, WED central moon island printed!
expect("lid bore clear", all(not lid_has([0, 0, zz], 18.0) for zz in (40.0, 90.0, 140.0)))
expect("lid bayonet seat open", not lid_has([0, 0, lid_top - 2.5], 5.5))
zc_wed = v4.drawer_z_v4(3) + v4.DRAWER_H_V4 / 2
expect("WED totality floating moon center printed", bool(lid_has([OUTER - 0.5, 0.0, zc_wed], 1.2, 0.3)))
expect("WED totality left crescent open", not lid_has([OUTER - 1.5, -3.7, zc_wed], 0.35, 0.2))
expect("WED totality right crescent open", not lid_has([OUTER - 1.5, +3.7, zc_wed], 0.35, 0.2))

# Click recesses open
for cut in hcl.lid_cutters("side"):
    deepest = cut.vertices[np.argmax(np.hypot(cut.vertices[:, 0], cut.vertices[:, 1]))].copy()
    rr = np.hypot(deepest[0], deepest[1])
    deepest[:2] *= (rr - 0.4) / rr
    expect("lid side-click recess open", not lid_has(deepest, 0.25))

# Back V-groove seam check across all lid layers
by_layer = defaultdict(list)
for zz, kind, x, y in starts3:
    if kind != "Outer wall" or not in_lid(x, y):
        continue
    px, py = x - lid_at[0], -(y - lid_at[1])
    if np.hypot(px, py) > m.LOBE_R + m.LOBE_AMP + m.THREAD_GAP + 0.6:
        by_layer[zz].append((px, py))
wide_g, _ = m.SEAM_GROOVE
in_groove = lambda p: p[0] < 0 and abs(p[1]) < wide_g / 2 + 0.35
good_seam = [zz for zz, pts in by_layer.items() if any(in_groove(p) for p in pts)]
print(f"LID V5: top={h3[-1]} mm, supports={sup3}, WED floating center verified, seam in back groove on {len(good_seam)}/{len(by_layer)} layers")
expect("seam in back groove on >95% of layers", len(good_seam) > 0.95 * len(by_layer), f"{len(good_seam)}/{len(by_layer)}")

# Verify all 9 inlaid Purple letters ('ECLIPSE 14') — including BOTH strokes of '4' — print on the outer surface in Purple!
import trimesh
wm_tm = trimesh.load(v4.OUT / "CAD" / "lid-purple-wordmark.stl")
wm_comps = sorted(wm_tm.split(only_watertight=False), key=lambda x: np.arctan2(x.centroid[1], x.centroid[0]))
expect("wordmark STL has all 9 watertight letters", len(wm_comps) == 9 and all(cp.is_watertight for cp in wm_comps), f"count={len(wm_comps)}")

p3_purple_outer = []
cur_t, cur_z, px, py = -1, None, None, None
for raw in (folder / "plate_3.gcode").open(errors="replace"):
    ln = raw.strip()
    if ln.startswith("; Z_HEIGHT:"):
        cur_z = round(float(ln.split(":")[1]), 2)
    elif ln.startswith("M620 S"):
        mt = re.match(r"M620 S(\d+)", ln)
        if mt:
            cur_t = int(mt.group(1))
    else:
        mm = re.match(r"G([0-3]) (.*)", ln)
        if not mm:
            continue
        vv = {}
        for tok in mm.group(2).split(";")[0].split():
            try:
                vv[tok[0]] = float(tok[1:])
            except ValueError:
                pass
        nx, ny = vv.get("X", px), vv.get("Y", py)
        if cur_z is not None and px is not None and (nx, ny) != (px, py) and vv.get("E", 0) > 0 and cur_t == (v4.PURPLE_SLOT - 1):
            if 7.5 <= cur_z <= 14.5 and in_lid(nx, ny):
                mx_m, my_m = (px + nx) / 2 - lid_at[0], -((py + ny) / 2 - lid_at[1])
                if np.hypot(mx_m, my_m) > OUTER - 0.38:
                    p3_purple_outer.append((mx_m, my_m, lid_top - cur_z))
        px, py = nx, ny

p3_pts = np.array(p3_purple_outer)
for idx_l, ch_name in enumerate("ECLIPSE14"):
    bb = wm_comps[idx_l].bounds
    hit_l = ((p3_pts[:, 1] >= bb[0, 1] - 0.2) & (p3_pts[:, 1] <= bb[1, 1] + 0.2)
             & (p3_pts[:, 2] >= bb[0, 2] - 0.2) & (p3_pts[:, 2] <= bb[1, 2] + 0.2))
    expect(f"wordmark letter '{ch_name}' (#{idx_l+1}) has outer-wall Purple strokes", int(hit_l.sum()) >= 8, f"pts={int(hit_l.sum())}")

# Specifically check '4' mid-window (z_lid ~ 150.0 mm): must have BOTH diagonal stroke AND vertical stem on outer wall!
bb4 = wm_comps[8].bounds
z4_mid = bb4[0, 2] + 0.56 * (bb4[1, 2] - bb4[0, 2])
s4_mid = p3_pts[(p3_pts[:, 1] >= bb4[0, 1] - 0.2) & (p3_pts[:, 1] <= bb4[1, 1] + 0.2) & (np.abs(p3_pts[:, 2] - z4_mid) < 0.35)]
y4_split = (bb4[0, 1] + bb4[1, 1]) / 2.0
has_4_diag = np.any(s4_mid[:, 1] < y4_split)
has_4_stem = np.any(s4_mid[:, 1] > y4_split)
expect("letter '4' prints BOTH diagonal stroke and vertical stem in outer-wall Purple", bool(has_4_diag and has_4_stem),
       f"diag={has_4_diag}, stem={has_4_stem}")
print(f"WORDMARK V5: verified all 9 outer-wall Purple letters + both '4' strokes ({len(p3_pts)} outer-wall Purple segments)")

print("ALL V5 SLICE CHECKS PASSED!" if not problems else f"PROBLEMS FOUND ({len(problems)}): {problems}")
sys.exit(1 if problems else 0)
