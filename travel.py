"""Eclipse 14 Travel V1. One-day test case and seven-day travel organizer, in mm."""
import argparse
import json
import shutil
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh as tm

import eclipse as e
import helix_click as hc
import model as m
import print_setup as p

OUT = e.OUT / "travel"
PITCH, GAP = 17.4, 0.30
HEIGHT = PITCH - m.SHELF - 2*GAP
FOOT, CAP, ROOF = 8.0, 4.0, 2.8
R = 29.8
KEYS = (45, 225)
SNAP = (HEIGHT-4.1, HEIGHT-1.1)
SPRING = 1.25
TIP = 18.45
WEB = 15.05
TOP = 17.5
ROOT_X = -14.4


def prism(points, lo, hi):
    return cq.Workplane("XY").workplane(offset=lo).polyline(points).close().extrude(hi-lo).val()


def drawer(label, premium=False):
    """Separate the integral click spring from the wells with a continuous wall."""
    height = e.DRAWER_H_V4 if premium else HEIGHT
    snap = m.SNAP_Z if premium else SNAP
    body = m.double_d(m.DRAWER_R, TOP, 0, height)
    cavity = m.double_d(m.DRAWER_R-m.WALL, TOP-m.WALL, m.FLOOR, height+1)
    reserve = m.box(-30.0, 5.5, WEB-m.WALL, 19, 0, height+2)
    divider = m.box(-0.65, 0.65, -20, 20, 0, height+2)
    wells = cavity.cut(reserve, divider)
    # Round inside corners and the transition to the floor for easier cleaning.
    wells = (cq.Workplane(obj=wells).edges("|Z").fillet(1.15)
             .faces("<Z").edges().fillet(1.0).val())
    space = m.box(ROOT_X, 3.60, WEB, TOP-SPRING, -1, height+1)
    root = m.cyl((TOP-SPRING-WEB)/2, -1, height+1, ROOT_X, (WEB+TOP-SPRING)/2)
    gap = space.fuse(root, m.box(2.25, 3.60, WEB, 20, -1, height+1))
    nose = prism([(-2.12,17.35),(-0.34,TIP),(0.34,TIP),(2.12,17.35)],0,height)
    # The paired stop and snap still run in separate lanes on the other column.
    flat = -TOP
    def ramp(z, reach):
        return (cq.Workplane("YZ").workplane(offset=-30)
                .polyline([(flat+0.2,z-0.2),(flat-reach-0.2,z-0.2),(flat-reach-0.2,z+reach+0.2)])
                .close().extrude(60).val())
    lug = m.box(m.STOP_X, m.STOP_X+m.LUG_LEN, flat-m.LUG_REACH, flat+0.1, *m.LUG_LOW)
    lug = lug.cut(ramp(m.LUG_LOW[0], m.LUG_REACH))
    outline = m.snap_profile(m.SNAP_H)
    bump = prism([(outline[0][0], flat+0.1)] + [(x,flat-d) for x,d in outline]
                 + [(outline[-1][0],flat+0.1)], *snap).cut(ramp(snap[0],m.SNAP_H))
    # Day has one raised rib and night has two. Stay inside the helical bore.
    rails = []
    icons = []
    for angle, marks, icon in [(0,[0],m.sun_icon()), (180,[-1.55,1.55],m.moon_icon())]:
        icons += m.engraved(icon,m.DRAWER_R,(height/2 if premium else 7),angle,0.45)
        if label:
            icons += e.wrapped_text_kerned(label,3.50,m.DRAWER_R,height-2.5,angle,0.45)
        for y in marks:
            rail = m.box(24.6,25.38,y-0.65,y+0.65,0,2.65)
            rails.append(m.turned(rail,angle))
    part = body.cut(wells,gap,*icons).fuse(lug,bump,nose,*rails)
    if premium:
        # The larger PLA drawer gets a shorter spring section to reduce force.
        # Open the relief to the top so no bridge forms above the flexure.
        part = part.cut(m.box(ROOT_X+0.25,3,WEB+0.1,20,11.0,height+1))
    return part.clean()


def tracks(lo, hi, angle=0):
    return [m.turned(m.box(28.60,33,-2.35,2.35,lo,hi),a+angle) for a in KEYS]


def foot(premium=False):
    depth = e.FOOT_EXT if premium else FOOT
    blank = (cq.Workplane("XY").workplane(offset=-depth).circle(R).extrude(depth)
             .edges("<Z").chamfer(0.65).edges(">Z").chamfer(0.35).val())
    # Axial scallops leave continuous plastic beneath the grip.
    flutes = [m.turned(m.cyl(1.65,-depth-1,1,R+0.95,0),a)
              for a in range(0,360,10) if premium or all(abs(a-b)>6 for b in KEYS)]
    if premium:
        return blank.cut(*flutes)
    return blank.cut(*flutes,*tracks(-depth-1,1))


def frame(n, premium=False):
    pitch, cap_height, gap, snap = (m.PITCH, m.TOP_CAP, e.GAP_Z_V4, m.SNAP_Z) if premium else (PITCH,CAP,GAP,SNAP)
    body = n*pitch+m.SHELF
    top = body+cap_height
    columns = m.lobed(-0.6,top-1,m.LOBE_R).cut(m.box(-50,50,-m.FACE_Y,m.FACE_Y,-1,body+1))
    shelves = [m.double_d(m.FRAME_R,m.FACE_Y+1,i*pitch,i*pitch+m.SHELF) for i in range(n+1)]
    cap = (cq.Workplane("XY").workplane(offset=body).circle(m.FRAME_R)
           .extrude(cap_height).edges(">Z").chamfer(0.8).val())
    key = m.helix_sector(body,top-1,m.KEY_PHASE,m.KEY_HALF,m.FRAME_R-0.6,m.LOBE_R+m.LOBE_AMP)
    f = foot(premium).fuse(columns,*shelves,cap,key).clean()
    arrow = prism([(19.6,-1.6),(19.6,1.6),(23.4,0)],top-0.5,top+1)
    cuts = [m.turned(arrow,m.KEY_PHASE+m.HELIX_TURN*(top-1))]
    for i in range(n):
        floor = i*pitch+m.SHELF
        dz = floor+gap
        ceiling = (i+1)*pitch
        cuts.extend([m.box(-m.STOP_X,30,-m.FACE_Y-m.GROOVE_DEPTH,-m.FACE_Y+0.1,
                           dz+m.LUG_LOW[0]-0.65,dz+m.LUG_LOW[1]+0.65),
                     *m.snap_channel(dz+snap[0]-0.65,ceiling-0.2),
                     prism([(-2.35,17.65),(-0.57,18.70),(0.57,18.70),(2.35,17.65)],
                           floor-0.05,ceiling+0.05)])
    return f.cut(*cuts).clean()


def lid(n):
    rim = hc.Z_RIM
    ceiling = n*PITCH+m.SHELF+CAP+0.8
    top = ceiling+ROOF
    shell = (cq.Workplane("XY").workplane(offset=rim).circle(R).extrude(top-rim)
             .edges(">Z").chamfer(2.0).val())
    # A closed wall behind the eclipse sequence keeps grit off the drawer faces.
    cuts = [m.lobed(rim-1,ceiling,m.LOBE_R+m.THREAD_GAP),
            m.helix_sector(rim-1,ceiling,m.KEY_PHASE,m.KEY_HALF+m.KEY_SLACK,
                           m.LOBE_R-m.LOBE_AMP-0.3,m.LOBE_R+m.LOBE_AMP+m.THREAD_GAP+0.15),
            *tracks(-1,7.8,m.HELIX_TURN*rim)]
    belt = m.shell_band(R-0.80,R+2,0,top+1)
    for i in range(n):
        z = m.SHELF+GAP+i*PITCH+HEIGHT/2
        for cut in e.eclipse_window_b_rep(n-1-i if n==7 else 3,R,z):
            cuts.append(cut.intersect(belt))
    # Fine recessed orbit and corona on the flat crown. All lines are short bridges.
    for radius in (10.2,22.8):
        cuts.append(m.shell_band(radius-1.2,radius,top-0.40,top+1))
    for a in range(0,360,15):
        end = 19.7 if a%90==0 else 16.9 if a%30==0 else 14.4
        cuts.append(m.turned(m.box(12.4,end,-0.55,0.55,top-0.4,top+1),a))
    wide,deep = m.SEAM_GROOVE
    cuts.append(prism([(-R-deep,-wide),(-R-deep,wide),(-R+deep,0)],-1,top+1))
    cuts += m.engraved([[(-1.6,5.4),(1.6,5.4),(0,1.8)]],R,rim,m.KEY_PHASE+m.HELIX_TURN*rim)
    cuts += e.wrapped_text_kerned("ECLIPSE 14" if n==7 else "ECLIPSE",4.5,R,ceiling-3.25,0,0.55)
    return shell.cut(*cuts).clean()


def boot():
    """Separate flat-printed flexible bumper, two internal anti-rotation ribs."""
    base = -FOOT-1.40
    ring = m.shell_band(29.48,31.25,base,6.4)
    lip = m.shell_band(26.4,30.5,base,-FOOT)
    rails = [m.turned(m.box(28.65,30,-1.75,1.75,-FOOT-0.25,6.4),a) for a in KEYS]
    ridges = [m.turned(m.cyl(0.92,base,6.4,30.89,0),a) for a in range(0,360,10)]
    return ring.fuse(lip,*rails,*ridges).clean()


def overlap(a, b):
    s = tm.boolean.intersection([a,b],engine="manifold")
    return 0.0 if s.is_empty else float(s.volume)


def fit(f, shell, d, bumper, n):
    def twist(lift):
        turn = tm.transformations.rotation_matrix(np.radians(lift*m.HELIX_TURN),[0,0,1])
        return shell.copy().apply_transform(turn).apply_translation([0,0,lift])
    closed = twist(-hc.Z_RIM)
    assert overlap(f,closed) < 0.01
    # The elastic boot grows about 1.1% on installation. A nominal seated
    # envelope isolates key engagement from the intended radial compression.
    seated = bumper.copy()
    seated.vertices[:,:2] *= (R+0.025)/29.48
    assert overlap(seated,closed)+overlap(seated,f) < 0.01
    assert overlap(seated,twist(1.4)) > 2
    # Exercise both stops, allowing only the nose to flex inside its dry slot.
    mid = d.copy().apply_translation([0,0,m.SHELF+GAP])
    assert overlap(f,mid) < 0.01
    for side in [-1,1]:
        for x in [3,12,17.8]:
            moved = mid.copy().apply_translation([side*x,0,0])
            contact = tm.boolean.intersection([f,moved],engine="manifold")
            assert contact.volume > 1 and contact.bounds[0,1] > m.FACE_Y-0.01
        past = mid.copy().apply_translation([side*18.5,0,0])
        assert tm.boolean.intersection([f,past],engine="manifold").bounds[0,1] < -17
        # The sleeve blocks either drawer end well before the well opens.
        assert overlap(closed,mid.copy().apply_translation([side*3,0,0])) > 1
    for i in range(n):
        assert overlap(closed,mid.copy().apply_translation([0,0,i*PITCH])) < 0.01
    # The measured click pads deliberately interfere during the first 3 mm.
    for lift in (4, n*PITCH/2, n*PITCH):
        assert overlap(f,twist(lift)) < 0.01
    strain = 1.5*SPRING*(TIP-m.FACE_Y)/ROOT_X**2
    print(f"Seated clearance and stops passed. Nominal spring bend {TIP-m.FACE_Y:.2f} mm, beam strain {strain:.2%}")


def print_frame(f, n, premium=False):
    depth, pitch = (e.FOOT_EXT, m.PITCH) if premium else (FOOT, PITCH)
    mesh = f.copy()
    mesh.vertices = mesh.vertices @ p.TILT
    lo,hi = mesh.bounds
    shift = np.r_[((lo+hi)/2)[:2],lo[2]+p.BED_SEAT]
    mesh.vertices -= shift
    mesh = mesh.slice_plane([0,0,0],[0,0,1],cap=True)
    assert mesh.is_volume and mesh.body_count == 1
    x,y,z = ((mesh.triangles_center+shift)@p.TILT.T).T
    normal = mesh.face_normals @ p.TILT.T
    bottom = (normal[:,2]<-0.99) & (abs(z+depth)<0.05)
    high = (abs(x)>7)&(abs(x)<13)&(y<-21)&(z>n*pitch-2)&(mesh.face_normals[:,2]<-0.4)
    protect = (z>0)&(abs(y)<20.3)&(np.hypot(x,y)<25.6)
    return mesh,shift,np.flatnonzero(bottom|high),np.flatnonzero(protect)


def package(name, objects, plates, scratch, flex=False):
    folder = OUT/name
    project = folder/f"Eclipse14-Travel-V1-{name}-X1C.3mf"
    if not p.TEMPLATE.is_file():
        if scratch:
            raise FileNotFoundError("Supply an X1C template via ECLIPSE_TEMPLATE")
        return
    tmp = folder/"preset.tmp.3mf"
    shutil.copyfile(p.TEMPLATE,tmp)
    try:
        stock = "Generic TPU" if flex else "Bambu PETG HF @BBL X1C"
        for slot,colour in enumerate(["#1C1C1C"] if flex else ["#FF6845","#116F77"],1):
            p.use_filament_preset(tmp,slot,stock,colour,{"filament_max_volumetric_speed":"2.8" if flex else "10"})
        p.set_process(tmp,{**p.PROCESS,**p.BASELINE_SUPPORT,"enable_support":"0",
                           "brim_type":"no_brim","enable_prime_tower":"0",
                           **p.finish(flex)})
        e.write_multi_3mf(tmp,project,objects,"Eclipse 14 Travel V1 | "+name,
                          "Travel prototype. Test dry fit with inert contents.",plates)
    finally:
        tmp.unlink(missing_ok=True)
    if scratch:
        result = p.slice_check(project,scratch/name)
        assert len(result["sliced_plates"]) == len(plates)
        for plate in result["sliced_plates"]:
            print(name, round(plate["total_predication"]), plate["filaments"],plate.get("warning_message"))


def build(n, scratch=None, with_boot=True):
    name = "Day" if n==1 else "Week"
    folder = OUT/name
    folder.mkdir(parents=True,exist_ok=True)
    def part(label, solid, dest=folder):
        mesh = e.clean_mesh(label,solid)
        assert mesh.is_volume and mesh.body_count == 1
        cq.exporters.export(solid,str(dest/(label+".step")))
        return mesh
    f = hc.with_pads(part("frame",frame(n)),"side")
    cover = hc.cut_lid(part("cover",lid(n)),"side")
    drawers = [part("drawer-"+(day or "one"),drawer(day)) for day in (m.WEEKDAYS if n==7 else [""])]
    elastic = boot()
    bumper = e.clean_mesh("boot",elastic)
    fit(f,cover,drawers[0],bumper,n)
    tilted,shift,want,block = print_frame(f,n)
    # STEP is pre-click. These meshes retain the final click features.
    for tag,mesh in (("frame",f),("cover",cover)):
        mesh.export(folder/(tag+".stl"))
    (folder/"shift.json").write_text(json.dumps(shift.tolist()))
    one = n==1
    plates = {1:"One day fit test"} if one else {1:"Frame",2:"Sun through Sat",3:"Closed cover"}
    drawer_slot = 2 if one else 1
    # Automatic trees cross the week drawer openings. Limit the tall frame
    # to the painted foot and crown. Keep the sliced short-frame settings.
    settings = e.FRAME_SETTINGS if one else {**e.FRAME_SETTINGS, "support_type":"tree(manual)"}
    objects = [
        e.PlateObject("Frame",1,2,np.eye(3),[e.SubPart("Frame",tilted,2,want,block)],settings),
        e.PlateObject("Cover",1 if one else 3,2,e.FLIP,
                      [e.SubPart("Cover",cover,2,None,None,e.seam_paint_lid(cover))],None)]
    for i,mesh in enumerate(drawers):
        desc = "Drawer" if one else m.WEEKDAYS[i]
        objects.append(e.PlateObject(desc,1 if one else 2,drawer_slot,np.eye(3),
                                    [e.SubPart(desc,mesh,drawer_slot)],None))
    package(name,objects,plates,scratch)
    if with_boot:
        flex = OUT/"Boot"
        flex.mkdir(exist_ok=True)
        cq.exporters.export(elastic,str(flex/"boot.step"))
        package("Boot",[e.PlateObject("Locking boot",1,1,np.eye(3),
                [e.SubPart("Locking boot",bumper,1)],None)],{1:"Generic TPU external spool"},scratch,True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slice",type=Path,help="New directory for local slice output")
    parser.add_argument("--days",type=int,choices=(1,7))
    args = parser.parse_args()
    scratch = args.slice.resolve() if args.slice else None
    for count in ([args.days] if args.days else [1,7]):
        build(count,scratch,count==1 or args.days==7)
