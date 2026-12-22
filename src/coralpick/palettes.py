"""Named palettes: saved copies of the ten favorite slots. The slots on screen change a palette only when
it is saved again (the floppy button); until then the palette is shown as modified."""

from __future__ import annotations

from .favorites import normalize_slots

MAX_NAME = 40

Slots = list[str | None]


def clean_name(text: str) -> str:
    """Trimmed name with single spaces, at most MAX_NAME characters; empty means no name."""
    return " ".join(text.split())[:MAX_NAME]


def normalize_palettes(raw: object) -> dict[str, Slots]:
    """Palettes from saved data: entries without a usable name are dropped, slots are normalized."""
    palettes: dict[str, Slots] = {}
    for key, slots in raw.items() if isinstance(raw, dict) else []:
        name = clean_name(key) if isinstance(key, str) else ""
        if name and name not in palettes:
            palettes[name] = normalize_slots(slots)
    return palettes


class Palettes:
    def __init__(self, saved: dict[str, Slots] | None = None, current: str | None = None) -> None:
        self._saved = {name: list(slots) for name, slots in (saved or {}).items()}
        self.current = current if current in self._saved else None

    def names(self) -> list[str]:
        return sorted(self._saved, key=str.casefold)

    def __contains__(self, name: str) -> bool:
        return name in self._saved

    def as_dict(self) -> dict[str, Slots]:
        return {name: list(slots) for name, slots in self._saved.items()}

    def unsaved(self, slots: Slots) -> bool:
        """True when the slots on screen are not what the loaded palette holds (or hold colors outside any palette)."""
        if self.current is None:
            return any(slots)
        return self._saved[self.current] != slots

    def slots(self, name: str) -> Slots:
        return list(self._saved[name])

    def put(self, name: str, slots: Slots) -> None:
        """Store a palette without changing which one is loaded."""
        self._saved[name] = list(slots)

    def save(self, name: str, slots: Slots) -> None:
        self.put(name, slots)
        self.current = name

    def load(self, name: str) -> Slots:
        self.current = name
        return list(self._saved[name])

    def rename(self, old: str, new: str) -> None:
        if new != old and new in self._saved:
            raise ValueError(new)
        self._saved = {new if name == old else name: slots for name, slots in self._saved.items()}
        if self.current == old:
            self.current = new

    def delete(self, name: str) -> None:
        del self._saved[name]
        if self.current == name:
            self.current = None
