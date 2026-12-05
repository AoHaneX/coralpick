"""Global shortcut text such as "Ctrl+Alt+P", its Windows RegisterHotKey codes, and its registration."""

from __future__ import annotations

from typing import Protocol

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
DEFAULT_HOTKEY = "Ctrl+Alt+P"

_MODIFIERS = {"ctrl": MOD_CONTROL, "control": MOD_CONTROL, "alt": MOD_ALT, "shift": MOD_SHIFT}
_MODIFIERS |= {"meta": MOD_WIN, "win": MOD_WIN}
_ORDER = [(MOD_CONTROL, "Ctrl"), (MOD_ALT, "Alt"), (MOD_SHIFT, "Shift"), (MOD_WIN, "Win")]

# Virtual-key codes, named as Qt's QKeySequence.PortableText writes them.
KEYS: dict[str, int] = {chr(c): c for c in range(ord("A"), ord("Z") + 1)}
KEYS |= {str(d): 0x30 + d for d in range(10)}
KEYS |= {f"F{n}": 0x6F + n for n in range(1, 25)}
KEYS |= {
    "Space": 0x20, "PgUp": 0x21, "PgDown": 0x22, "End": 0x23, "Home": 0x24, "Left": 0x25, "Up": 0x26,
    "Right": 0x27, "Down": 0x28, "Print": 0x2C, "Ins": 0x2D, "Del": 0x2E, "Pause": 0x13,
    ";": 0xBA, "=": 0xBB, ",": 0xBC, "-": 0xBD, ".": 0xBE, "/": 0xBF, "`": 0xC0, "[": 0xDB, "\\": 0xDC,
    "]": 0xDD, "'": 0xDE,
}  # fmt: skip
_KEY_NAMES = {name.lower(): name for name in KEYS}


class HotkeyError(ValueError):
    pass


def parse_hotkey(text: str) -> tuple[str, int, int]:
    """Return the canonical text, the MOD_* flags and the virtual-key code, or raise HotkeyError."""
    *modifier_names, key_name = [part.strip() for part in text.split("+")]
    modifiers = 0
    for name in modifier_names:
        flag = _MODIFIERS.get(name.lower())
        if flag is None:
            raise HotkeyError(f"Touche « {name} » non reconnue comme modificateur.")
        modifiers |= flag
    key = _KEY_NAMES.get(key_name.lower())
    if key is None:
        raise HotkeyError(f"Touche « {key_name or text} » non prise en charge.")
    if not modifiers & (MOD_CONTROL | MOD_ALT | MOD_WIN):
        raise HotkeyError("Le raccourci doit contenir Ctrl, Alt ou Win.")
    names = [label for flag, label in _ORDER if modifiers & flag]
    return "+".join([*names, key]), modifiers, KEYS[key]


def display_hotkey(text: str) -> str:
    return text.replace("+", " + ")


class Registrar(Protocol):
    def register(self, hotkey_id: int, modifiers: int, key: int) -> bool: ...
    def unregister(self, hotkey_id: int) -> None: ...


class HotkeyManager:
    """Keeps exactly one shortcut registered: a new one replaces the old only once Windows accepts it."""

    def __init__(self, registrar: Registrar, ids: tuple[int, int] = (1, 2)) -> None:
        self._registrar = registrar
        self._ids = ids
        self.current: str | None = None
        self.current_id: int | None = None

    def apply(self, text: str) -> str:
        canonical, modifiers, key = parse_hotkey(text)
        if canonical == self.current:
            return canonical
        new_id = self._ids[1] if self.current_id == self._ids[0] else self._ids[0]
        # MOD_NOREPEAT: holding the keys down sends one WM_HOTKEY, not one per auto-repeat.
        if not self._registrar.register(new_id, modifiers | MOD_NOREPEAT, key):
            raise HotkeyError(f"{display_hotkey(canonical)} est déjà utilisé par Windows ou une autre application.")
        self.close()
        self.current, self.current_id = canonical, new_id
        return canonical

    def close(self) -> None:
        if self.current_id is not None:
            self._registrar.unregister(self.current_id)
        self.current = self.current_id = None
