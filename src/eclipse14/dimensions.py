"""Every size the parts share, in millimetres.

Axes, for the assembled tower: Z runs up the tower and is 0 on top of the foot. Drawers slide along X. Their day end
faces +X and their night end faces -X. The two columns stand at +Y and -Y.
"""

from math import cos, radians, tan

DAYS = ("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT")  # top drawer to bottom drawer

# ---- Tower
LEVELS = len(DAYS)
PITCH = 22.6  # shelf to shelf
SHELF = 1.6
DRAWER_GAP = 0.25  # above and below a drawer
SIDE_GAP = 0.25  # between a drawer and each column
DRAWER_HALF_WIDTH = 17.5
COLUMN_FACE = DRAWER_HALF_WIDTH + SIDE_GAP
DRAWER_HEIGHT = PITCH - SHELF - 2 * DRAWER_GAP

# The shelves end in facets so the tower can print lying on its night side. Each facet climbs away from the bed at
# about 40 degrees, which needs no support, and the corners stay inside the cover's bore.
SHELF_END = 23.2  # half length of a shelf
SHELF_END_HALF_WIDTH = 10.8  # half width of its flat end
COLUMN_END = 14.5  # half length of a column along the slide
FACET_FOOT = 20.9  # where a facet meets the end of a column: inside the ridges, so that edge prints straight
SHELF_EDGE_CHAMFER = 0.2  # takes up the squashed first layer on the bed side

# ---- Drawers
WALL = 1.2
FLOOR = 1.2
DIVIDER = 1.2
INSET = 0.25  # drawer ends sit this far behind the shelf ends
TRAVEL = 18.5  # centre to either stop
SCOOP = 2.5  # radius from floor to wall, so pills roll up to a fingertip
CORNER = 1.2  # inside corner radius of a well

# ---- Springs. One arm on each side, turned half a turn from each other, so their pushes cancel and the drawer never
# rubs on a column. Their noses run in tracks in the columns and do everything: pull the drawer home, let it glide,
# hold it open, stop it at both ends, and let it click in from either side. detent.py draws the tracks.
NOSE_OFFSET = 7.5  # nose from the drawer's middle, toward the day end on the +Y side
ARM_ROOT = -15.0  # where the +Y arm joins the drawer
ARM_THICK = 1.26  # three printed lines
ARM_HEIGHT = 8.0  # sets the click force in proportion, with no change in strain
TALLEST_ARM = 10.0  # every frame takes arms up to this, so softer or firmer drawers need no new frame
ARM_RECESS = 0.15  # arm's outside face behind the drawer's side
ARM_GAP = 2.7  # room for the arm to bend, with some to spare for a drawer that prints fat or is pushed aside
NOSE_RADIUS = 1.0
CREST_BEND = 1.8  # how far the arm bends at the crest between home and free travel
HOME_BEND = 0.3  # bend left at home, so a closed drawer cannot rattle
OPEN_BEND = 0.8  # bend at the small rib that holds an open drawer open
REST_BEND = 0.15  # bend left when fully open, so an open drawer cannot rattle either
NOSE_FREE = COLUMN_FACE + CREST_BEND  # nose tip with the arm unbent, from the centreline
NOSE_HOME = NOSE_FREE - HOME_BEND
LANE = NOSE_FREE + 0.15  # depth of the free part of the track
HOME_SLOPE = 40.0  # degrees: steep enough to beat friction and pull the drawer home
CLOSING_SLOPE = 14.0  # degrees: long, easy climb when pushing a drawer shut

# ---- Screw: the seven ridges the cover glides down
RIDGES = 7
TURN = 3.2967  # degrees per mm of height
RIDGE_RADIUS, RIDGE_HEIGHT = 26.3, 0.7  # mean radius and half height of the ridges
SCREW_GAP = 0.35  # cover's bore off the ridges
KEY_TROUGH = 6  # this trough is filled at the top, so the cover starts one way only
KEY_ANGLE = (KEY_TROUGH + 0.5) * 360 / RIDGES
KEY_HALF, KEY_SLACK = 22.0, 4.5  # degrees either side: the key, and the extra width of its way in the cover

# ---- Foot, cap, cover
OUTER_RADIUS = 29.8
FOOT_HEIGHT = 12.5
FOOT_TENON = 9.5  # part of the frame that sits in the foot
CAP_TENON = 4.0
CAP_SKIN = 1.2
BODY_TOP = LEVELS * PITCH + SHELF
CAP_TOP = BODY_TOP + CAP_TENON + 0.2 + CAP_SKIN
JOINT_GAP = 0.15
CRUSH = 0.06  # how far each thin rib in a socket is squashed on assembly; more could stop a part halfway on
COVER_LIFT = 0.2  # the cover is drawn this far up its screw from fully closed
CROWN_THICK = 2.4
CROWN_SEAT = 4.0


def body_top(levels):
    return levels * PITCH + SHELF


def drawer_floor(level):
    """Height of the underside of the drawer at a level, counted from the bottom."""
    return level * PITCH + SHELF + DRAWER_GAP


def day_at(level, levels=LEVELS):
    return DAYS[levels - 1 - level]


def nose_valley():
    """Depth of the home notch's corner: the round nose stops short of a sharp corner by this geometry."""
    return NOSE_HOME + NOSE_RADIUS * (1 / cos(radians(HOME_SLOPE)) - 1)


def slope(degrees):
    return tan(radians(degrees))
