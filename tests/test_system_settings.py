import sys

import pytest

from coralpick import autostart
from coralpick.autostart import VALUE_NAME, Autostart, launch_command
from coralpick.hotkey import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_NOREPEAT,
    MOD_SHIFT,
    MOD_WIN,
    HotkeyError,
    HotkeyManager,
    display_hotkey,
    parse_hotkey,
)


def test_default_shortcut_codes():
    assert parse_hotkey("Ctrl+Alt+P") == ("Ctrl+Alt+P", MOD_CONTROL | MOD_ALT, 0x50)
    assert display_hotkey("Ctrl+Alt+P") == "Ctrl + Alt + P"


def test_shortcut_text_is_canonical():
    assert parse_hotkey("alt+ctrl+f5")[0] == "Ctrl+Alt+F5"
    assert parse_hotkey("Meta+Shift+1") == ("Shift+Win+1", MOD_SHIFT | MOD_WIN, 0x31)


@pytest.mark.parametrize("text", ["P", "Shift+P", "Ctrl+Alt", "Ctrl+Alt+Hyper", "Fn+Ctrl+P", "", "Ctrl+"])
def test_unusable_shortcuts_are_refused(text):
    with pytest.raises(HotkeyError):
        parse_hotkey(text)


def test_registration_uses_norepeat_so_a_held_shortcut_fires_once(registrar):
    manager = HotkeyManager(registrar)
    manager.apply("Ctrl+Alt+P")
    ((modifiers, key),) = registrar.active.values()
    assert modifiers & MOD_NOREPEAT and key == 0x50


def test_new_shortcut_replaces_the_old_one(registrar):
    manager = HotkeyManager(registrar)
    manager.apply("Ctrl+Alt+P")
    old_id = manager.current_id
    manager.apply("Ctrl+Shift+K")
    assert manager.current == "Ctrl+Shift+K"
    assert old_id not in registrar.active and list(registrar.active) == [manager.current_id]


def test_taken_shortcut_keeps_the_previous_one(registrar):
    registrar.taken.add((MOD_CONTROL | MOD_SHIFT, ord("K")))
    manager = HotkeyManager(registrar)
    manager.apply("Ctrl+Alt+P")
    with pytest.raises(HotkeyError, match="déjà utilisé"):
        manager.apply("Ctrl+Shift+K")
    assert manager.current == "Ctrl+Alt+P"
    assert list(registrar.active.values()) == [(MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x50)]


def test_close_releases_the_shortcut(registrar):
    manager = HotkeyManager(registrar)
    manager.apply("Ctrl+Alt+P")
    manager.close()
    assert registrar.active == {} and manager.current is None
    manager.close()  # twice is harmless


def test_launch_command_is_quoted_with_spaces_and_accents():
    exe = r"C:\Users\Zoé Dupont\AppData\Local\Programs\Coral Pick\CoralPick.exe"
    assert launch_command(exe, "--background") == f'"{exe}" --background'
    with pytest.raises(ValueError):
        launch_command('C:\\bad"path.exe')


def test_frozen_command_points_to_the_executable(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", r"D:\Apps é\CoralPick\CoralPick.exe")
    assert autostart.current_command() == r'"D:\Apps é\CoralPick\CoralPick.exe" --background'


def test_autostart_enable_then_disable_removes_the_entry(run_key):
    run_key.values["Other app"] = '"C:\\other.exe"'
    entry = Autostart(run_key, '"C:\\CoralPick.exe" --background')
    assert not entry.is_enabled()
    entry.set_enabled(True)
    assert run_key.values[VALUE_NAME] == '"C:\\CoralPick.exe" --background'
    assert entry.is_enabled()
    entry.set_enabled(False)
    assert not entry.is_enabled()
    assert run_key.values == {"Other app": '"C:\\other.exe"'}
    entry.set_enabled(False)  # already removed


def test_refresh_repoints_a_stale_entry_and_never_creates_one(run_key):
    entry = Autostart(run_key, '"D:\\New\\CoralPick.exe" --background')
    entry.refresh()
    assert run_key.values == {}  # autostart off: nothing written
    run_key.values[VALUE_NAME] = '"C:\\Old\\CoralPick.exe" --background'
    entry.refresh()
    assert run_key.values[VALUE_NAME] == '"D:\\New\\CoralPick.exe" --background'


def test_tests_cannot_reach_the_real_run_key():
    with pytest.raises(AssertionError):
        autostart.WindowsRunKey().get(VALUE_NAME)
