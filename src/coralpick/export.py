"""A palette as text: JSON, CSS, QSS, Tailwind CSS and a plain HEX list. No Qt here (the PNG is in images.py)."""

from __future__ import annotations

import colorsys
import json
import re
import unicodedata

from .analysis import contrast_ratio, luminance
from .color import RGB, parse_hex, to_hex

# format -> file extension an export must use, so that it cannot replace an unrelated kind of file
EXTENSIONS = {"json": ".json", "css": ".css", "qss": ".qss", "tailwind": ".css", "txt": ".txt", "png": ".png"}

WHITE: RGB = (255, 255, 255)
BLACK: RGB = (0, 0, 0)


def slug(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-") or "palette"


def _rgb(color: str) -> RGB:
    value = parse_hex(color)
    if value is None:
        raise ValueError(color)
    return value


def readable_on(background: RGB, choices: list[RGB]) -> RGB:
    """The palette color that reads best on ``background``; black or white when none reaches WCAG AA."""
    best = max(choices, key=lambda color: contrast_ratio(color, background))
    if contrast_ratio(best, background) >= 4.5:
        return best
    return max((WHITE, BLACK), key=lambda color: contrast_ratio(color, background))


def _qss(name: str, colors: list[str]) -> str:
    """Qt style sheets have no variables: assign roles by lightness and saturation, with readable text."""
    palette = [_rgb(color) for color in colors]
    by_light = sorted(palette, key=luminance)
    background = by_light[0]
    surface = by_light[1] if len(by_light) > 1 else background
    accents = [color for color in palette if color not in (background, surface)] or palette
    accent = max(accents, key=lambda c: colorsys.rgb_to_hsv(*(v / 255 for v in c))[1])
    text, on_surface = readable_on(background, palette), readable_on(surface, palette)
    on_accent = readable_on(accent, palette)
    lines = [
        f"/* Palette « {name} » (CoralPick): {', '.join(colors)} */",
        f"QWidget {{ background-color: {to_hex(background)}; color: {to_hex(text)};",
        f"    selection-background-color: {to_hex(accent)}; selection-color: {to_hex(on_accent)}; }}",
        "QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {",
        f"    background-color: {to_hex(surface)}; color: {to_hex(on_surface)};",
        f"    border: 1px solid {to_hex(accent)}; border-radius: 4px; padding: 4px; }}",
        f"QPushButton {{ background-color: {to_hex(accent)}; color: {to_hex(on_accent)};",
        f"    border: 1px solid {to_hex(accent)}; border-radius: 4px; padding: 6px 12px; }}",
        f"QPushButton:hover {{ border-color: {to_hex(text)}; }}",
        "",
        '/* One rule per color: widget.setProperty("swatch", "1") */',
    ]
    for index, (color, value) in enumerate(zip(colors, palette, strict=True), 1):
        lines.append(
            f'*[swatch="{index}"] {{ background-color: {color}; color: {to_hex(readable_on(value, [WHITE, BLACK]))}; }}'
        )
    return "\n".join(lines) + "\n"


def render(fmt: str, name: str, colors: list[str]) -> str:
    """``colors`` are one to ten normalized HEX codes."""
    key = slug(name)
    comment = name.replace("*/", "* /")
    if fmt == "json":
        data = {"name": name, "colors": [{"hex": color, "rgb": list(_rgb(color))} for color in colors]}
        return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if fmt == "css":
        body = "".join(f"  --{key}-{i}: {color};\n" for i, color in enumerate(colors, 1))
        return f"/* Palette « {comment} » (CoralPick) */\n:root {{\n{body}}}\n"
    if fmt == "tailwind":
        body = "".join(f"  --color-{key}-{i}: {color};\n" for i, color in enumerate(colors, 1))
        return f'/* Palette « {comment} » — Tailwind CSS v4, after @import "tailwindcss"; */\n@theme {{\n{body}}}\n'
    if fmt == "qss":
        return _qss(comment, colors)
    if fmt == "txt":
        return "".join(f"{color}\n" for color in colors)
    raise ValueError(fmt)
