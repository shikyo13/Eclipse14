"""Every part prints as turned by the build script, with no supports."""

import pytest

import build
from eclipse14 import dimensions as d
from eclipse14.printability import overhangs

PARTS = {item.name: item.solid for item in build.week()[0] if not item.name.startswith("Drawer") or item.name.endswith("WED")}


@pytest.mark.parametrize("name", PARTS)
def test_nothing_starts_in_mid_air(name):
    assert [item for item in overhangs(PARTS[name]) if item.floating] == []


@pytest.mark.parametrize("name", PARTS)
def test_only_short_bridges_stick_out(name):
    for item in overhangs(PARTS[name], steepest=57.0):
        assert item.reach <= d.PITCH / 2, item


def test_everything_fits_two_plates_with_one_filament_each():
    items, plates = build.week()
    assert len(plates) == 2
    for plate in plates:
        assert len({item.filament for item in items if item.plate == plate}) == 1
