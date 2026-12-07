"""One pipette session, from "Prélever à l'écran" to a picked, cancelled or failed outcome.

The window, the overlay that grabs the inputs, the screen capture and the clipboard are ports, so
the rules can be tested without Windows: every ending releases the inputs; a pick is validated once
and copied once when automatic copy is on (HEX or RVB); cancelling or failing restores the window as it was and leaves the clipboard alone.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from .color import RGB, to_hex, to_rgb_text


class CaptureError(Exception):
    pass


class ClipboardError(Exception):
    pass


class WindowPort(Protocol):
    def snapshot(self) -> object: ...
    def hide_for_capture(self) -> None: ...
    def restore(self, state: object) -> None: ...
    def show_result(self) -> None: ...


class OverlayPort(Protocol):
    def open(self) -> None: ...  # shows the reticle and takes the mouse and Escape; may raise CaptureError
    def close(self) -> None: ...  # gives the inputs back


class CapturePort(Protocol):
    def sample(self, x: int, y: int) -> RGB: ...  # may raise CaptureError


class ClipboardPort(Protocol):
    def set_text(self, text: str) -> None: ...  # may raise ClipboardError


@dataclass(frozen=True)
class Outcome:
    kind: str  # "picked", "cancelled" or "failed"
    color: str | None = None
    copied: bool = False
    message: str = ""
    error: bool = False  # automatic copy was asked for and failed


class PickerSession:
    def __init__(
        self,
        window: WindowPort,
        overlay: OverlayPort,
        capture: CapturePort,
        clipboard: ClipboardPort,
        on_finish: Callable[[Outcome], None],
        copy_format: Callable[[], str | None] = lambda: "hex",  # read at each pick: "hex", "rgb" or None (no copy)
    ) -> None:
        self._window, self._overlay, self._capture, self._clipboard = window, overlay, capture, clipboard
        self._on_finish, self._copy_format = on_finish, copy_format
        self._state: object = None
        self.active = False

    def start(self) -> bool:
        """Open the pipette; False when one is already open (held shortcut, double click)."""
        if self.active:
            return False
        self.active = True
        self._state = self._window.snapshot()
        self._window.hide_for_capture()
        try:
            self._overlay.open()
        except CaptureError as error:
            self.fail(str(error))
        return True

    def click(self, x: int, y: int) -> None:
        """Validate the pixel under the click, at the position the click happened."""
        if not self.active:
            return
        try:
            rgb = self._capture.sample(x, y)
        except CaptureError as error:
            self.fail(str(error))
            return
        self.active = False
        self._overlay.close()
        color = to_hex(rgb)
        copy_format = self._copy_format()
        copied, failed, message = False, False, f"Couleur prélevée : {color}"
        if copy_format is not None:
            label = "RVB" if copy_format == "rgb" else "HEX"
            try:
                self._clipboard.set_text(to_rgb_text(rgb) if copy_format == "rgb" else color)
                copied, message = True, f"{label} copié"
            except ClipboardError:
                failed = True
                message = f"Copie impossible : le presse-papiers est occupé. Réessayez avec « Copier {label} »."
        self._window.show_result()
        self._on_finish(Outcome("picked", color, copied, message, failed))

    def cancel(self) -> None:
        self._end(Outcome("cancelled"))

    def fail(self, message: str) -> None:
        self._end(Outcome("failed", message=message or "La capture de l'écran a échoué."))

    def _end(self, outcome: Outcome) -> None:
        if not self.active:
            return
        self.active = False
        self._overlay.close()
        self._window.restore(self._state)
        self._on_finish(outcome)
