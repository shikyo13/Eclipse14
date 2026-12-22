"""A drawer in its bay: it glides free, its springs bend as designed, and it cannot leave by accident."""

import numpy as np
import pytest

from eclipse14 import cover, detent, drawer, frame
from eclipse14 import dimensions as d
from eclipse14.screw import screwed
from eclipse14.solids import box, outline, shared_volume, turned, union

FREE = 1e-3  # mm3


@pytest.fixture(scope="module")
def bay():
    return frame.frame(1)


@pytest.fixture(scope="module")
def tray():
    return drawer.drawer("WED").translate((0, 0, d.drawer_floor(0)))


@pytest.fixture(scope="module")
def rigid(tray):
    """The drawer without its two arms, which are meant to touch the frame."""
    low = d.drawer_floor(0)
    around = box(d.ARM_ROOT, drawer._pocket_end(), drawer.WEB_OUTSIDE, 30, low - 1, low + d.ARM_HEIGHT + 0.01)
    return tray - union([around, turned(around, 180)])


@pytest.mark.parametrize("along", np.linspace(-d.TRAVEL, d.TRAVEL, 13))
@pytest.mark.parametrize(
    "aside, up", [(0, 0), (d.SIDE_GAP - 0.01, 0), (0.01 - d.SIDE_GAP, 0), (0, d.DRAWER_GAP - 0.01), (0, 0.01 - d.DRAWER_GAP)]
)
def test_glides_free_wherever_it_sits(bay, rigid, along, aside, up):
    assert shared_volume(bay, rigid.translate((along, aside, up))) < FREE


@pytest.mark.parametrize("along", np.linspace(-d.TRAVEL, d.TRAVEL, 38))
def test_arms_bend_as_far_as_the_feel_was_drawn_with(bay, along):
    """Cut through the real frame at arm height: a nose pressed in by the predicted bend just fits, a little less does
    not."""
    column = bay.slice(d.drawer_floor(0) + d.ARM_HEIGHT / 2)
    nose, _ = drawer._nose()
    predicted = d.NOSE_FREE - detent.nose_tip(np.array([d.NOSE_OFFSET + along]))[0]

    def clash(pressed_in):
        return (column ^ nose.translate((along, -pressed_in))).area()

    assert clash(predicted + 0.03) < 0.02
    if predicted > 0.15:
        assert clash(predicted - 0.12) > 0.02


def test_arms_have_room_to_bend_when_a_drawer_prints_fat():
    """Bend an arm over the crest with the drawer pushed against that column, then add 0.1 mm to every surface: it
    still stays off the wall behind it."""
    fat = 0.1
    arm, free_end = drawer._arm_plan()
    over_crest = d.CREST_BEND + d.SIDE_GAP + fat  # fat column and nose, less the side play they use up
    length = d.NOSE_OFFSET - d.ARM_ROOT
    along = np.linspace(d.ARM_ROOT, free_end, 60)
    u = (along - d.ARM_ROOT) / length
    bend = over_crest * np.where(u <= 1, u**2 * (3 - u) / 2, 1 + 1.5 * (u - 1))
    behind = np.column_stack([along, drawer.ARM_INSIDE - bend - fat])
    walls = drawer.drawer().slice(d.ARM_HEIGHT / 2)
    swept = outline(np.vstack([behind, np.column_stack([along, np.minimum(behind[:, 1] + 0.05, drawer.ARM_INSIDE)])[::-1]]))
    past_root = outline([(d.ARM_ROOT + 1, -40), (40, -40), (40, 40), (d.ARM_ROOT + 1, 40)])
    assert ((swept ^ past_root).offset(fat) ^ (walls - arm.offset(0.01))).area() < FREE


@pytest.mark.parametrize("side", (1, -1))
def test_stops_catch_the_nose_square(bay, tray, side):
    """Just past the stop, the wall meets the upright side of the nose over most of its height, so pushing harder
    cannot bend the arm out of the way. The nose that stops a drawer is the one still inside its column."""
    past = tray.translate((side * (d.TRAVEL + detent.STOP_PLAY + 0.2), 0, 0)) ^ bay
    met = [piece.bounding_box() for piece in past.decompose() if piece.volume() > 0.05]
    walls = [
        abs(b[4] - b[1]) for b in met if abs(abs(b[0]) - abs(detent.stop_wall())) < 0.4 or abs(abs(b[3]) - abs(detent.stop_wall())) < 0.4
    ]
    assert walls and max(walls) > 1.0


def test_closed_cover_holds_every_drawer(tray):
    closed = screwed(cover.cover(1), -d.COVER_LIFT)
    assert shared_volume(closed, tray) < FREE
    for side in (1, -1):
        assert shared_volume(closed, tray.translate((side * 4.0, 0, 0))) > 1.0


def test_open_drawer_keeps_the_other_well_covered():
    assert d.TRAVEL + d.DIVIDER / 2 < d.SHELF_END - 1.0


@pytest.mark.parametrize("friction", (0.2, 0.3, 0.4))
def test_feel(friction):
    hand = detent.summary(detent.feel(friction))
    assert 4.5 <= hand["push_to_open"] <= 9.0
    assert hand["pulls_home"] >= 1.0
    assert hand["drag_when_free"] == 0.0
    assert hand["push_to_close"] < hand["push_to_open"] * 0.7
    assert hand["strain_percent"] < 1.0


def test_a_fingertip_reaches_every_corner_of_a_well():
    """Roll a 9 mm wide fingertip round the inside at several heights: nothing is further than 2.6 mm from it."""
    wells = drawer._wells(d.ARM_HEIGHT)
    for height in (4.0, 6.0, 9.0, 14.0):
        for well in wells.slice(height).decompose():
            rolled = well.offset(-4.5).offset(4.5 + 2.6)
            assert (well - rolled).area() < 0.05
