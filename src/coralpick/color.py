"""The single active color of CoralPick, kept free of Qt and Windows so it can be tested on its own."""

from __future__ import annotations

import colorsys
import re
from collections.abc import Callable

RGB = tuple[int, int, int]

_HEX = re.compile(r"#?([0-9A-Fa-f]{6})")


def parse_hex(text: str) -> RGB | None:
    """Six hexadecimal digits, with or without '#'; anything else (incomplete, invalid) gives None."""
    match = _HEX.fullmatch(text.strip())
    if match is None:
        return None
    value = int(match[1], 16)
    return (value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF


def to_hex(rgb: RGB) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def normalize_hex(text: str) -> str | None:
    rgb = parse_hex(text)
    return None if rgb is None else to_hex(rgb)


def to_rgb_text(rgb: RGB) -> str:
    return "rgb({}, {}, {})".format(*rgb)


def _check(rgb: RGB) -> RGB:
    if len(rgb) != 3 or any(isinstance(c, bool) or not isinstance(c, int) or not 0 <= c <= 255 for c in rgb):
        raise ValueError(f"Composantes RVB hors de 0 à 255 : {rgb!r}")
    return rgb[0], rgb[1], rgb[2]


class ColorModel:
    """One active color shared by the selector, the fields, the favorites and the pipette.

    RGB is the reference value. The hue and saturation chosen in the selector are remembered when
    the color is grey or black, so that the selector does not jump while the RGB value is unchanged.
    Listeners run once per real change; setting the current value again is a no-op, which is what
    stops the controls from feeding each other in a loop.
    """

    def __init__(self, rgb: RGB) -> None:
        self._rgb = _check(rgb)
        self._hsv = colorsys.rgb_to_hsv(*(c / 255 for c in self._rgb))
        self._listeners: list[Callable[[ColorModel], None]] = []

    @property
    def rgb(self) -> RGB:
        return self._rgb

    @property
    def hex(self) -> str:
        return to_hex(self._rgb)

    @property
    def hsv(self) -> tuple[float, float, float]:
        return self._hsv

    def subscribe(self, listener: Callable[[ColorModel], None]) -> None:
        self._listeners.append(listener)

    def set_rgb(self, rgb: RGB) -> bool:
        rgb = _check(rgb)
        if rgb == self._rgb:
            return False
        h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
        old_h, old_s, _ = self._hsv
        if v == 0:
            h, s = old_h, old_s
        elif s == 0:
            h = old_h
        self._rgb, self._hsv = rgb, (h, s, v)
        self._notify()
        return True

    def set_hsv(self, h: float, s: float, v: float) -> bool:
        hsv = (min(max(h, 0.0), 1.0) % 1.0, min(max(s, 0.0), 1.0), min(max(v, 0.0), 1.0))
        rgb = tuple(round(c * 255) for c in colorsys.hsv_to_rgb(*hsv))
        if hsv == self._hsv and rgb == self._rgb:
            return False
        self._rgb, self._hsv = (rgb[0], rgb[1], rgb[2]), hsv
        self._notify()
        return True

    def set_channel(self, index: int, value: int) -> bool:
        rgb = list(self._rgb)
        rgb[index] = value
        return self.set_rgb((rgb[0], rgb[1], rgb[2]))

    def set_hex(self, text: str) -> bool:
        """Apply a valid HEX; an invalid or incomplete one leaves the color as it was."""
        rgb = parse_hex(text)
        return rgb is not None and self.set_rgb(rgb)

    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener(self)
