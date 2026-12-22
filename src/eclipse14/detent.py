"""The drawer's feel: a notch it falls home into, a free glide, and a soft click that holds it open.

A round nose on a bending arm rides a track in the column. The track's outline is drawn here and the same outline is
used to work out the force along the slide, so the feel can be tuned on paper before anything is printed.
"""

from dataclasses import dataclass
from math import cos, radians, sin

import numpy as np

from . import dimensions as d

CREST_FLAT = 0.6  # flat top between the home notch and the slopes that lead away from it
RIB_FLAT = 0.4
RIB_NEAR_SLOPE, RIB_FAR_SLOPE = 25.0, 35.0
STOP_WALL = 0.6  # thickness of the wall that stops the nose, at the column's face
STOP_PLAY = 0.15  # room for the rounded corner where the nose meets its arm

PLA_STIFFNESS = 2800.0  # N/mm2, along the printed lines; typical for PLA, not measured on any one spool
NOSE_STIFFENS = 3.1  # the nose's foot shortens the part of the arm that bends (from check_stiffness.py)


def open_at():
    """Where the +Y nose rests when the drawer is fully open to the night side."""
    return d.NOSE_OFFSET - d.TRAVEL


def stop_wall():
    """Face of the wall that ends the nose's run."""
    return open_at() - d.NOSE_RADIUS - STOP_PLAY


def track():
    """The +Y column's inner outline at the height of an arm, as (x, depth from the centreline), from the night end to
    the day end. The -Y column is the same turned half a turn."""
    face, lane, home, end = d.COLUMN_FACE, d.LANE, d.NOSE_OFFSET, d.COLUMN_END
    notch = (d.nose_valley() - face) / d.slope(d.HOME_SLOPE)
    crest = notch + CREST_FLAT
    ramp = (lane - face) / d.slope(d.CLOSING_SLOPE)
    rib_top = d.NOSE_FREE - d.OPEN_BEND
    # The rib's far side leans on the round nose of a fully open drawer and presses it lightly against the stop.
    lean = radians(RIB_FAR_SLOPE)
    touch = (open_at() + d.NOSE_RADIUS * sin(lean), d.NOSE_FREE - d.NOSE_RADIUS - d.REST_BEND + d.NOSE_RADIUS * cos(lean))
    rib_far = touch[0] + (touch[1] - rib_top) / d.slope(RIB_FAR_SLOPE)
    rib_lane = touch[0] - (lane - touch[1]) / d.slope(RIB_FAR_SLOPE)
    wall = stop_wall()
    return [
        (-end, face + end + wall - STOP_WALL),
        (wall - STOP_WALL, face),
        (wall, face),
        (wall, lane),
        (max(rib_lane, wall), lane),
        (rib_far, rib_top),
        (rib_far + RIB_FLAT, rib_top),
        (rib_far + RIB_FLAT + (lane - rib_top) / d.slope(RIB_NEAR_SLOPE), lane),
        (home - crest - ramp, lane),
        (home - crest, face),
        (home - notch, face),
        (home, d.nose_valley()),
        (home + notch, face),
        (home + crest, face),
        (end, d.NOSE_FREE),
    ]


def column_ends():
    """The +Y column's inner outline above and below the track: plain, with the same sloped ends."""
    points = track()
    return [points[0], points[1], points[-2], points[-1]]


@dataclass
class Feel:
    """Along the slide, for a drawer moved from home to fully open. Both sides feel the same."""

    travel: np.ndarray  # mm from home
    bend: np.ndarray  # mm, one arm
    to_open: np.ndarray  # N, both arms
    to_close: np.ndarray  # N, both arms; negative means it goes home by itself
    strain: float  # largest, as a fraction


def bending_length():
    return d.NOSE_OFFSET - d.ARM_ROOT - NOSE_STIFFENS


def arm_stiffness(height=d.ARM_HEIGHT, thick=d.ARM_THICK):
    return PLA_STIFFNESS * height * thick**3 / (4 * bending_length() ** 3)


def arm_strain(bend, thick=d.ARM_THICK):
    return 1.5 * thick * bend / bending_length() ** 2


def nose_tip(centres):
    """How far out a round nose reaches at each centre position, held in by the track. Past the end of the column
    nothing holds it."""
    xs = np.arange(-d.COLUMN_END, d.COLUMN_END + 1e-9, 0.005)
    points = np.array(track())
    points[:, 0] += 1e-9 * np.arange(len(points))  # the stop wall is upright; keep the order strict
    depth = np.interp(xs, points[:, 0], points[:, 1])
    reach = np.full(len(centres), d.NOSE_FREE)
    for i, centre in enumerate(centres):
        under = np.abs(xs - centre) < d.NOSE_RADIUS
        if under.any():
            held = np.min(depth[under] - np.sqrt(d.NOSE_RADIUS**2 - (xs[under] - centre) ** 2)) + d.NOSE_RADIUS
            reach[i] = min(held, d.NOSE_FREE)
    return reach


def feel(friction=0.3, height=d.ARM_HEIGHT):
    """Slow-motion force curve. One nose heads for the holding rib while the other slides off the column's far end."""
    travel = np.arange(0.0, d.TRAVEL - 0.02, 0.01)
    stiffness = arm_stiffness(height)
    to_open, to_close, bends = np.zeros_like(travel), np.zeros_like(travel), []
    for sign in (-1, 1):
        tip = nose_tip(d.NOSE_OFFSET + sign * travel)
        bend = d.NOSE_FREE - tip
        climb = np.gradient(bend, travel)  # positive where the arm is being pressed in
        push = stiffness * bend
        to_open += push * _along(climb, friction)
        to_close += push * _along(-climb, friction)
        bends.append(bend)
    bend = np.maximum(*bends)
    return Feel(travel, bend, to_open, to_close, arm_strain(bend.max()))


def _along(climb, friction):
    """Force along the slide for each newton of sideways push, on a slope of `climb` with friction."""
    return (climb + friction) / np.maximum(1 - friction * climb, 0.05)


def summary(result):
    """The numbers a hand would notice."""
    near = result.travel < 6.0
    home = -result.to_close[near]
    pulls = result.travel[near][home > 0.05]
    late = result.travel > 9.0
    return dict(
        push_to_open=round(float(result.to_open[near].max()), 1),
        pulls_home=round(float(home.max()), 1),
        pull_reaches=round(float(pulls.max()) if len(pulls) else 0.0, 1),
        push_to_close=round(float(result.to_close[~late].max()), 1),
        drag_when_free=round(float(np.median(result.to_open[(result.travel > 11.0) & (result.travel < 13.0)])), 2),
        click_open=round(float(result.to_open[late].max()), 1),
        bend_when_open=round(float(result.bend[-1]), 2),
        largest_bend=round(float(result.bend.max()), 2),
        strain_percent=round(100 * result.strain, 2),
    )


if __name__ == "__main__":
    for height in (6.0, 8.0, 10.0):
        for friction in (0.2, 0.3, 0.4):
            print(f"arm {height} mm tall, friction {friction}:", summary(feel(friction, height)))
