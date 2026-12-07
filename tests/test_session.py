import pytest

from coralpick.session import CaptureError, ClipboardError, Outcome, PickerSession


class Recorder:
    """Window, overlay, capture and clipboard doubles sharing one event log."""

    def __init__(self, open_error=None, capture_error=None, clipboard_error=False, visible=True):
        self.log: list[tuple] = []
        self.open_error, self.capture_error, self.clipboard_error = open_error, capture_error, clipboard_error
        self.visible = visible
        self.inputs_held = False
        self.clipboard = "user text"
        self.outcomes: list[Outcome] = []

    # WindowPort
    def snapshot(self):
        return ("visible" if self.visible else "hidden",)

    def hide_for_capture(self):
        self.log.append(("hide",))
        self.visible = False

    def restore(self, state):
        self.log.append(("restore", state))
        self.visible = state == ("visible",)

    def show_result(self):
        self.log.append(("show",))
        self.visible = True

    # OverlayPort
    def open(self):
        self.log.append(("open",))
        if self.open_error:
            raise CaptureError(self.open_error)
        self.inputs_held = True

    def close(self):
        self.log.append(("close",))
        self.inputs_held = False

    # CapturePort
    def sample(self, x, y):
        self.log.append(("sample", x, y))
        if self.capture_error:
            raise CaptureError(self.capture_error)
        return (x % 256, y % 256, 255)

    # ClipboardPort
    def set_text(self, text):
        self.log.append(("copy", text))
        if self.clipboard_error:
            raise ClipboardError(text)
        self.clipboard = text

    def session(self, copy_format="hex"):
        return PickerSession(self, self, self, self, self.outcomes.append, lambda: copy_format)


def test_open_hides_the_window_and_takes_the_inputs():
    r = Recorder()
    session = r.session()
    assert session.start()
    assert r.log == [("hide",), ("open",)]
    assert session.active and r.inputs_held and not r.visible


def test_second_start_while_open_is_ignored():
    r = Recorder()
    session = r.session()
    session.start()
    assert not session.start()  # held shortcut, double click
    assert r.log.count(("open",)) == 1


def test_validation_samples_the_click_position_copies_once_and_shows_the_window():
    r = Recorder()
    session = r.session()
    session.start()
    session.click(-1500, 300)
    session.click(10, 10)  # second click on the vanishing veil
    session.cancel()  # Escape after the click
    assert r.log == [("hide",), ("open",), ("sample", -1500, 300), ("close",), ("copy", "#242CFF"), ("show",)]
    assert r.outcomes == [Outcome("picked", "#242CFF", True, "HEX copié")]
    assert r.clipboard == "#242CFF" and r.visible and not r.inputs_held and not session.active


def test_escape_restores_the_window_and_leaves_the_clipboard():
    r = Recorder(visible=True)
    session = r.session()
    session.start()
    session.cancel()
    assert r.log[-2:] == [("close",), ("restore", ("visible",))]
    assert r.outcomes == [Outcome("cancelled")]
    assert r.clipboard == "user text" and r.visible and not r.inputs_held
    session.click(5, 5)  # too late: ignored
    assert not any(entry[0] == "sample" for entry in r.log)


def test_cancel_from_the_notification_area_keeps_the_window_hidden():
    r = Recorder(visible=False)
    session = r.session()
    session.start()
    session.cancel()
    assert not r.visible and r.log[-1] == ("restore", ("hidden",))


def test_overlay_failure_restores_and_reports():
    r = Recorder(open_error="Exclusion de capture indisponible")
    session = r.session()
    assert session.start()
    assert r.outcomes == [Outcome("failed", message="Exclusion de capture indisponible")]
    assert r.log[-2:] == [("close",), ("restore", ("visible",))]
    assert r.clipboard == "user text" and r.visible and not session.active and not r.inputs_held


def test_capture_failure_at_click_restores_and_keeps_the_clipboard():
    r = Recorder(capture_error="Windows a refusé la lecture de l'écran")
    session = r.session()
    session.start()
    session.click(1, 2)
    assert r.outcomes[0].kind == "failed" and "refusé" in r.outcomes[0].message
    assert ("copy", "#010280") not in r.log and r.clipboard == "user text"
    assert r.log[-1] == ("restore", ("visible",)) and not r.inputs_held


def test_clipboard_failure_still_shows_the_captured_color():
    r = Recorder(clipboard_error=True)
    session = r.session()
    session.start()
    session.click(0x12, 0xAB)
    outcome = r.outcomes[0]
    assert (outcome.kind, outcome.color, outcome.copied) == ("picked", "#12ABFF", False)
    assert "Copier HEX" in outcome.message
    assert r.clipboard == "user text" and r.visible and not r.inputs_held


@pytest.mark.parametrize("ending", ["cancel", "fail", "click"])
def test_every_ending_releases_the_inputs_exactly_once(ending):
    r = Recorder()
    session = r.session()
    session.start()
    getattr(session, ending)(*((1, 1) if ending == "click" else ("boom",) if ending == "fail" else ()))
    session.cancel()
    session.fail("again")
    assert r.log.count(("close",)) == 1 and len(r.outcomes) == 1


def test_automatic_copy_in_rgb_or_not_at_all():
    r = Recorder()
    session = r.session("rgb")
    session.start()
    session.click(0x12, 0xAB)
    assert r.outcomes[-1] == Outcome("picked", "#12ABFF", True, "RVB copié") and r.clipboard == "rgb(18, 171, 255)"
    r = Recorder()
    session = r.session(None)
    session.start()
    session.click(0x12, 0xAB)
    assert r.outcomes[-1] == Outcome("picked", "#12ABFF", False, "Couleur prélevée : #12ABFF")
    assert r.clipboard == "user text" and not any(entry[0] == "copy" for entry in r.log)


def test_rgb_copy_failure_points_to_the_rgb_button():
    r = Recorder(clipboard_error=True)
    session = r.session("rgb")
    session.start()
    session.click(1, 2)
    assert r.outcomes[-1].error and "Copier RVB" in r.outcomes[-1].message
