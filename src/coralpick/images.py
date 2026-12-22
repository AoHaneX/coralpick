"""Read the pixels of a local image and draw a palette swatch, with Qt's own image support."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QImage, QImageReader, QPainter

from .analysis import luminance
from .color import RGB, parse_hex

SAMPLE_SIDE = 256  # the image is sampled down to this before counting colors
MAX_PIXELS = 50_000_000
CELL_WIDTH, CELL_HEIGHT, TITLE_HEIGHT = 120, 150, 40


class ImageError(Exception):
    pass


def opaque_pixels(path: Path) -> list[RGB]:
    """Sampled pixels of the image, without the transparent ones."""
    reader = QImageReader(str(path))
    size = reader.size()
    if size.isValid() and size.width() * size.height() > MAX_PIXELS:
        raise ImageError(f"Image trop grande ({size.width()} × {size.height()}, 50 mégapixels au plus).")
    image = reader.read()
    if image.isNull():
        raise ImageError(f"Image illisible : {reader.errorString()}")
    if max(image.width(), image.height()) > SAMPLE_SIDE:
        # Nearest-neighbour keeps real colors: smoothing would invent mixes along the edges.
        image = image.scaled(
            SAMPLE_SIDE, SAMPLE_SIDE, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation
        )
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    data = bytes(image.constBits())
    stride = image.bytesPerLine()
    pixels = [
        (data[i], data[i + 1], data[i + 2])
        for y in range(image.height())
        for i in range(y * stride, y * stride + image.width() * 4, 4)
        if data[i + 3] >= 128
    ]
    if not pixels:
        raise ImageError("L'image est entièrement transparente.")
    return pixels


def swatch(name: str, colors: list[str]) -> QImage:
    image = QImage(CELL_WIDTH * len(colors), TITLE_HEIGHT + CELL_HEIGHT, QImage.Format.Format_RGB32)
    image.fill(QColor("#FFFFFF"))
    painter = QPainter(image)
    font = QFont("Segoe UI")
    font.setPixelSize(16)
    painter.setFont(font)
    painter.setPen(QColor("#000000"))
    centre = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
    painter.drawText(QRect(10, 0, image.width() - 20, TITLE_HEIGHT), centre, name)
    for index, color in enumerate(colors):
        cell = QRect(index * CELL_WIDTH, TITLE_HEIGHT, CELL_WIDTH, CELL_HEIGHT)
        painter.fillRect(cell, QColor(color))
        rgb = parse_hex(color)
        painter.setPen(QColor("#000000" if rgb and luminance(rgb) > 0.18 else "#FFFFFF"))
        painter.drawText(
            cell.adjusted(0, 0, 0, -10), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, color
        )
    painter.end()
    return image
