"""Monitor geometry in physical pixels (per-monitor DPI aware process) and the loupe's sample window.

Windows gives cursor positions and monitor rectangles in physical pixels of the virtual desktop,
whose origin is the primary monitor: monitors on its left or above have negative coordinates.
Qt keeps each screen's top-left corner identical in physical and logical coordinates and scales
from there, so a physical point maps to a logical one inside its own monitor only.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    right: int  # exclusive, like a Windows RECT
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    def contains(self, x: int, y: int) -> bool:
        return self.left <= x < self.right and self.top <= y < self.bottom

    def intersect(self, other: Rect) -> Rect | None:
        rect = Rect(max(self.left, other.left), max(self.top, other.top), min(self.right, other.right),
                    min(self.bottom, other.bottom))  # fmt: skip
        return rect if rect.width > 0 and rect.height > 0 else None


@dataclass(frozen=True)
class Monitor:
    rect: Rect
    scale: float = 1.0  # DPI / 96


def monitor_at(monitors: list[Monitor], x: int, y: int) -> Monitor | None:
    return next((monitor for monitor in monitors if monitor.rect.contains(x, y)), None)


def to_local(monitor: Monitor, x: int, y: int) -> tuple[float, float]:
    """Logical position inside the monitor's own window, from a physical desktop point."""
    return (x - monitor.rect.left) / monitor.scale, (y - monitor.rect.top) / monitor.scale


def virtual_bounds(monitors: list[Monitor]) -> Rect:
    return Rect(min(m.rect.left for m in monitors), min(m.rect.top for m in monitors),
                max(m.rect.right for m in monitors), max(m.rect.bottom for m in monitors))  # fmt: skip


@dataclass(frozen=True)
class Sample:
    """The (2r+1)² pixels around the target: what to capture, and which cells lie on a monitor."""

    center: tuple[int, int]
    radius: int
    capture: Rect | None  # part of the window inside the virtual desktop; None if fully outside
    valid: tuple[bool, ...]  # row by row; False outside every monitor (gaps, beyond the edges)

    @property
    def size(self) -> int:
        return 2 * self.radius + 1


def sample_window(monitors: list[Monitor], x: int, y: int, radius: int) -> Sample:
    window = Rect(x - radius, y - radius, x + radius + 1, y + radius + 1)
    capture = window.intersect(virtual_bounds(monitors)) if monitors else None
    valid = tuple(
        monitor_at(monitors, cx, cy) is not None
        for cy in range(window.top, window.bottom)
        for cx in range(window.left, window.right)
    )
    return Sample((x, y), radius, capture, valid)


def loupe_origin(
    cursor: tuple[float, float], screen: tuple[float, float], size: tuple[float, float], gap: float = 18
) -> tuple[float, float]:
    """Top-left of the loupe: below right of the cursor, flipped when it would leave the screen."""
    (cx, cy), (width, height), (w, h) = cursor, screen, size
    x = cx + gap if cx + gap + w <= width else cx - gap - w
    y = cy + gap if cy + gap + h <= height else cy - gap - h
    return min(max(x, 0.0), max(width - w, 0.0)), min(max(y, 0.0), max(height - h, 0.0))
