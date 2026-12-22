"""Exactly ten favorite slots: '+' stores the active color, a full slot loads it and shows its cross."""

from __future__ import annotations

from collections.abc import Iterable

from .color import normalize_hex

SLOTS = 10


def normalize_slots(raw: object) -> list[str | None]:
    """Ten slots from saved data: invalid entries become empty, extra ones are dropped."""
    items = list(raw) if isinstance(raw, list | tuple) else []
    slots = [normalize_hex(item) if isinstance(item, str) else None for item in items[:SLOTS]]
    return slots + [None] * (SLOTS - len(slots))


def normalize_history(raw: object) -> list[str]:
    """Saved history: valid colors only, without duplicates, at most SLOTS."""
    history: list[str] = []
    for item in raw if isinstance(raw, list) else []:
        color = normalize_hex(item) if isinstance(item, str) else None
        if color and color not in history:
            history.append(color)
    return history[:SLOTS]


def remember(history: list[str], color: str) -> list[str]:
    """Newest first: a color already there moves to the front, the oldest one beyond SLOTS is dropped."""
    return [color, *(item for item in history if item != color)][:SLOTS]


class Favorites:
    def __init__(self, colors: Iterable[str | None] | None = None) -> None:
        self._slots = normalize_slots(list(colors) if colors is not None else [])
        self.selected: int | None = None

    @property
    def slots(self) -> list[str | None]:
        return list(self._slots)

    def __getitem__(self, index: int) -> str | None:
        return self._slots[index]

    def click(self, index: int, active_hex: str) -> str | None:
        """Store the active color in an empty slot, or select a full one and return its color to load."""
        color = self._slots[index]
        if color is None:
            self._slots[index] = normalize_hex(active_hex)
            self.selected = None
            return None
        self.selected = index
        return color

    def add(self, color: str) -> bool:
        """Store a color in the first empty slot, keeping the selection; False when the ten are full."""
        if None not in self._slots:
            return False
        self._slots[self._slots.index(None)] = normalize_hex(color)
        return True

    def replace(self, colors: Iterable[str | None]) -> None:
        """Show another palette's ten colors; no slot stays selected."""
        self._slots = normalize_slots(list(colors))
        self.selected = None

    def clear(self, index: int) -> None:
        """Empty this slot only; the active color is not touched."""
        self._slots[index] = None
        if self.selected == index:
            self.selected = None
