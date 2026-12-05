"""Regenerate CoralPick's mascot and icon PNGs from Shrimpy/Mascottes/Cory.png (needs Pillow).

    python scripts/make_icons.py <path to Cory.png>

The source stays outside the repository; its provenance is recorded in src/coralpick/assets/ASSETS.md.
Every size shows the whole mascot (validated choice: no crop on the face, even at 16 px).
"""

import sys
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "src" / "coralpick" / "assets" / "branding"


def square(image: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    left, top, right, bottom = box
    side = max(right - left, bottom - top)
    cx, cy = (left + right) // 2, (top + bottom) // 2
    canvas = Image.new("RGBA", (side, side))
    canvas.paste(image.crop((cx - side // 2, cy - side // 2, cx + side - side // 2, cy + side - side // 2)))
    return canvas


def main(source: str) -> None:
    with Image.open(source) as opened:
        cory = opened.convert("RGBA")
    # The source has faint alpha noise (1-2) around the sprite: make the alpha binary, as pixel art.
    cory.putalpha(cory.getchannel("A").point(lambda a: 255 if a >= 128 else 0))
    OUT.mkdir(parents=True, exist_ok=True)
    full = square(cory, cory.getbbox() or (0, 0, *cory.size))
    full.resize((256, 256), Image.Resampling.LANCZOS).save(OUT / "cory.png", optimize=True)
    for size in (16, 20, 24, 32, 48, 64, 128):  # 256 px is cory.png
        full.resize((size, size), Image.Resampling.LANCZOS).save(OUT / f"icon-{size}.png", optimize=True)


if __name__ == "__main__":
    main(sys.argv[1])
