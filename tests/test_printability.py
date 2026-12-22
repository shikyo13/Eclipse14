"""Every part prints as turned by the build script, with no supports."""

import numpy as np
import pytest

import build
from eclipse14 import cap, lettering
from eclipse14 import dimensions as d
from eclipse14.printability import overhangs, thin_places

PARTS = {item.name: item.solid for item in build.week()[0] if not item.name.startswith("Drawer") or item.name.endswith("WED")}


@pytest.mark.parametrize("name", PARTS)
def test_nothing_starts_in_mid_air(name):
    assert [item for item in overhangs(PARTS[name]) if item.floating] == []


@pytest.mark.parametrize("name", PARTS)
def test_only_short_bridges_stick_out(name):
    for item in overhangs(PARTS[name], steepest=57.0):
        assert item.reach <= d.PITCH / 2, item


@pytest.mark.parametrize("name", ["Foot", "Cap", "Cap for one day", "Frame", "Crown"])
def test_walls_are_at_least_two_lines_thick(name):
    """Left out: engraved faces, where the gaps between a sun's rays are meant to be fine, and the rounded tips of the
    cover's click pads, which stand out past the frame's ridges."""
    solid = build.flipped(cap.cap(1)) if name == "Cap for one day" else PARTS[name]
    height = solid.bounding_box()[5] - solid.bounding_box()[2]
    engraved = 0.0 if name == "Frame" else lettering.ENGRAVE + 0.1
    thin = [place for place in thin_places(solid, 0.8) if engraved < place[0] < height - 0.4]
    if name == "Frame":
        ridge_top = d.RIDGE_RADIUS + d.RIDGE_HEIGHT
        thin = [(at, area, box) for at, area, box in thin if np.hypot(d.SHELF_END - at, max(-box[1], box[3])) < ridge_top + 0.1]
    assert thin == []


def test_everything_fits_two_plates_with_one_filament_each():
    items, plates = build.week()
    assert len(plates) == 2
    for plate in plates:
        assert len({item.filament for item in items if item.plate == plate}) == 1
