"""Preferences, active color and favorites: the only data CoralPick keeps, in one JSON file."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .color import normalize_hex
from .favorites import SLOTS, normalize_slots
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
        return cls(
            color=(normalize_hex(color) if isinstance(color, str) else None) or defaults.color,
            favorites=normalize_slots(data.get("favorites")),
            hotkey=hotkey,
            magnifier=data["magnifier"] if isinstance(data.get("magnifier"), bool) else defaults.magnifier,
            pinned=data["pinned"] if isinstance(data.get("pinned"), bool) else defaults.pinned,
            close_to_tray=data["close_to_tray"]
            if isinstance(data.get("close_to_tray"), bool)
            else defaults.close_to_tray,
            palettes=palettes,
            palette=data["palette"] if isinstance(data.get("palette"), str) and data["palette"] in palettes else None,
        )


class SettingsStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or data_directory() / "settings.json"

    def load(self) -> Settings:
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return Settings()
        try:
            return Settings.from_data(json.loads(raw))
        except ValueError:
            # Keep the unreadable file aside rather than overwriting it, then start from the defaults.
            self.path.replace(self.path.with_suffix(".invalid.json"))
            return Settings()

    def save(self, settings: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"version": 1, **asdict(settings)}, indent=2), encoding="utf-8")
        os.replace(temporary, self.path)
