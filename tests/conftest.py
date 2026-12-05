import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from coralpick import autostart


@pytest.fixture(autouse=True)
def isolated_profile(tmp_path, monkeypatch):
    """No test may read or write the real preferences or the real Windows Run key."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))

    def forbidden(*_args, **_kwargs):
        raise AssertionError("A test reached the real HKCU Run key")

    for name in ("get", "set", "delete"):
        monkeypatch.setattr(autostart.WindowsRunKey, name, forbidden)


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication(["coralpick-tests"])


class FakeRegistrar:
    """RegisterHotKey double: a set of chords already taken by 'other applications'."""

    def __init__(self, taken=()):
        self.taken = set(taken)
        self.active: dict[int, tuple[int, int]] = {}
        self.calls: list[tuple] = []

    def register(self, hotkey_id, modifiers, key):
        self.calls.append(("register", hotkey_id, modifiers, key))
        if (modifiers & 0xF, key) in self.taken or hotkey_id in self.active:
            return False
        self.active[hotkey_id] = (modifiers, key)
        return True

    def unregister(self, hotkey_id):
        self.calls.append(("unregister", hotkey_id))
        self.active.pop(hotkey_id, None)


class FakeRunKey:
    def __init__(self):
        self.values: dict[str, str] = {}

    def get(self, name):
        return self.values.get(name)

    def set(self, name, value):
        self.values[name] = value

    def delete(self, name):
        self.values.pop(name, None)


@pytest.fixture
def registrar():
    return FakeRegistrar()


@pytest.fixture
def run_key():
    return FakeRunKey()
