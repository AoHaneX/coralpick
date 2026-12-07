"""Color harmonies computed from the active color: hue rotations at constant lightness and saturation (HLS),
plus three monochrome variations. Grays have no hue, so they get a lightness scale instead. No Qt here."""

from __future__ import annotations

import colorsys

from .color import RGB, parse_hex, to_hex
from .favorites import SLOTS

GRAY_CHROMA = 6  # max - min channel below this: no visible hue, rotating it would only repeat the same gray

# (label, hue rotation in degrees)
_ROTATIONS = (
    ("Complémentaire", 180),
    ("Analogue −30°", -30),
    ("Analogue +30°", 30),
    ("Triadique −120°", -120),
    ("Triadique +120°", 120),
    ("Complémentaire divisée −150°", -150),
    ("Complémentaire divisée +150°", 150),
)


def _from_hls(h: float, light: float, s: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h % 1.0, min(max(light, 0.0), 1.0), min(max(s, 0.0), 1.0))
    return to_hex((round(r * 255), round(g * 255), round(b * 255)))


def harmonies(rgb: RGB) -> list[tuple[str, str]]:
    """Up to ten (HEX, label) pairs, in a fixed order, without the active color itself nor duplicates."""
    h, light, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if max(rgb) - min(rgb) < GRAY_CHROMA:
        candidates = [("Opposé (luminosité inversée)", _from_hls(0, 1 - light, 0))]
        candidates += [(f"Gris, luminosité {level} %", _from_hls(0, level / 100, 0)) for level in range(5, 100, 10)]
    else:
        candidates = [(label, _from_hls(h + turn / 360, light, s)) for label, turn in _ROTATIONS]
        candidates += [
            ("Monochrome plus foncé", _from_hls(h, light * 0.6, s)),
            ("Monochrome plus clair", _from_hls(h, light + (1 - light) * 0.5, s)),
            ("Monochrome désaturé", _from_hls(h, light, s * 0.45)),
        ]
    kept: list[RGB] = [rgb]
    result: list[tuple[str, str]] = []
    for label, color in candidates:
        value = parse_hex(color)
        # Near-identical colors (rounding, mid gray inverted) would show as duplicates: keep the first one.
        if value is not None and all(max(abs(a - b) for a, b in zip(value, other, strict=True)) > 3 for other in kept):
            kept.append(value)
            result.append((color, label))
    return result[:SLOTS]
