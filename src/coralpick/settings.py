"""Preferences, active color and favorites: the only data CoralPick keeps, in one JSON file."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .color import normalize_hex
from .favorites import SLOTS, normalize_history, normalize_slots
from .hotkey import DEFAULT_HOTKEY, HotkeyError, parse_hotkey
from .palettes import normalize_palettes

DEFAULT_COLOR = "#F2674A"  # Cory's coral


def data_directory() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "BlueShrimp" / "CoralPick"


@dataclass
class Settings:
    color: str = DEFAULT_COLOR
    favorites: list[str | None] = field(default_factory=lambda: [None] * SLOTS)
    hotkey: str = DEFAULT_HOTKEY
    magnifier: bool = True
    pinned: bool = False
    close_to_tray: bool = True  # False: the × and Alt+F4 quit CoralPick
    palettes: dict[str, list[str | None]] = field(default_factory=dict)
    palette: str | None = None  # the loaded palette, if any
    history: list[str] = field(default_factory=list)  # last picked colors, newest first
    history_enabled: bool = True
    auto_copy: bool = True  # copy each pipette pick; on by default, as in the first versions
    copy_format: str = "hex"  # "hex" or "rgb"

    @classmethod
    def from_data(cls, data: object) -> Settings:
        """Keep every valid value and fall back to the default for each invalid or missing one."""
        data = data if isinstance(data, dict) else {}
        defaults = cls()
        hotkey = data.get("hotkey")
        try:
            hotkey = parse_hotkey(hotkey)[0] if isinstance(hotkey, str) else defaults.hotkey
        except HotkeyError:
            hotkey = defaults.hotkey
        color = data.get("color")
        palettes = normalize_palettes(data.get("palettes"))

        def flag(name: str) -> bool:
            value = data.get(name)
            return value if isinstance(value, bool) else bool(getattr(defaults, name))

        return cls(
            color=(normalize_hex(color) if isinstance(color, str) else None) or defaults.color,
            favorites=normalize_slots(data.get("favorites")),
            hotkey=hotkey,
            magnifier=flag("magnifier"),
            pinned=flag("pinned"),
            close_to_tray=flag("close_to_tray"),
            palettes=palettes,
            palette=data["palette"] if isinstance(data.get("palette"), str) and data["palette"] in palettes else None,
            history=normalize_history(data.get("history")),
            history_enabled=flag("history_enabled"),
            auto_copy=flag("auto_copy"),
            copy_format=data["copy_format"] if data.get("copy_format") in ("hex", "rgb") else defaults.copy_format,
        )


class SettingsStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or data_directory() / "settings.json"

    def read(self) -> Settings:
        """The saved preferences; OSError or ValueError when they cannot be read (nothing is touched)."""
        return Settings.from_data(json.loads(self.path.read_text(encoding="utf-8")))

    def load(self) -> Settings:
        try:
            return self.read()
        except FileNotFoundError:
            return Settings()
        except ValueError:  # invalid JSON or bytes that are not UTF-8
            # Keep the unreadable file aside rather than overwriting it, then start from the defaults.
            try:
                self.path.replace(self.path.with_suffix(".invalid.json"))
            except OSError:
                pass
            return Settings()
        except OSError:  # locked or unreadable right now: start from the defaults, leave the file alone
            return Settings()

    def save(self, settings: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"version": 1, **asdict(settings)}, indent=2), encoding="utf-8")
        os.replace(temporary, self.path)
