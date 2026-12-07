"""Window and application wiring, offscreen, with doubles for every Windows boundary."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from coralpick import theme
from coralpick.app import CoralPickApp
from coralpick.autostart import VALUE_NAME
from coralpick.color import ColorModel
from coralpick.favorites import Favorites
from coralpick.hotkey import MOD_ALT, MOD_CONTROL
from coralpick.overlay import ESCAPE_HOTKEY_ID
from coralpick.session import ClipboardError, Outcome
from coralpick.settings import Settings, SettingsStore
from coralpick.window import MainWindow


@pytest.fixture
def window(qapp):
    model = ColorModel((10, 20, 30))
    win = MainWindow(model, Favorites(), theme.title_font(), False)
    yield win
    win.close()
    win.deleteLater()


def test_controls_follow_one_active_color(window):
    model = window.model
    model.set_rgb((255, 0, 0))
    assert window.hex.text() == "#FF0000"
    assert [box.value() for box in window.channels] == [255, 0, 0]
    assert window.square.saturation == 1 and window.hue.hue == 0
    assert window.swatch.color.name() == "#ff0000"


def test_spin_box_change_updates_everything_once(window):
    seen = []
    window.model.subscribe(lambda m: seen.append(m.rgb))
    window.channels[2].setValue(255)
    assert seen == [(10, 20, 255)]
    assert window.hex.text() == "#0A14FF"
    window.channels[0].setValue(0)
    window.channels[0].setValue(255)
    assert seen[-1] == (255, 20, 255) and len(seen) == 3


def test_hex_field_applies_valid_text_only(window):
    QTest.keyClicks(window.hex, "12ab3")  # typed over the selected text below
    window.hex.selectAll()
    QTest.keyClicks(window.hex, "12ab3")
    assert window.model.hex == "#0A141E"  # incomplete: the preview stays on the last valid color
    QTest.keyClicks(window.hex, "4")
    assert window.model.hex == "#12AB34"
    assert window.hex.text() == "12ab34"  # not rewritten while typing
    window.hex.editingFinished.emit()
    assert window.hex.text() == "#12AB34"


def test_selector_changes_the_color(window):
    window.hue.changed.emit(1 / 3)
    window.square.changed.emit(1.0, 1.0)
    assert window.model.rgb == (0, 255, 0)
    QTest.keyClick(window.square, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
    assert window.model.rgb == (0, 230, 0)


def test_favorites_by_mouse_and_keyboard(window):
    slot = window.slots[3]
    assert slot.text() == "+" and "vide" in slot.accessibleName()
    QTest.mouseClick(slot, Qt.MouseButton.LeftButton)
    assert window.favorites[3] == "#0A141E" and slot.accessibleName() == "Favori 4 : #0A141E"
    window.model.set_hex("#FFFFFF")
    QTest.keyClick(slot, Qt.Key.Key_Space)  # load it
    assert window.model.hex == "#0A141E" and window.favorites.selected == 3
    assert not slot.remove.isHidden() and slot.remove.accessibleName() == "Retirer le favori 4"
    assert all(other.remove.isHidden() for other in window.slots if other is not slot)
    window.model.set_hex("#ABCDEF")
    QTest.keyClick(slot, Qt.Key.Key_Delete)
    assert window.favorites[3] is None and window.model.hex == "#ABCDEF"
    assert slot.text() == "+"


def test_cross_removes_only_its_slot(window):
    for index in (0, 1):
        window.slots[index].click()
    window.slots[1].click()
    window.slots[1].remove.click()
    assert window.favorites.slots[:2] == ["#0A141E", None]


def test_icon_buttons_have_accessible_names(window):
    names = {button.accessibleName() for button in (window.pin,)}
    assert names == {"Garder au premier plan"}
    assert not window.pin.isChecked()


def make_app(qapp, tmp_path, registrar, run_key, **settings):
    store = SettingsStore(tmp_path / "settings.json")
    if settings:
        store.save(Settings(**settings))
    return CoralPickApp(qapp, store, run_key, registrar)


def test_app_registers_the_default_shortcut(qapp, tmp_path, registrar, run_key):
    app = make_app(qapp, tmp_path, registrar, run_key)
    assert app.hotkeys.current == "Ctrl+Alt+P"
    assert (MOD_CONTROL | MOD_ALT, 0x50) in {(m & 0xF, k) for m, k in registrar.active.values()}
    assert not app.autostart.is_enabled() and run_key.values == {}
    app.shutdown()
    assert registrar.active == {}  # Quitter frees the shortcut
    app.window.close()


def test_taken_shortcut_at_start_is_reported_and_kept_free(qapp, tmp_path, registrar, run_key):
    registrar.taken.add((MOD_CONTROL | MOD_ALT, 0x50))
    app = make_app(qapp, tmp_path, registrar, run_key)
    assert app.hotkeys.current is None
    assert "déjà utilisé" in app.window.status.text()
    assert app.change_hotkey("Ctrl+Alt+K") is None and app.settings.hotkey == "Ctrl+Alt+K"
    error = app.change_hotkey("Ctrl+Alt+P")
    assert "déjà utilisé" in error and app.hotkeys.current == "Ctrl+Alt+K"
    assert SettingsStore(tmp_path / "settings.json").load().hotkey == "Ctrl+Alt+K"
    app.shutdown()
    app.window.close()


def test_hotkey_opens_one_session_and_escape_cancels(qapp, tmp_path, registrar, run_key, monkeypatch):
    app = make_app(qapp, tmp_path, registrar, run_key)
    calls = []
    monkeypatch.setattr(app.session, "start", lambda: calls.append("start"))
    monkeypatch.setattr(app.session, "cancel", lambda: calls.append("cancel"))
    app.hotkey_pressed(app.hotkeys.current_id)
    app.hotkey_pressed(ESCAPE_HOTKEY_ID)
    app.hotkey_pressed(1234)
    assert calls == ["start", "cancel"]
    app.shutdown()
    app.window.close()


def test_autostart_toggle_writes_then_removes_the_entry(qapp, tmp_path, registrar, run_key):
    app = make_app(qapp, tmp_path, registrar, run_key)
    assert app.change_autostart(True) is None
    assert run_key.values[VALUE_NAME].startswith('"') and run_key.values[VALUE_NAME].endswith("--background")
    assert app.change_autostart(False) is None and VALUE_NAME not in run_key.values
    app.shutdown()
    app.window.close()


def test_pick_outcomes_update_color_and_feedback(qapp, tmp_path, registrar, run_key):
    app = make_app(qapp, tmp_path, registrar, run_key, color="#000000")
    app.picked(Outcome("picked", "#12AB34", True, "HEX copié"))
    assert app.model.hex == "#12AB34" and app.window.status.text() == "HEX copié"
    assert SettingsStore(tmp_path / "settings.json").load().color == "#12AB34"
    app.picked(Outcome("picked", "#FFFFFF", False, "Copie impossible", error=True))
    assert app.window.status.property("error") is True
    app.picked(Outcome("cancelled"))
    assert app.model.hex == "#FFFFFF"
    app.shutdown()
    app.window.close()


def test_copy_buttons_and_clipboard_failure(qapp, tmp_path, registrar, run_key):
    app = make_app(qapp, tmp_path, registrar, run_key, color="#0080FF")
    copied = []

    class Clipboard:
        fail = False

        def set_text(self, text):
            if self.fail:
                raise ClipboardError(text)
            copied.append(text)

    app.clipboard = Clipboard()
    app.copy("hex")
    app.copy("rgb")
    assert copied == ["#0080FF", "rgb(0, 128, 255)"]
    app.clipboard.fail = True
    app.copy("hex")
    assert "impossible" in app.window.status.text()
    app.shutdown()
    app.window.close()


def test_settings_survive_a_restart(qapp, tmp_path, registrar, run_key):
    app = make_app(qapp, tmp_path, registrar, run_key)
    app.window.slots[9].click()
    app.window.pin.setChecked(True)
    app.set_option("magnifier", False)
    app.model.set_hex("#334455")
    app.shutdown()
    app.window.close()
    again = make_app(qapp, tmp_path, registrar, run_key)
    assert again.model.hex == "#334455"
    assert again.favorites[9] == "#F2674A"
    assert again.settings.pinned and not again.settings.magnifier and again.window.pin.isChecked()
    again.shutdown()
    again.window.close()


def test_close_is_left_to_the_application(window):
    closed = []
    window.closeRequested.connect(lambda: closed.append(True))
    window.show()
    window.close()  # Alt+F4
    assert closed == [True] and window.isVisible()


@pytest.mark.parametrize("to_tray", [True, False])
def test_close_setting_hides_or_quits(qapp, tmp_path, registrar, run_key, monkeypatch, to_tray):
    app = make_app(qapp, tmp_path, registrar, run_key)
    app.has_tray = True
    quits = []
    monkeypatch.setattr(app.qapp, "quit", lambda: quits.append(True))
    assert app.settings.close_to_tray  # default: like ReefKit and Claminder
    app.set_option("close_to_tray", to_tray)
    assert SettingsStore(tmp_path / "settings.json").load().close_to_tray is to_tray
    app.window.show()
    app.window.close()
    assert quits == ([] if to_tray else [True]) and app.window.isHidden() is to_tray
    app.shutdown()
    app.window.close()


def test_sea_floor_background_covers_the_window(window):
    window.show()
    image = window.grab().toImage()
    assert not window._background.isNull()
    middle = image.pixelColor(image.width() // 2, image.height() - 4)
    assert middle.alpha() == 255 and middle.name() != "#00192d"  # painted, not the plain fallback


def test_palettes_from_the_floppy_to_the_menu(qapp, tmp_path, registrar, run_key, monkeypatch):
    app = make_app(qapp, tmp_path, registrar, run_key, color="#F2674A")
    names, answers = iter(["Shrimpy", "Reef", "Shrimpy", "Reef", "Abysse"]), iter([False, True, True])
    monkeypatch.setattr(app, "_ask_name", lambda title, text: next(names))
    monkeypatch.setattr(app, "_confirm", lambda question: next(answers))
    button = app.window.palette_button
    assert button.text() == "Non enregistrée"
    app.window.slots[0].click()
    app.window.save_palette.click()  # "Shrimpy"
    assert button.text() == "Shrimpy" and app.window.status.text() == "Palette « Shrimpy » sauvegardée"
    app.model.set_hex("#123456")
    app.window.slots[1].click()
    assert button.text() == "Shrimpy *" and "non enregistrée" in button.accessibleName()
    app.window.save_palette.click()  # "Reef": a new palette with both colors
    assert app.palettes.current == "Reef" and button.text() == "Reef"
    app.window.save_palette.click()  # "Shrimpy" exists: replacing it is refused (False)
    assert app.palettes.current == "Reef"
    app.window.slots[1].click()
    app.window.slots[1].remove.click()  # unsaved change, then load Shrimpy after confirming (True)
    load = next(a for a in app.window.palette_menu.actions() if a.text() == "Shrimpy")
    load.trigger()
    assert app.favorites.slots == ["#F2674A"] + [None] * 9 and button.text() == "Shrimpy"
    app.rename_palette()  # "Reef" is taken
    assert app.palettes.current == "Shrimpy" and "déjà" in app.window.status.text()
    app.rename_palette()  # "Abysse"
    stored = SettingsStore(tmp_path / "settings.json").load()
    assert stored.palette == "Abysse" and set(stored.palettes) == {"Abysse", "Reef"}
    app.delete_palette()  # confirmed (True)
    assert app.palettes.names() == ["Reef"] and button.text() == "Non enregistrée"
    assert app.favorites.slots[0] == "#F2674A"  # deleting a palette keeps the colors on screen
    app.shutdown()
    app.window.close()


class FakeClipboard:
    def __init__(self):
        self.texts = []

    def set_text(self, text):
        self.texts.append(text)


def test_picks_fill_the_history_but_selections_do_not(qapp, tmp_path, registrar, run_key):
    app = make_app(qapp, tmp_path, registrar, run_key)
    for color in ("#111111", "#222222", "#111111"):
        app.picked(Outcome("picked", color, True, "HEX copié"))
    assert app.settings.history == ["#111111", "#222222"]
    cells = app.window.history_slots
    assert cells[0].color == "#111111" and cells[0].toolTip() == "#111111" and not cells[2].isEnabled()
    cells[1].click()  # selecting from the history: active color, no new entry
    assert app.model.hex == "#222222" and app.settings.history == ["#111111", "#222222"]
    assert SettingsStore(tmp_path / "settings.json").load().history == ["#111111", "#222222"]
    app.set_option("history_enabled", False)
    app.picked(Outcome("picked", "#333333", True, "HEX copié"))
    assert app.settings.history == ["#111111", "#222222"] and "désactivé" in app.window.history_label.text()
    app.clear_history()
    assert app.settings.history == [] and not cells[0].isEnabled()
    app.shutdown()
    app.window.close()


def test_harmonies_follow_the_color_and_selecting_one_keeps_the_set(qapp, tmp_path, registrar, run_key):
    app = make_app(qapp, tmp_path, registrar, run_key, color="#FF0000")
    app.window.tabs.setCurrentIndex(2)
    cells = app.window.harmony_slots
    assert cells[0].color == "#00FFFF" and cells[0].toolTip() == "#00FFFF — Complémentaire"
    cells[3].click()  # triadic blue becomes the active color; the red set stays for comparison
    assert app.model.hex == "#0000FF" and cells[0].color == "#00FFFF"
    assert app.window.harmony_label.text() == "Harmonies de #FF0000"
    assert app.settings.history == [] and app.favorites.slots == [None] * 10  # nothing stored by itself
    app.model.set_hex("#00FF00")  # any other change recomputes
    assert cells[0].color == "#FF00FF" and app.window.harmony_label.text() == "Harmonies de #00FF00"
    app.window.slots[0].click()  # then into the palette with the existing "+"
    assert app.favorites[0] == "#00FF00"
    app.shutdown()
    app.window.close()


@pytest.mark.parametrize(
    ("auto", "fmt", "expected"), [(True, "hex", "hex"), (True, "rgb", "rgb"), (False, "rgb", None)]
)
def test_auto_copy_preference_reaches_the_pipette(qapp, tmp_path, registrar, run_key, auto, fmt, expected):
    app = make_app(qapp, tmp_path, registrar, run_key)
    app.set_auto_copy(auto, fmt)
    assert app._auto_copy_format() == expected
    loaded = SettingsStore(tmp_path / "settings.json").load()
    assert (loaded.auto_copy, loaded.copy_format) == (auto, fmt)
    app.shutdown()
    app.window.close()


def test_manual_changes_and_selections_never_copy(qapp, tmp_path, registrar, run_key):
    app = make_app(qapp, tmp_path, registrar, run_key, history=["#123456"])
    app.clipboard = clipboard = FakeClipboard()
    app.set_auto_copy(True, "rgb")
    app.model.set_hex("#ABCDEF")
    app.window.hex.setText("#00FF00")
    app.window.slots[0].click()  # store
    app.window.slots[0].click()  # load
    app.window.history_slots[0].click()
    app.window.tabs.setCurrentIndex(2)
    app.window.harmony_slots[0].click()
    assert clipboard.texts == []
    app.picked(Outcome("picked", "#010203", True, "RVB copié"))  # the pipette copied it itself
    assert app.window.copy_buttons["rgb"].text() == "RVB copié" and clipboard.texts == []
    app.shutdown()
    app.window.close()


def test_copy_buttons_flash_then_read_as_before(qapp, tmp_path, registrar, run_key):
    app = make_app(qapp, tmp_path, registrar, run_key, color="#0080FF")
    app.clipboard = clipboard = FakeClipboard()
    app.copy("hex")
    assert app.window.copy_buttons["hex"].text() == "HEX copié" and clipboard.texts == ["#0080FF"]
    app.copy("rgb")
    assert app.window.copy_buttons["hex"].text() == "Copier HEX"  # only one flash at a time
    assert app.window.copy_buttons["rgb"].text() == "RVB copié"
    app.window._flash_timer.timeout.emit()
    assert app.window.copy_buttons["rgb"].text() == "Copier RVB"
    app.shutdown()
    app.window.close()


def test_three_tabs_keep_the_window_size(window):
    window.show()
    sizes = set()
    for index in range(3):
        window.tabs.setCurrentIndex(index)
        sizes.add((window.width(), window.height()))
    assert [window.tabs.tabText(i) for i in range(3)] == ["Palette", "Historique", "Harmonies"]
    assert len(sizes) == 1 and window.width() == 440


def test_long_texts_never_widen_the_window(qapp):
    qapp.setStyleSheet(theme.stylesheet(theme.title_font()))  # as in the application: styled before the window exists
    window = MainWindow(ColorModel((10, 20, 30)), Favorites(), theme.title_font(), False)
    try:
        window.show()
        qapp.processEvents()
        window.show_status("Ctrl + Alt + P est déjà utilisé par Windows ou une autre application. " * 2, True)
        name = "M" * 40
        window.show_palettes([name], name, True)
        qapp.processEvents()
        assert window.width() == 440
    finally:
        window.close()
        window.deleteLater()
        qapp.setStyleSheet("")
