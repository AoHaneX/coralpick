"""The pipette on screen: one veil per monitor that catches the click, with the reticle and the loupe.

Each veil is nearly transparent (alpha 1, so that Windows sends it the clicks) and excluded from
screen capture, so neither it nor the loupe is ever part of the sample. The click is validated in
the native WM_LBUTTONDOWN message at the position the button went down, then the release is also
swallowed before the veils disappear: the window below receives neither.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QGuiApplication, QKeyEvent, QPainter, QPaintEvent, QPen, QScreen
from PySide6.QtWidgets import QWidget

from . import winapi
from .color import RGB, to_hex
from .geometry import Monitor, Sample, loupe_origin, monitor_at, sample_window, to_local
from .hotkey import Registrar
from .session import CaptureError, PickerSession

RADIUS = 7  # 15 x 15 pixels in the loupe
CELL = 9  # logical px per magnified pixel
LABEL_HEIGHT = 26
ESCAPE_HOTKEY_ID = 9
VEIL = QColor(0, 0, 0, 1)


@dataclass(frozen=True)
class Frame:
    sample: Sample
    cells: tuple[RGB | None, ...]

    @property
    def color(self) -> RGB:
        center = self.cells[len(self.cells) // 2]
        if center is None:
            raise CaptureError("Le pixel visé est hors des écrans.")
        return center


def grab(monitors: list[Monitor], x: int, y: int, capture: Callable[..., list[RGB]] = winapi.capture) -> Frame:
    sample = sample_window(monitors, x, y, RADIUS)
    if not sample.valid[len(sample.valid) // 2] or sample.capture is None:
        raise CaptureError("Le pixel visé est hors des écrans.")
    pixels = capture(sample.capture)
    rect, size = sample.capture, sample.size
    cells: list[RGB | None] = []
    for row in range(size):
        for column in range(size):
            px, py = x - RADIUS + column, y - RADIUS + row
            inside = rect.left <= px < rect.right and rect.top <= py < rect.bottom
            ok = inside and sample.valid[row * size + column]
            cells.append(pixels[(py - rect.top) * rect.width + (px - rect.left)] if ok else None)
    return Frame(sample, tuple(cells))


class Veil(QWidget):
    def __init__(self, pipette: Pipette, monitor: Monitor, screen: QScreen) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
        super().__init__(None, flags)
        self.pipette, self.monitor = pipette, monitor
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setAccessibleName("Pipette CoralPick : cliquez un pixel, Échap pour annuler")
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.frame: Frame | None = None
        self.cursor_at = (0.0, 0.0)
        self.drawn = QRect()

    def show_frame(self, frame: Frame | None, x: int = 0, y: int = 0) -> None:
        self.frame = frame
        if frame is not None:
            self.cursor_at = to_local(self.monitor, x, y)
        target = self._loupe_rect() if frame is not None else QRect()
        self.update(self.drawn.united(target))
        self.drawn = target

    def _loupe_rect(self) -> QRect:
        side = (2 * RADIUS + 1) * CELL if self.pipette.magnifier() else 0
        width, height = max(side, 120), side + LABEL_HEIGHT + (4 if side else 0)
        left, top = loupe_origin(self.cursor_at, (self.width(), self.height()), (width, height))
        return QRect(int(left), int(top), width, height).adjusted(-3, -3, 3, 3)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(event.rect(), VEIL)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        if self.frame is None:
            return
        area = self._loupe_rect().adjusted(3, 3, -3, -3)
        top = area.top()
        if self.pipette.magnifier():
            size = 2 * RADIUS + 1
            grid = QRect(area.left() + (area.width() - size * CELL) // 2, top, size * CELL, size * CELL)
            painter.fillRect(grid.adjusted(-2, -2, 2, 2), QColor("#00192D"))
            for index, cell in enumerate(self.frame.cells):
                rect = QRect(grid.left() + (index % size) * CELL, grid.top() + (index // size) * CELL, CELL, CELL)
                if cell is None:
                    painter.fillRect(rect, QBrush(QColor("#214967"), Qt.BrushStyle.BDiagPattern))
                else:
                    painter.fillRect(rect, QColor(*cell))
            center = QRect(grid.left() + RADIUS * CELL, grid.top() + RADIUS * CELL, CELL, CELL)
            painter.setPen(QPen(QColor(0, 0, 0), 1))
            painter.drawRect(center.adjusted(-1, -1, 0, 0))
            painter.setPen(QPen(QColor(255, 255, 255), 1))
            painter.drawRect(center.adjusted(-2, -2, 1, 1))
            painter.setPen(QPen(QColor("#27E0FF"), 2))
            painter.drawRect(QRectF(grid).adjusted(-1, -1, 1, 1))
            top = grid.bottom() + 5
        label = QRect(area.left(), top, area.width(), LABEL_HEIGHT)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#215777"), 1))
        painter.setBrush(QColor("#021426"))
        painter.drawRoundedRect(QRectF(label).adjusted(0.5, 0.5, -0.5, -0.5), 7, 7)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        swatch = QRect(label.left() + 6, label.top() + 6, LABEL_HEIGHT - 12, LABEL_HEIGHT - 12)
        painter.fillRect(swatch.adjusted(-1, -1, 1, 1), QColor("#acbce4"))
        painter.fillRect(swatch, QColor(*self.frame.color))
        painter.setPen(QColor("#E8EDFF"))
        font = QFont("Segoe UI")
        font.setPixelSize(14)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(label.adjusted(LABEL_HEIGHT, 0, 0, 0), Qt.AlignmentFlag.AlignCenter, to_hex(self.frame.color))

    def nativeEvent(self, event_type: object, message: object) -> tuple[bool, int]:
        msg = winapi.message(int(message))  # type: ignore[call-overload]
        if msg.message == winapi.WM_LBUTTONDOWN:
            self.pipette.pressed(msg.pt.x, msg.pt.y)
            return True, 0
        if msg.message == winapi.WM_LBUTTONUP:
            self.pipette.released()
            return True, 0
        return False, 0

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.pipette.cancel()


class Pipette:
    """Overlay and capture ports of the session; it captures only while a session is open."""

    def __init__(self, registrar: Registrar, magnifier: Callable[[], bool]) -> None:
        self.registrar, self.magnifier = registrar, magnifier
        self.session: PickerSession | None = None
        self.monitors: list[Monitor] = []
        self.veils: list[Veil] = []
        self.frozen = False
        self.button_down = False
        self.closing = False
        self._watching_screens = False
        self.timer = QTimer(interval=16)
        self.timer.timeout.connect(self._tick)
        self._fallback = QTimer(singleShot=True, interval=600)
        self._fallback.timeout.connect(self._destroy)

    # -- OverlayPort
    def open(self) -> None:
        self._destroy()
        self.monitors = winapi.monitors()
        if not self.monitors:
            raise CaptureError("Aucun écran n'a été trouvé.")
        self.frozen = self.button_down = self.closing = False
        screens = QGuiApplication.screens()
        for monitor in self.monitors:
            corner = QPoint(monitor.rect.left, monitor.rect.top)
            screen = next((s for s in screens if s.geometry().topLeft() == corner), None) or QGuiApplication.screenAt(
                corner
            )
            if screen is not None:
                self.veils.append(Veil(self, monitor, screen))
        for veil in self.veils:
            veil.show()
            if not winapi.exclude_from_capture(int(veil.winId())):
                self._destroy()
                raise CaptureError("Cette version de Windows ne permet pas d'exclure la pipette de la capture "
                                   "(Windows 10 version 2004 ou plus récente requise).")  # fmt: skip
        try:
            x, y = winapi.cursor_position()
            self._show(grab(self.monitors, x, y), x, y)
        except CaptureError:
            self._destroy()
            raise
        # Escape works even if another window keeps the keyboard focus; released in close().
        self.registrar.register(ESCAPE_HOTKEY_ID, 0, winapi.VK_ESCAPE)
        app = QGuiApplication.instance()
        if isinstance(app, QGuiApplication):
            app.screenAdded.connect(self._screens_changed)
            app.screenRemoved.connect(self._screens_changed)
            self._watching_screens = True
        target = self._veil_at(x, y)
        if target is not None:
            target.raise_()
            target.activateWindow()
        self.timer.start()

    def close(self) -> None:
        self.timer.stop()
        self.registrar.unregister(ESCAPE_HOTKEY_ID)
        app = QGuiApplication.instance()
        if isinstance(app, QGuiApplication) and self._watching_screens:
            self._watching_screens = False
            for signal in (app.screenAdded, app.screenRemoved):
                try:
                    signal.disconnect(self._screens_changed)
                except (RuntimeError, TypeError):
                    pass
        if self.button_down:
            self.closing = True  # wait for the release so that it does not reach the window below
            self._fallback.start()
        else:
            self._destroy()

    # -- CapturePort
    def sample(self, x: int, y: int) -> RGB:
        frame = grab(self.monitors, x, y)
        self.frozen = True  # the loupe keeps showing the validated pixels until the veils go
        self._show(frame, x, y)
        return frame.color

    # -- events
    def pressed(self, x: int, y: int) -> None:
        self.button_down = True
        if self.session is not None:
            self.session.click(x, y)

    def released(self) -> None:
        self.button_down = False
        if self.closing:
            self._destroy()

    def cancel(self) -> None:
        if self.session is not None:
            self.session.cancel()

    def hotkey(self, hotkey_id: int) -> bool:
        if hotkey_id != ESCAPE_HOTKEY_ID:
            return False
        self.cancel()
        return True

    def _screens_changed(self, _screen: QScreen) -> None:
        if self.session is not None:
            self.session.fail("La configuration des écrans a changé pendant la capture.")

    def _tick(self) -> None:
        if self.frozen:
            return
        try:
            x, y = winapi.cursor_position()
            frame = grab(self.monitors, x, y)
        except CaptureError as error:
            if self.session is not None:
                self.session.fail(str(error))
            return
        self._show(frame, x, y)

    def _veil_at(self, x: int, y: int) -> Veil | None:
        monitor = monitor_at(self.monitors, x, y)
        return next((veil for veil in self.veils if veil.monitor == monitor), None)

    def _show(self, frame: Frame, x: int, y: int) -> None:
        target = self._veil_at(x, y)
        for veil in self.veils:
            if veil is target:
                veil.show_frame(frame, x, y)
            elif veil.frame is not None:
                veil.show_frame(None)

    def _destroy(self) -> None:
        self._fallback.stop()
        self.closing = False
        for veil in self.veils:
            veil.close()
        self.veils = []
