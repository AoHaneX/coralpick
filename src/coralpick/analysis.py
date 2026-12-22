"""Color analysis: CIEDE2000, WCAG contrast and the dominant colors of a set of pixels. No Qt here."""

from __future__ import annotations

import math
from collections.abc import Iterable

from .color import RGB

Lab = tuple[float, float, float]

# Colors closer than this look like the same swatch: they are merged.
REDUNDANT_DELTA_E = 8.0
_MAX_GROUPS = 64


def _linear(channel: int) -> float:
    value = channel / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def to_lab(rgb: RGB) -> Lab:
    """sRGB to CIELAB, D65 white."""
    r, g, b = (_linear(channel) for channel in rgb)
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    fx, fy, fz = (t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116 for t in (x, y, z))
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e2000(first: Lab, second: Lab) -> float:
    l1, a1, b1 = first
    l2, a2, b2 = second
    c7 = ((math.hypot(a1, b1) + math.hypot(a2, b2)) / 2) ** 7
    g = 0.5 * (1 - math.sqrt(c7 / (c7 + 25**7)))
    a1, a2 = (1 + g) * a1, (1 + g) * a2
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    h1 = math.degrees(math.atan2(b1, a1)) % 360 if c1 else 0.0
    h2 = math.degrees(math.atan2(b2, a2)) % 360 if c2 else 0.0
    turn, mean_hue = 0.0, h1 + h2
    if c1 * c2:
        turn = h2 - h1
        turn += -360 if turn > 180 else 360 if turn < -180 else 0
        if abs(h1 - h2) > 180:
            mean_hue += 360 if mean_hue < 360 else -360
        mean_hue /= 2
    d_light, d_chroma = l2 - l1, c2 - c1
    d_hue = 2 * math.sqrt(c1 * c2) * math.sin(math.radians(turn / 2))
    light, chroma = (l1 + l2) / 2, (c1 + c2) / 2

    def cos(degrees: float) -> float:
        return math.cos(math.radians(degrees))

    t = 1 - 0.17 * cos(mean_hue - 30) + 0.24 * cos(2 * mean_hue) + 0.32 * cos(3 * mean_hue + 6)
    t -= 0.20 * cos(4 * mean_hue - 63)
    s_light = 1 + 0.015 * (light - 50) ** 2 / math.sqrt(20 + (light - 50) ** 2)
    s_chroma = 1 + 0.045 * chroma
    s_hue = 1 + 0.015 * chroma * t
    rotation = -2 * math.sqrt(chroma**7 / (chroma**7 + 25**7))
    rotation *= math.sin(math.radians(60 * math.exp(-(((mean_hue - 275) / 25) ** 2))))
    return math.sqrt(
        (d_light / s_light) ** 2
        + (d_chroma / s_chroma) ** 2
        + (d_hue / s_hue) ** 2
        + rotation * (d_chroma / s_chroma) * (d_hue / s_hue)
    )


def luminance(rgb: RGB) -> float:
    r, g, b = (_linear(channel) for channel in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(first: RGB, second: RGB) -> float:
    dark, light = sorted((luminance(first), luminance(second)))
    return (light + 0.05) / (dark + 0.05)


def wcag(ratio: float) -> dict[str, bool]:
    """WCAG 2.x text thresholds; "large" is 18 pt, or 14 pt bold, and above."""
    return {
        "aa_normal": ratio >= 4.5,
        "aa_large": ratio >= 3,
        "aaa_normal": ratio >= 7,
        "aaa_large": ratio >= 4.5,
    }


def dominant_colors(pixels: Iterable[RGB], count: int) -> list[tuple[RGB, float]]:
    """Up to ``count`` visibly different colors, each with the share of the pixels that look like it, largest
    first. Colors beyond ``count`` are left out, so the shares may add up to less than one."""
    bins: dict[tuple[int, int, int], list[int]] = {}
    for r, g, b in pixels:
        entry = bins.setdefault((r >> 3, g >> 3, b >> 3), [0, 0, 0, 0])
        entry[0] += 1
        entry[1] += r
        entry[2] += g
        entry[3] += b

    groups: list[list] = []  # [rgb, lab, pixels], seeded by the most frequent colors first
    for _key, (size, r, g, b) in sorted(bins.items(), key=lambda item: (-item[1][0], item[0])):
        rgb = (round(r / size), round(g / size), round(b / size))
        lab = to_lab(rgb)
        nearest = min(groups, key=lambda group: delta_e2000(lab, group[1]), default=None)
        if nearest is None or (len(groups) < _MAX_GROUPS and delta_e2000(lab, nearest[1]) >= REDUNDANT_DELTA_E):
            groups.append([rgb, lab, size])
        else:
            nearest[2] += size

    total = sum(entry[0] for entry in bins.values())
    groups.sort(key=lambda group: -group[2])
    return [(rgb, size / total) for rgb, _lab, size in groups[:count]]
