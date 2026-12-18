"""Eclipse 14. All dimensions in mm. Day faces +X, spine +Y, top of foot Z=0."""
from functools import lru_cache
from math import cos, degrees, radians, sin, sqrt, tan

import cadquery as cq
import numpy as np

LEVELS = 7
PITCH = 21.0            # floor to floor
SHELF = 1.6
GAP_Z = 0.5             # drawer clearance above and below
SIDE_GAP = 0.3
DRAWER_R = 25.0         # drawer ends are arcs of this circle
DRAWER_W = 35.0         # across the two flat sides
WALL, FLOOR, DIVIDER = 1.2, 1.2, 1.2
FRAME_R = 25.4
TOP_CAP = 5.0           # 4.5 until 2026-11-25; the cap now holds its magnet in a closed slot (CAP_SKIN below)
HELIX_TURN = 3.2967     # degrees per mm, the seven-start lead measured on the printed cover
LOBE_R, LOBE_AMP = FRAME_R + 0.9, 0.7
THREAD_GAP = 0.35
CAP_SKIN = 0.7          # plastic over and under the cap magnet's slot
COVER_SKIN = 0.6        # plastic under the cover magnet, toward the frame
LID_CAP_R, LID_CAP_T = 8.0, 1.2
MAGNET_SINK = 1.0
CAP_FLOAT = 0.10                        # magnet's underside above the seat's floor
CAP_CUP_IN, CAP_CUP_OUT = 5.0, 5.8     # the magnet's cup: bore (crush ribs inside, as the old pocket), outside
ENGRAVE = 0.4           # depth of every engraved mark, letter and icon
# Key: one of the frame's seven troughs is filled in at the cap, and the lid's ridge that would ride in that
# trough is left out for its whole length. Any other way round, a ridge of the lid lands on the filled trough.
KEY_TROUGH = 6
KEY_PHASE = (KEY_TROUGH + 0.5) * 360 / 7      # angle of that trough at z = 0; it turns HELIX_TURN degrees per mm
KEY_HALF = 22.0                               # degrees either side of the trough's middle that are filled
# The lid's keyway is this much wider each side than the key (it was 2). Seated, the lid can turn about 4.1
# degrees either way on its lobes, and the click needs that room to ride over its bumps; a 2 degree margin let
# the key stop it first.
KEY_SLACK = 4.5
ECLIPSE_R = 4.4
ECLIPSE = (None, -1.25, -0.55, "total", 0.55, 1.25, None)
ECLIPSE_RING, ECLIPSE_TIE = 1.3, 1.3          # width of the ring of light at totality; width of the ties that hold its middle
SEAM_GROOVE = (1.2, 0.8)                      # the groove down the back of the lid: width at the surface, depth
DAY_TEXT = 3.6                                # height of the day names on the drawer ends
MAGNET_D, MAGNET_T = 9.6, 3.175
POCKET_R, POCKET_DEPTH = 5.0, 3.4
SLOT_RIB = 0.20
POKE_R = 1.5           # push-out hole behind every magnet, so magnets can be recovered
RIB_R = 0.75            # rib radius: 1.5 mm wide, so a 0.42 mm line traces it instead of smearing it
DRAWER_H = PITCH - SHELF - 2 * GAP_Z
BODY_TOP = LEVELS * PITCH + SHELF
CAP_TOP = BODY_TOP + TOP_CAP
FACE_Y = DRAWER_W / 2 + SIDE_GAP          # inner face of each column
# Shelves end straight across the drawer's path where the columns end.
SHELF_EDGE = sqrt(FRAME_R ** 2 - FACE_Y ** 2) - 0.4
# An open drawer stops with its divider at that edge, the closed well 0.5 mm under the shelf.
# (24 mm on the first print, 2026-11-24, left a 5.9 mm strip of the closed well showing.)
TRAVEL = SHELF_EDGE + DIVIDER / 2 - 0.5

# Drawer details, in drawer coordinates (floor of the drawer at Z = 0).
BLOCK = (-5.8, 5.8, 12.55)                # x0, x1, inner y of the magnet block on the +Y wall
SLOT = (-4.9, 4.9, 13.35, 16.7, 4.3)      # x0, x1, y0, y1, floor of the magnet slot
MAGNET_Z = SLOT[4] + MAGNET_D / 2         # centre of the drawer magnet
LUG_LOW = (3.5, 6.5)                      # height band of the night-side lug on the drawer
LUG_REACH = 2.0                           # past the drawer's flat side
GROOVE_DEPTH = 2.2                        # into the -Y column
STOP_X = TRAVEL / 2                       # the lug's stop face (its night-side end), drawer coordinates
LUG_LEN = 3.0                             # lug length along the drawer
SNAP_H = 1.14
SNAP_TEST = (0.94, 1.14)                  # the two heights on the drawers of fit test 4 (mechanics.py snap)
SNAP_Z = (14.8, 17.8)                     # height band of the bump: 0.6 mm short of the rim, so a lifted drawer clears
SNAP_X = -9.0                             # foot of the bump's stop face: its land sits mid-span of the night well's wall
SNAP_LAND = 0.8                           # flat tops of the bump and of the lip
SNAP_IN, SNAP_OUT = 30.0, 55.0            # face angles from the slide: lead-in going in, stop face coming out
SNAP_CHANNEL = 1.6                        # depth of the channel the bump runs in, into the -Y column
CONCEPTS = {
    "push": dict(bore=LOBE_R + LOBE_AMP + THREAD_GAP, outer=29.8, foot=8.0, neck=0.0,
                 inner_top=CAP_TOP + 0.8, roof=COVER_SKIN + CAP_FLOAT + POCKET_DEPTH + MAGNET_SINK + LID_CAP_T),   # 6.3
}
WEEKDAYS = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]


def cyl(r, z0, z1, x=0.0, y=0.0):
    return cq.Solid.makeCylinder(r, z1 - z0, cq.Vector(x, y, z0))


def cyl_x(r, x0, x1, y, z):
    return cq.Solid.makeCylinder(r, x1 - x0, cq.Vector(x0, y, z), cq.Vector(1, 0, 0))


def cyl_y(r, y0, y1, x, z):
    return cq.Solid.makeCylinder(r, y1 - y0, cq.Vector(x, y0, z), cq.Vector(0, 1, 0))


def box(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0))


def turned(shape, degrees):
    return shape.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), degrees)


def double_d(radius, half_width, z0, z1):
    """A disc with two flat sides: the drawer outline seen from above."""
    return cyl(radius, z0, z1).intersect(box(-radius - 1, radius + 1, -half_width, half_width, z0, z1))


def sector(r0, r1, a0, a1, z0, z1):
    """Part of a ring between two angles in degrees (span under 180)."""
    wedge = (cq.Workplane("XY").workplane(offset=z0)
             .polyline([(0, 0), (80 * cos(radians(a0)), 80 * sin(radians(a0))),
                        (80 * cos(radians((a0 + a1) / 2)), 80 * sin(radians((a0 + a1) / 2))),
                        (80 * cos(radians(a1)), 80 * sin(radians(a1)))]).close().extrude(z1 - z0).val())
    return cyl(r1, z0, z1).cut(cyl(r0, z0 - 1, z1 + 1)).intersect(wedge)


def drawer_z(i):
    return i * PITCH + SHELF + GAP_Z


def day_of(level):
    """Which day's drawer sits at a level: SUN at the top, down to SAT at the bottom."""
    return WEEKDAYS[LEVELS - 1 - level]


def helix_sector(z0, z1, phase, half, r0, r1):
    """Part of a ring that turns with the screw: at height z it is centred on angle phase + HELIX_TURN * z and
    reaches `half` degrees either side, from radius r0 to r1."""
    mid = phase + HELIX_TURN * z0
    arc = np.linspace(mid - half, mid + half, 13)
    pts = [cq.Vector(r1 * cos(radians(a)), r1 * sin(radians(a)), z0) for a in arc]
    pts += [cq.Vector(r0 * cos(radians(a)), r0 * sin(radians(a)), z0) for a in arc[::-1]]
    wire = cq.Wire.makePolygon(pts + [pts[0]])
    return cq.Solid.extrudeLinearWithRotation(
        wire, [], cq.Vector(0, 0, z0), cq.Vector(0, 0, z1 - z0), (z1 - z0) * HELIX_TURN)


def shell_band(r0, r1, z0, z1):
    """A ring of wall between two radii and two heights; cutting a shape down to it leaves an even depth."""
    return cyl(r1, z0, z1).cut(cyl(r0, z0 - 1, z1 + 1))


def prism_x(points, x0, x1, zc=0.0):
    """A flat outline given as (y, z) points round height zc, pushed along x from x0 to x1."""
    return (cq.Workplane("YZ").workplane(offset=x0).polyline([(y, zc + z) for y, z in points]).close()
            .extrude(x1 - x0).val())


def outlines(shape, opening=0.0):
    """Point lists for a shapely shape, with outward corners rounded to `opening` (a spike that thin is gone)."""
    if opening:
        shape = shape.buffer(-opening, 16).buffer(opening, 16)
    return [list(p.exterior.coords)[:-1] for p in getattr(shape, "geoms", [shape]) if p.area > 0.05]


def engraved(points_lists, radius, zc, turn=0.0, depth=ENGRAVE):
    """Cutters that engrave flat outlines `depth` deep into a round wall of that radius, facing +x and then
    turned `turn` degrees round the axis."""
    reach = max(abs(z) for pts in points_lists for _, z in pts) + 1.0
    band = shell_band(radius - depth, radius + 3, zc - reach, zc + reach)
    return [turned(prism_x(pts, radius - 6, radius + 4, zc).intersect(band), turn) for pts in points_lists]


def sun_icon():
    """A small sun: a disc with eight rays."""
    from shapely.geometry import LineString, Point
    parts = [Point(0, 0).buffer(1.9, 16)]
    for k in range(8):
        a = radians(22.5 + 45 * k)
        parts.append(LineString([(2.75 * cos(a), 2.75 * sin(a)), (3.45 * cos(a), 3.45 * sin(a))]).buffer(0.45, 8))
    return [pts for part in parts for pts in outlines(part)]


def moon_icon():
    """A crescent moon with rounded horns."""
    from shapely.geometry import Point
    return outlines(Point(0, 0).buffer(3.6, 16).difference(Point(1.9, 0.6).buffer(3.2, 16)), 0.3)


def lobed(z0, z1, r0, amp=LOBE_AMP):
    """Seven-lobed twisted skin. Lobes sit at angle HELIX_TURN * z whatever z0 is, so a part
    cut with this and a part built from it stay matched under a screw motion."""
    pts = []
    for angle in np.linspace(0, 360, 112, endpoint=False):
        a = radians(angle)
        r = r0 + amp * cos(radians(7 * (angle - HELIX_TURN * z0)))
        pts.append(cq.Vector(r * cos(a), r * sin(a), z0))
    wire = cq.Wire.assembleEdges([cq.Edge.makeSpline(pts, periodic=True)])
    return cq.Solid.extrudeLinearWithRotation(
        wire, [], cq.Vector(0, 0, z0), cq.Vector(0, 0, z1 - z0), (z1 - z0) * HELIX_TURN)

def snap_profile(height):
    """Plan outline of the snap bump, as (x along the drawer, mm proud of its flat side): the stop face on the
    day side, a flat top, then the lead-in falling away toward the moon end."""
    top = SNAP_X - height / tan(radians(SNAP_OUT))
    return [(SNAP_X, 0.0), (top, height), (top - SNAP_LAND, height),
            (top - SNAP_LAND - height / tan(radians(SNAP_IN)), 0.0)]


def lip_x():
    """Where the column's lip sits, frame x: (foot of its stop face on the channel floor, top of the stop
    face, top of the lead-in, foot of the lead-in). Set so that a drawer centred between the columns stops
    exactly TRAVEL out; hard against either column it stops 0.21 mm sooner or later."""
    top = SNAP_X + TRAVEL - SIDE_GAP / tan(radians(SNAP_OUT))
    return (top - SNAP_CHANNEL / tan(radians(SNAP_OUT)), top, top + SNAP_LAND,
            top + SNAP_LAND + SNAP_CHANNEL / tan(radians(SNAP_IN)))


def snap_channel(z0, z1):
    """Cutter for the channel the snap bump runs in, in the -Y column between heights z0 and z1. It is open at
    both ends of the column and interrupted by the lip: lead-in on the day side, stop face on the night side."""
    foot, top, land, lead = lip_x()
    face, floor = -FACE_Y, -FACE_Y - SNAP_CHANNEL
    run = [(-30, face + 0.1), (-30, floor), (foot, floor), (top, face), (top, face + 0.1)]      # where the bump lives
    entry = [(land, face + 0.1), (land, face), (lead, floor), (30, floor), (30, face + 0.1)]    # the way in
    return [cq.Workplane("XY").workplane(offset=z0).polyline(p).close().extrude(z1 - z0).val() for p in (run, entry)]

