"""Harmonies, history and the new preferences: pure logic, no Qt."""

import colorsys
import json

import pytest

from coralpick.color import parse_hex
from coralpick.favorites import SLOTS, normalize_history, remember
from coralpick.harmonies import harmonies
from coralpick.settings import Settings, SettingsStore


def hue(color):
    r, g, b = (c / 255 for c in parse_hex(color))
    return colorsys.rgb_to_hls(r, g, b)[0] * 360


def test_ten_harmonies_in_order_computed_from_the_color():
    result = harmonies((255, 0, 0))
    assert [label for _, label in result] == [
        "Complémentaire",
        "Analogue −30°",
        "Analogue +30°",
        "Triadique −120°",
        "Triadique +120°",
        "Complémentaire divisée −150°",
        "Complémentaire divisée +150°",
        "Monochrome plus foncé",
        "Monochrome plus clair",
        "Monochrome désaturé",
    ]
    colors = [color for color, _ in result]
    assert colors[:7] == ["#00FFFF", "#FF0080", "#FF8000", "#0000FF", "#00FF00", "#0080FF", "#00FF80"]
    assert colors[7:] == ["#990000", "#FF8080", "#B94646"]  # same hue: darker, lighter, desaturated


def test_rotations_follow_the_hue_of_any_color():
    base = (242, 103, 74)  # Cory's coral, 10°
    turns = [180, -30, 30, -120, 120, -150, 150]
    for (color, _), turn in zip(harmonies(base), turns, strict=False):
        assert abs((hue(color) - (10.3 + turn)) % 360) < 2 or abs((hue(color) - (10.3 + turn)) % 360) > 358


@pytest.mark.parametrize("rgb", [(0, 0, 0), (255, 255, 255), (128, 128, 128), (250, 250, 252), (10, 0, 0)])
def test_grays_and_limits_give_distinct_colors_without_the_base(rgb):
    result = harmonies(rgb)
    colors = [parse_hex(color) for color, _ in result]
    assert 1 <= len(result) <= SLOTS
    for i, a in enumerate([rgb, *colors]):
        for b in [rgb, *colors][i + 1 :]:
            assert max(abs(x - y) for x, y in zip(a, b, strict=True)) > 3  # no duplicate, not even a near one


def test_grays_get_a_lightness_scale_not_hue_rotations():
    black = harmonies((0, 0, 0))
    assert black[0] == ("#FFFFFF", "Opposé (luminosité inversée)")
    assert all(color[1:3] == color[3:5] == color[5:7] for color, _ in black)  # all gray
    mid = harmonies((128, 128, 128))
    assert all("Opposé" not in label for _, label in mid)  # inverted mid gray is the same gray


def test_history_newest_first_moves_duplicates_and_keeps_ten():
    history: list[str] = []
    for index in range(12):
        history = remember(history, f"#0000{index:02X}")
    assert len(history) == SLOTS and history[0] == "#00000B" and "#000001" not in history
    history = remember(history, "#000005")
    assert history[0] == "#000005" and history.count("#000005") == 1 and len(history) == SLOTS


def test_saved_history_is_cleaned():
    assert normalize_history(["#abcdef", "nope", "#ABCDEF", 3, *[f"#1111{i:02X}" for i in range(12)]]) == [
        "#ABCDEF",
        *[f"#1111{i:02X}" for i in range(9)],
    ]
    assert normalize_history("#ABCDEF") == []


def test_new_preferences_persist_and_old_files_still_load(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    store.save(Settings(history=["#123456"], history_enabled=False, auto_copy=False, copy_format="rgb"))
    again = store.load()
    assert (again.history, again.history_enabled, again.auto_copy, again.copy_format) == (
        ["#123456"], False, False, "rgb")  # fmt: skip
    # A settings file from before these options, with a palette: everything is kept, new options get defaults.
    old = {"version": 1, "color": "#F2674A", "favorites": ["#F2674A"], "palettes": {"Shrimpy": ["#F2674A"]},
           "palette": "Shrimpy", "magnifier": False}  # fmt: skip
    store.path.write_text(json.dumps(old), encoding="utf-8")
    loaded = store.load()
    assert loaded.palettes == {"Shrimpy": ["#F2674A"] + [None] * 9} and loaded.palette == "Shrimpy"
    assert not loaded.magnifier and loaded.history == [] and loaded.history_enabled
    assert loaded.auto_copy and loaded.copy_format == "hex"
    bad = {"history_enabled": "yes", "auto_copy": 1, "copy_format": ["rgb"]}
    store.path.write_text(json.dumps(bad), encoding="utf-8")
    assert store.load() == Settings()
