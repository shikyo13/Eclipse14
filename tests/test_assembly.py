"""How the parts go together: foot and cap click on, the crown locks, the cover glides, clicks and starts one way."""

import pytest

from eclipse14 import cap, cover, cover_click, crown, foot, frame, joint
from eclipse14 import dimensions as d
from eclipse14.screw import screwed
from eclipse14.solids import box, shared_volume, turned, union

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
    """Home, the crush ribs touch and each bump leans lightly on its groove. Pulled 0.6 mm, the bumps run into it."""
    at_bumps = union([box(-4, 4, s * joint.CAP.half_width - 6, s * joint.CAP.half_width + 6, -20, 200) for s in (1, -1)])
    assert 0.2 < shared_volume(part, tower) < 6.0
    assert 0.01 < shared_volume(part ^ at_bumps, tower) < 0.8
    assert shared_volume(part.translate((0, 0, direction * 0.6)) ^ at_bumps, tower) > 1.2


@pytest.mark.parametrize("part, kind", [(foot.foot(), joint.FOOT), (cap.cap(), joint.CAP)])
def test_bars_have_room_to_let_the_block_past(part, kind):
    """Pushed out by the bump's height and 0.2 mm more, for parts that print fat, the free middle of a bar still meets
    nothing. Away from its own place, whatever it overlaps is wall."""
    placed = part.mirror((0, 0, 1)) if kind is joint.FOOT else part.translate((0, 0, -d.BODY_TOP))
    middle = joint.bar(kind) ^ box(-kind.bar_half + 3, kind.bar_half - 3, 0, 40, -1, 20)
    for half_turn in (0, 180):
        bent = turned(middle.translate((0, joint.PRESS + 0.2, 0)) - joint.bar(kind), half_turn)
        assert shared_volume(bent, placed) < FREE
    assert joint.bar_strain(kind) < 0.012


def test_foot_fits_either_way_round_and_cap_only_one(tower):
    base, top = foot.foot(), cap.cap()
    assert shared_volume(turned(base, 180), tower) == pytest.approx(shared_volume(base, tower), rel=0.05)
    for lift in (0.0, 1.0, 2.5):
        assert shared_volume(turned(top, 180).translate((0, 0, lift)), tower) > 5.0


def test_crown_drops_in_turns_and_locks(shell):
    lid = crown.crown(cover.edge_top())
    entry = turned(lid, crown.LOCK_TURN)
    for lift in (4.0, 2.0):
        assert shared_volume(shell, entry.translate((0, 0, lift))) < FREE
    crushed = 0.4  # by the ribs that stop it rattling
    for back in (40.0, 30.0, 20.0, 12.0, 0.0):
        assert shared_volume(shell, turned(lid, back)) < crushed
    assert shared_volume(shell, lid.translate((0, 0, crown.LUG_PLAY - 0.02))) < crushed
    assert shared_volume(shell, lid.translate((0, 0, 0.5))) > 10.0
    assert shared_volume(shell, turned(lid, -6)) > 1.0
    click = max(shared_volume(shell, turned(lid, back)) for back in (3.0, 4.0, 5.0)) - shared_volume(shell, lid)
    assert 0.2 < click < 3.0
