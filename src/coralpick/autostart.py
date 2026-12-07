"""Launch at Windows sign-in for the current user only: a value in HKCU\\...\\Run."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Protocol

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "CoralPick"
BACKGROUND_ARG = "--background"


def launch_command(executable: str, *arguments: str) -> str:
    """Quote the executable whatever it contains (spaces, accents); Windows paths cannot contain '"'."""
    if '"' in executable:
        raise ValueError(f"Chemin d'exécutable invalide : {executable}")
    return " ".join([f'"{executable}"', *arguments])


def current_command() -> str:
    if getattr(sys, "frozen", False):
        return launch_command(sys.executable, BACKGROUND_ARG)
    # From the sources: pythonw.exe avoids a console window at sign-in.
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return launch_command(str(pythonw if pythonw.is_file() else sys.executable), "-m", "coralpick", BACKGROUND_ARG)


class RunKey(Protocol):
    def get(self, name: str) -> str | None: ...
    def set(self, name: str, value: str) -> None: ...
    def delete(self, name: str) -> None: ...


class WindowsRunKey:
    def get(self, name: str) -> str | None:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                return str(winreg.QueryValueEx(key, name)[0])
        except FileNotFoundError:
            return None

    def set(self, name: str, value: str) -> None:
        import winreg

        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)

    def delete(self, name: str) -> None:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass


class Autostart:
    def __init__(self, run_key: RunKey, command: str) -> None:
        self._run_key = run_key
        self._command = command

    def is_enabled(self) -> bool:
        return self._run_key.get(VALUE_NAME) is not None

    def refresh(self) -> None:
        """Point an existing entry at the running executable (moved portable folder, new install path)."""
        current = self._run_key.get(VALUE_NAME)
        if current is not None and current != self._command:
            try:
                self._run_key.set(VALUE_NAME, self._command)
            except OSError:
                pass  # the setting keeps working; the user can toggle it again

    def set_enabled(self, enabled: bool) -> None:
        if enabled:
            self._run_key.set(VALUE_NAME, self._command)
        else:
            self._run_key.delete(VALUE_NAME)
