"""How the parts go together: foot and cap click on, the crown locks, the cover glides, clicks and starts one way."""

import numpy as np
import pytest
from manifold3d import CrossSection, OpType

from eclipse14 import cap, cover, cover_click, crown, foot, frame, joint
from eclipse14 import dimensions as d
from eclipse14.screw import screwed
from eclipse14.solids import box, outline, shared_volume, turned, union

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
    """Home, only the crush ribs touch. Pulled 0.6 mm, the bumps run into their grooves."""
    at_bumps = union([box(-4, 4, s * joint.CAP.half_width - 6, s * joint.CAP.half_width + 6, -20, 200) for s in (1, -1)])
    assert 0.1 < shared_volume(part, tower) < 3.0
    assert shared_volume(part ^ at_bumps, tower) < 0.05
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


def _lengthwise(solid):
    """The cut through the middle of both bars, as (height, distance from the axis)."""
    return solid.rotate((0, 90, 0)).slice(0.0)


def _as_layers(shape, starts_at, layer=0.16):
    """The same cut once printed: each layer is as wide as the drawing is halfway up it."""
    low, _, high, _ = shape.bounds()
    rows = []
    for middle in np.arange(low - layer + starts_at, high + layer, layer):
        across = shape ^ _strip(middle, 1e-3, 0, 40)
        if not across.is_empty():
            _, near, _, far = across.bounds()
            rows.append(_strip(middle, layer / 2 + 1e-3, near, far))
    return CrossSection.batch_boolean(rows, OpType.Add)


def _strip(middle, half, near, far):
    return outline([(middle - half, near), (middle + half, near), (middle + half, far), (middle - half, far)])


@pytest.mark.parametrize("fat, sag, least", [(0.0, 0.0, 0.3), (0.05, 0.0, 0.2), (0.05, 0.1, 0.05), (0.1, 0.0, 0.09)])
@pytest.mark.parametrize("kind", (joint.FOOT, joint.CAP), ids=("foot", "cap"))
def test_bumps_spring_into_their_grooves_when_parts_print_fat(kind, fat, sag, least):
    """How far a bar springs back once home, which is the click. Every surface stands `fat` proud, the frame's shoulder
    holds the part off by the same, and the bump's underside hangs `sag` low."""
    block = _lengthwise(joint.tenon(kind)).offset(fat)
    drawn = _lengthwise(joint.bar(kind))
    drops = []
    for starts_at in (0.0, 0.04, 0.08, 0.12):
        printed = _as_layers(drawn, starts_at)
        placed = (printed + printed.translate((sag, 0))).offset(fat).translate((fat, 0))
        bends = np.arange(0.0, 1.2, 0.01)
        rest = next(b for b in bends if (placed.translate((0, b)) ^ block).area() < 1e-3)
        drops.append(joint.PRESS + 2 * fat - rest)
    assert min(drops) >= least, drops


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
