"""How the parts go together: foot and cap click on, the crown locks, the cover glides, clicks and starts one way."""

import pytest

from eclipse14 import cap, cover, cover_click, crown, foot, frame, joint
from eclipse14 import dimensions as d
from eclipse14.screw import screwed
from eclipse14.solids import shared_volume, turned

FREE = 1e-3


@pytest.fixture(scope="module")
def tower():
    return frame.frame()


@pytest.fixture(scope="module")
def shell():
    return cover.cover()


def test_cover_closes_free_and_glides(tower, shell):
    top = cap.cap()
    for lift in (0.0, 3.0, 10.0, 40.0, 80.0, 120.0, 150.0):
        placed = screwed(shell, lift - d.COVER_LIFT)
        assert shared_volume(placed, tower) < FREE and shared_volume(placed, top) < FREE, lift
    assert shared_volume(screwed(shell, -d.COVER_LIFT), foot.foot()) < FREE


def test_cover_clicks_over_the_last_millimetres(tower, shell):
    pressed = max(shared_volume(screwed(shell, lift - d.COVER_LIFT), tower) for lift in (0.5, 1.0, 1.5, 2.0))
    assert 2.0 < pressed < 6.0
    assert cover_click.PAD_HEIGHT - d.SCREW_GAP == pytest.approx(0.744)


def test_cover_starts_one_way_only(shell):
    top = cap.cap()
    starting = screwed(shell, d.CAP_TOP - 5.0)
    assert shared_volume(starting, top) < FREE
    for ridge in range(1, d.RIDGES):
        assert shared_volume(turned(starting, ridge * 360 / d.RIDGES), top) > 5.0


@pytest.mark.parametrize("part, kind, direction", [(foot.foot(), joint.FOOT, -1), (cap.cap(), joint.CAP, 1)])
def test_joints_seat_and_hold(tower, part, kind, direction):
    """Home, only the crush ribs and the lightly bowed beams touch. Pulled 0.6 mm, the beams run into the nubs."""
    home = shared_volume(part, tower)
    assert 0.2 < home < 6.0
    assert shared_volume(part.translate((0, 0, direction * 0.6)), tower) > home + 3.0


def test_crown_drops_in_turns_and_locks(shell):
    lid = crown.crown(cover.edge_top())
    entry = turned(lid, crown.LOCK_TURN)
    for lift in (4.0, 2.0):
        assert shared_volume(shell, entry.translate((0, 0, lift))) < FREE
    crushed = 0.8
    assert shared_volume(shell, entry) < crushed and shared_volume(shell, lid) < crushed
    assert shared_volume(shell, lid.translate((0, 0, 0.5))) > 10.0
    assert shared_volume(shell, turned(lid, -6)) > 1.0
    click = max(shared_volume(shell, turned(lid, back)) for back in (3.0, 4.0, 5.0)) - shared_volume(shell, lid)
    assert 0.2 < click < 3.0
