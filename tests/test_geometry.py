import pytest

from coralpick.geometry import Monitor, Rect, loupe_origin, monitor_at, sample_window, to_local, virtual_bounds
from coralpick.overlay import RADIUS, grab
from coralpick.session import CaptureError

# Left monitor at 150 % (2880 x 1620 physical) placed left of a 100 % primary, tops misaligned.
LEFT = Monitor(Rect(-2880, -200, 0, 1420), 1.5)
PRIMARY = Monitor(Rect(0, 0, 1920, 1080), 1.0)
MONITORS = [PRIMARY, LEFT]


def test_monitor_under_the_cursor():
    assert monitor_at(MONITORS, 0, 0) is PRIMARY
    assert monitor_at(MONITORS, -1, 0) is LEFT  # junction: last column of the left monitor
    assert monitor_at(MONITORS, -2880, -200) is LEFT  # its top-left corner, negative coordinates
    assert monitor_at(MONITORS, 1919, 1079) is PRIMARY
    assert monitor_at(MONITORS, 1920, 0) is None
    assert monitor_at(MONITORS, 100, -1) is None  # above the primary: no monitor there


def test_physical_to_logical_inside_each_monitor():
    assert to_local(PRIMARY, 960, 540) == (960, 540)
    assert to_local(LEFT, -2880, -200) == (0, 0)
    assert to_local(LEFT, -1, 1419) == pytest.approx((1919.333, 1079.333), abs=1e-3)
    assert to_local(LEFT, -1440, 610) == (960, 540)


def test_virtual_bounds():
    assert virtual_bounds(MONITORS) == Rect(-2880, -200, 1920, 1420)


def test_sample_inside_a_monitor_is_complete():
    sample = sample_window(MONITORS, 500, 500, 2)
    assert sample.capture == Rect(498, 498, 503, 503)
    assert all(sample.valid) and len(sample.valid) == 25


def test_sample_at_the_bottom_right_edge_of_the_desktop():
    sample = sample_window(MONITORS, 1919, 1079, 1)
    assert sample.capture == Rect(1918, 1078, 1920, 1081)  # the left monitor goes lower: row 1080 exists
    assert sample.valid == (True, True, False, True, True, False, False, False, False)


def test_sample_across_the_junction_and_the_gap_above_the_primary():
    sample = sample_window(MONITORS, 0, 0, 1)
    # Row y=-1: left monitor at x=-1, nothing above the primary at x=0 and x=1.
    assert sample.valid == (True, False, False, True, True, True, True, True, True)


def test_grab_maps_pixels_and_validates_the_center():
    def capture(rect):
        return [(x & 0xFF, y & 0xFF, 7) for y in range(rect.top, rect.bottom) for x in range(rect.left, rect.right)]

    frame = grab(MONITORS, 1919, 1079, capture)
    size = 2 * RADIUS + 1
    assert len(frame.cells) == size * size
    assert frame.color == (1919 & 0xFF, 1079 & 0xFF, 7)
    assert frame.cells[RADIUS * size + RADIUS + 1] is None  # right of the last column
    assert frame.cells[0] == ((1919 - RADIUS) & 0xFF, (1079 - RADIUS) & 0xFF, 7)

    left = grab(MONITORS, -2880, -200, capture)
    assert left.color == ((-2880) & 0xFF, (-200) & 0xFF, 7)
    with pytest.raises(CaptureError):
        grab(MONITORS, 100, -50, capture)


def test_loupe_stays_on_screen():
    screen = (1920, 1080)
    assert loupe_origin((100, 100), screen, (135, 165)) == (118, 118)
    assert loupe_origin((1900, 1070), screen, (135, 165)) == (1900 - 18 - 135, 1070 - 18 - 165)
    assert loupe_origin((0, 0), screen, (135, 165)) == (18, 18)
    assert loupe_origin((10, 10), (100, 100), (135, 165)) == (0, 0)  # larger than the screen
