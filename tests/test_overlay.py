"""Pipette on the offscreen Qt platform: winapi replaced by doubles, real PickerSession on top."""

import pytest
from conftest import FakeRegistrar
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent

from coralpick import overlay, winapi
from coralpick.geometry import Monitor, Rect
from coralpick.overlay import ESCAPE_HOTKEY_ID, Pipette
from coralpick.session import PickerSession

MONITOR = Monitor(Rect(0, 0, 1920, 1080), 1.0)


class Host:
    """Window and clipboard doubles."""

    def __init__(self):
        self.outcomes = []
        self.copied = []

    def snapshot(self):
        return "state"

    def hide_for_capture(self):
        pass

    def restore(self, state):
        pass

    def show_result(self):
        pass

    def set_text(self, text):
        self.copied.append(text)


@pytest.fixture
def screen(monkeypatch):
    state = {"excluded": True, "cursor": (100, 200), "monitors": [MONITOR]}
    real_grab = overlay.grab

    def capture(rect):
        return [(x & 0xFF, y & 0xFF, 7) for y in range(rect.top, rect.bottom) for x in range(rect.left, rect.right)]

    monkeypatch.setattr(winapi, "monitors", lambda: list(state["monitors"]))
    monkeypatch.setattr(winapi, "exclude_from_capture", lambda _hwnd, excluded=True: state["excluded"])
    monkeypatch.setattr(winapi, "cursor_position", lambda: state["cursor"])
    # grab() binds winapi.capture as a default argument, so replace grab itself.
    monkeypatch.setattr(overlay, "grab", lambda monitors, x, y: real_grab(monitors, x, y, capture))
    return state


def make(qapp, registrar=None):
    registrar = registrar or FakeRegistrar()
    pipette = Pipette(registrar, lambda: True)
    host = Host()
    session = PickerSession(host, pipette, pipette, host, host.outcomes.append)
    pipette.session = session
    return pipette, session, host, registrar


def assert_released(pipette, registrar):
    assert ESCAPE_HOTKEY_ID not in registrar.active
    assert not pipette.timer.isActive()


def test_open_shows_a_veil_and_takes_escape_globally(qapp, screen):
    pipette, session, _host, registrar = make(qapp)
    assert session.start()
    assert registrar.active[ESCAPE_HOTKEY_ID] == (0, winapi.VK_ESCAPE)
    assert len(pipette.veils) == 1 and pipette.veils[0].isVisible()
    assert pipette.veils[0].frame.color == (100, 200, 7)
    assert pipette.timer.isActive()
    session.cancel()


def test_click_keeps_the_veils_until_the_release_then_frees_everything(qapp, screen):
    pipette, session, host, registrar = make(qapp)
    session.start()
    pipette.pressed(300, 400)
    assert host.outcomes[-1].kind == "picked" and host.copied == ["#2C9007"]
    assert_released(pipette, registrar)  # Escape is freed at once, even while the button is down
    assert pipette.veils and pipette.veils[0].isVisible()  # the release must not reach the window below
    assert pipette.veils[0].frame.color == (300 & 0xFF, 400 & 0xFF, 7)  # loupe frozen on the picked pixel
    pipette.released()
    assert pipette.veils == []


def test_veils_go_after_the_fallback_when_the_release_never_comes(qapp, screen):
    pipette, session, _host, registrar = make(qapp)
    session.start()
    pipette.pressed(300, 400)
    assert pipette._fallback.isActive() and pipette.veils
    pipette._fallback.timeout.emit()
    assert pipette.veils == [] and not pipette.closing
    assert_released(pipette, registrar)


@pytest.mark.parametrize("ending", ["escape_key", "global_escape", "screens_changed", "cursor_lost"])
def test_every_cancel_or_failure_frees_escape_and_removes_the_veils(qapp, screen, ending):
    pipette, session, host, registrar = make(qapp)
    session.start()
    if ending == "escape_key":
        event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
        pipette.veils[0].keyPressEvent(event)
    elif ending == "global_escape":
        assert pipette.hotkey(ESCAPE_HOTKEY_ID)
    elif ending == "screens_changed":
        pipette._screens_changed(None)
    else:
        screen["cursor"] = (5000, 5000)  # off every monitor
        pipette._tick()
    assert host.outcomes[-1].kind == ("cancelled" if "escape" in ending else "failed")
    assert pipette.veils == []
    assert_released(pipette, registrar)


def test_other_hotkeys_are_not_the_pipettes(qapp, screen):
    pipette, session, host, _registrar = make(qapp)
    session.start()
    assert not pipette.hotkey(1)
    assert session.active and host.outcomes == []
    session.cancel()


def test_a_click_off_screen_fails_and_frees_escape(qapp, screen):
    pipette, session, host, registrar = make(qapp)
    session.start()
    pipette.pressed(5000, 5000)
    assert host.outcomes[-1].kind == "failed" and host.copied == []
    pipette.released()
    assert pipette.veils == []
    assert_released(pipette, registrar)


def test_no_capture_exclusion_fails_without_veil_or_escape(qapp, screen):
    screen["excluded"] = False
    pipette, session, host, registrar = make(qapp)
    session.start()
    assert host.outcomes[-1].kind == "failed" and "Windows 10" in host.outcomes[-1].message
    assert pipette.veils == []
    assert_released(pipette, registrar)


@pytest.mark.parametrize("state", [{"monitors": []}, {"cursor": (5000, 5000)}])
def test_open_failures_leave_nothing_behind(qapp, screen, state):
    screen.update(state)
    pipette, session, host, registrar = make(qapp)
    session.start()
    assert host.outcomes[-1].kind == "failed" and not session.active
    assert pipette.veils == []
    assert_released(pipette, registrar)


def test_escape_already_taken_still_opens_and_escape_key_still_cancels(qapp, screen):
    # Another application holds Escape globally: the pipette still opens and the focused veil handles Escape.
    pipette, session, host, registrar = make(qapp, FakeRegistrar(taken={(0, winapi.VK_ESCAPE)}))
    session.start()
    assert ("register", ESCAPE_HOTKEY_ID, 0, winapi.VK_ESCAPE) in registrar.calls
    assert ESCAPE_HOTKEY_ID not in registrar.active and pipette.veils
    event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
    pipette.veils[0].keyPressEvent(event)
    assert host.outcomes[-1].kind == "cancelled" and pipette.veils == []
    assert_released(pipette, registrar)


def test_reopening_after_a_session_takes_escape_again(qapp, screen):
    pipette, session, _host, registrar = make(qapp)
    session.start()
    session.cancel()
    session.start()
    assert ESCAPE_HOTKEY_ID in registrar.active and len(pipette.veils) == 1
    session.cancel()
    assert_released(pipette, registrar)
