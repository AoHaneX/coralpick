import json

import pytest

from coralpick.favorites import SLOTS, Favorites, normalize_slots
from coralpick.hotkey import DEFAULT_HOTKEY
from coralpick.palettes import MAX_NAME, Palettes, clean_name, normalize_palettes
from coralpick.settings import DEFAULT_COLOR, Settings, SettingsStore, data_directory


def test_exactly_ten_slots_start_empty():
    assert SLOTS == 10
    assert Favorites().slots == [None] * 10


def test_click_on_empty_slot_stores_the_active_color_there():
    favorites = Favorites()
    assert favorites.click(7, "#12ab34") is None
    assert favorites[7] == "#12AB34"
    assert [i for i, c in enumerate(favorites.slots) if c] == [7]
    assert favorites.selected is None


def test_click_on_full_slot_selects_it_and_returns_its_color():
    favorites = Favorites(["#111111", "#222222"])
    assert favorites.click(1, "#FFFFFF") == "#222222"
    assert favorites.selected == 1
    assert favorites[1] == "#222222"  # loading does not overwrite


def test_clear_empties_only_that_slot():
    favorites = Favorites(["#111111", "#222222", "#333333"])
    favorites.click(1, "#FFFFFF")
    favorites.clear(1)
    assert favorites.slots[:3] == ["#111111", None, "#333333"]
    assert favorites.selected is None


def test_invalid_saved_slots_are_recovered():
    assert normalize_slots(None) == [None] * 10
    assert normalize_slots("#FFFFFF") == [None] * 10
    slots = normalize_slots(["#abcdef", "nope", 3, None, "123456"] + ["#000000"] * 20)
    assert slots[:5] == ["#ABCDEF", None, None, None, "#123456"]
    assert len(slots) == 10


def test_settings_round_trip(tmp_path):
    store = SettingsStore(tmp_path / "CoralPick" / "settings.json")
    settings = Settings(color="#010203", favorites=["#FFFFFF"] + [None] * 9, hotkey="Alt+Shift+K",
                        magnifier=False, pinned=True, close_to_tray=False)  # fmt: skip
    store.save(settings)
    assert store.load() == settings
    data = json.loads(store.path.read_text(encoding="utf-8"))
    assert set(data) == {
        "version",
        "color",
        "favorites",
        "hotkey",
        "magnifier",
        "pinned",
        "close_to_tray",
        "palettes",
        "palette",
        "history",
        "history_enabled",
        "auto_copy",
        "copy_format",
    }


def test_defaults_on_first_launch(tmp_path):
    settings = SettingsStore(tmp_path / "missing.json").load()
    assert settings == Settings()
    assert (settings.color, settings.hotkey, settings.magnifier, settings.pinned) == (
        DEFAULT_COLOR, DEFAULT_HOTKEY, True, False)  # fmt: skip


def test_invalid_values_fall_back_one_by_one(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"color": "red", "favorites": ["#00ff00", "x"], "hotkey": "P",
                                "magnifier": "yes", "pinned": True, "close_to_tray": 0}), encoding="utf-8")  # fmt: skip
    settings = SettingsStore(path).load()
    assert settings.color == DEFAULT_COLOR
    assert settings.favorites[:2] == ["#00FF00", None]
    assert settings.hotkey == DEFAULT_HOTKEY
    assert settings.magnifier is True and settings.pinned is True and settings.close_to_tray is True


def test_unreadable_file_is_kept_aside(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{ not json", encoding="utf-8")
    assert SettingsStore(path).load() == Settings()
    assert (tmp_path / "settings.invalid.json").read_text(encoding="utf-8") == "{ not json"
    assert not path.exists()
    for raw in ("[]", "null", '"text"'):
        path.write_text(raw, encoding="utf-8")
        assert SettingsStore(path).load() == Settings()


def test_non_utf8_file_is_kept_aside(tmp_path):
    path = tmp_path / "settings.json"
    path.write_bytes(b"\xff\xfe\x00{{")
    assert SettingsStore(path).load() == Settings()
    assert (tmp_path / "settings.invalid.json").read_bytes() == b"\xff\xfe\x00{{"


def test_locked_file_starts_from_defaults_and_is_left_alone(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    path.write_text('{"color": "#112233"}', encoding="utf-8")

    def locked(*_args, **_kwargs):
        raise PermissionError("locked")

    monkeypatch.setattr(type(path), "read_text", locked)
    assert SettingsStore(path).load() == Settings()
    assert path.exists() and not (tmp_path / "settings.invalid.json").exists()


def test_data_directory_follows_localappdata(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert data_directory() == tmp_path / "BlueShrimp" / "CoralPick"


def test_palettes_save_load_rename_delete():
    shrimpy = ["#F2674A"] + [None] * 9
    palettes = Palettes()
    assert palettes.current is None and not palettes.unsaved([None] * 10) and palettes.unsaved(shrimpy)
    palettes.save("Shrimpy", shrimpy)
    palettes.save("abysse", ["#082D4D"] + [None] * 9)
    assert palettes.names() == ["abysse", "Shrimpy"] and palettes.current == "abysse"
    assert palettes.load("Shrimpy") == shrimpy and not palettes.unsaved(shrimpy)
    assert palettes.unsaved(["#FFFFFF"] + [None] * 9)  # slots edited, palette untouched
    with pytest.raises(ValueError):
        palettes.rename("Shrimpy", "abysse")
    palettes.rename("Shrimpy", "Shrimpy 2")
    assert palettes.current == "Shrimpy 2" and "Shrimpy" not in palettes
    palettes.delete("Shrimpy 2")
    assert palettes.current is None and palettes.names() == ["abysse"]


def test_palette_names_and_saved_palettes_are_cleaned():
    assert clean_name("  Palette   shrimpy 	") == "Palette shrimpy" and len(clean_name("x" * 99)) == MAX_NAME
    raw = {" Reef ": ["#00ff00", "bad"], "Reef": [], "": ["#000000"], "Vide": "x"}
    assert normalize_palettes(raw) == {"Reef": ["#00FF00"] + [None] * 9, "Vide": [None] * 10}
    assert normalize_palettes(["Reef"]) == {}
    settings = Settings.from_data({"palettes": raw, "palette": ["Reef"]})
    assert settings.palette is None and list(settings.palettes) == ["Reef", "Vide"]
    assert Settings.from_data({"palettes": raw, "palette": "Reef"}).palette == "Reef"
