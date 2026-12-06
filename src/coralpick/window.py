"""The CoralPick pop-up: selector, fields, actions and favorites, plus the settings dialog."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QColor,
    QKeyEvent,
    QKeySequence,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .color import ColorModel, parse_hex
from .favorites import SLOTS, Favorites
from .hotkey import DEFAULT_HOTKEY, display_hotkey

STEP, BIG_STEP = 0.01, 0.1


class SaturationValueSquare(QWidget):
    """Saturation left to right, brightness bottom to top, for the current hue."""

    changed = Signal(float, float)

    def __init__(self) -> None:
        super().__init__()
        self.hue, self.saturation, self.value = 0.0, 0.0, 0.0
        self.setFixedWidth(150)
        self.setMinimumHeight(134)  # grows to line the hue bar up with the copy buttons
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setAccessibleName("Saturation et luminosité")
        self.setAccessibleDescription("Flèches : ajuster ; Maj + flèches : pas de 10 %")

    def set_hsv(self, hue: float, saturation: float, value: float) -> None:
        self.hue, self.saturation, self.value = hue, saturation, value
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.fillRect(area, QColor.fromHsvF(self.hue, 1, 1))
        white = QLinearGradient(area.topLeft(), area.topRight())
        white.setColorAt(0, QColor(255, 255, 255))
        white.setColorAt(1, QColor(255, 255, 255, 0))
        painter.fillRect(area, white)
        black = QLinearGradient(area.topLeft(), area.bottomLeft())
        black.setColorAt(0, QColor(0, 0, 0, 0))
        black.setColorAt(1, QColor(0, 0, 0))
        painter.fillRect(area, black)
        painter.setPen(QPen(QColor(theme.CYAN if self.hasFocus() else "#214967"), 1))
        painter.drawRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5))
        center = QPointF(area.left() + self.saturation * area.width(), area.top() + (1 - self.value) * area.height())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(0, 0, 0), 3))
        painter.drawEllipse(center, 6, 6)
        painter.setPen(QPen(QColor(255, 255, 255), 1.5))
        painter.drawEllipse(center, 6, 6)

    def _pick(self, event: QMouseEvent) -> None:
        x, y = event.position().x() - 1, event.position().y() - 1
        self.changed.emit(min(max(x / (self.width() - 2), 0.0), 1.0), min(max(1 - y / (self.height() - 2), 0.0), 1.0))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self._pick(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._pick(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        step = BIG_STEP if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else STEP
        moves = {Qt.Key.Key_Left: (-step, 0), Qt.Key.Key_Right: (step, 0), Qt.Key.Key_Up: (0, step),
                 Qt.Key.Key_Down: (0, -step)}  # fmt: skip
        if event.key() not in moves:
            return super().keyPressEvent(event)
        ds, dv = moves[Qt.Key(event.key())]
        self.changed.emit(min(max(self.saturation + ds, 0.0), 1.0), min(max(self.value + dv, 0.0), 1.0))


class HueBar(QWidget):
    changed = Signal(float)

    def __init__(self) -> None:
        super().__init__()
        self.hue = 0.0
        self.setFixedSize(150, 16)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Teinte")
        self.setAccessibleDescription("Flèches gauche et droite : ajuster la teinte")

    def set_hue(self, hue: float) -> None:
        self.hue = hue
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        area = QRectF(self.rect()).adjusted(1, 3, -1, -3)
        gradient = QLinearGradient(area.topLeft(), area.topRight())
        for i in range(7):
            gradient.setColorAt(i / 6, QColor.fromHsvF((i / 6) % 1.0, 1, 1))
        painter.fillRect(area, gradient)
        painter.setPen(QPen(QColor(theme.CYAN if self.hasFocus() else "#214967"), 1))
        painter.drawRect(area.adjusted(-0.5, -0.5, 0.5, 0.5))
        x = area.left() + self.hue * area.width()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        handle = QRectF(x - 3, 0.5, 6, self.height() - 1)
        painter.setPen(QPen(QColor(0, 0, 0), 1))
        painter.setBrush(QColor(255, 255, 255))
        painter.drawRoundedRect(handle, 2, 2)

    def _pick(self, event: QMouseEvent) -> None:
        self.changed.emit(min(max((event.position().x() - 1) / (self.width() - 2), 0.0), 0.9999))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self._pick(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._pick(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        step = BIG_STEP if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else STEP / 3.6
        if event.key() == Qt.Key.Key_Left:
            self.changed.emit((self.hue - step) % 1.0)
        elif event.key() == Qt.Key.Key_Right:
            self.changed.emit((self.hue + step) % 1.0)
        else:
            super().keyPressEvent(event)


class Swatch(QWidget):
    """The active color, painted exactly, with a neutral outline only."""

    def __init__(self) -> None:
        super().__init__()
        self.color = QColor()
        self.setMinimumHeight(40)

    def set_color(self, hex_color: str) -> None:
        self.color = QColor(hex_color)
        self.setAccessibleName(f"Couleur active {hex_color}")
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(theme.LINE), 1))
        painter.setBrush(self.color)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)


class FavoriteSlot(QPushButton):
    removeRequested = Signal(int)

    def __init__(self, index: int) -> None:
        super().__init__()
        self.index = index
        self.setObjectName("slot")
        self.setFixedSize(32, 32)
        self.remove = QToolButton(self)
        self.remove.setObjectName("remove")
        self.remove.setIcon(theme.glyph("remove"))
        self.remove.setIconSize(QSize(10, 10))
        self.remove.setFixedSize(16, 16)
        self.remove.move(self.width() - 16, 0)
        self.remove.setAccessibleName(f"Retirer le favori {index + 1}")
        self.remove.setToolTip("Retirer ce favori")
        self.remove.clicked.connect(lambda: self.removeRequested.emit(self.index))
        self.remove.hide()

    def show_state(self, color: str | None, selected: bool) -> None:
        number = self.index + 1
        self.setText("" if color else "+")
        if selected:
            border, hover = f"2px solid {theme.CYAN}", f"2px solid {theme.CYAN}"
        elif color:
            border, hover = "1px solid #4a83a3", "1px solid #9fe8ff"
        else:
            border, hover = "1px dashed #2f6688", "1px solid #2aa6de"
        # The widget's own sheet wins over the application's, so hover and focus are restated here.
        self.setStyleSheet(
            f"QPushButton#slot {{ background: {color or theme.ABYSS}; border: {border}; }}"
            f"QPushButton#slot:hover {{ border: {hover}; {'' if color else 'background: #0e3a5c; color: #cfe4f3;'} }}"
            f"QPushButton#slot:focus {{ border: 2px solid {theme.CYAN}; }}"
        )
        self.remove.setVisible(selected and color is not None)
        if color:
            self.setAccessibleName(f"Favori {number} : {color}")
            self.setToolTip(f"{color} — Suppr pour retirer" if selected else color)
        else:
            self.setAccessibleName(f"Favori {number} vide : enregistrer la couleur active")
            self.setToolTip("Enregistrer la couleur active")

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self.text() == "":
            self.removeRequested.emit(self.index)
        else:
            super().keyPressEvent(event)


class MainWindow(QWidget):
    """Frameless pop-up with its own title bar. It also is the pipette's window port."""

    pickRequested = Signal()
    copyRequested = Signal(str)  # "hex" or "rgb"
    settingsRequested = Signal()
    pinToggled = Signal(bool)
    hideRequested = Signal()  # Esc: back to the notification area
    closeRequested = Signal()  # × and Alt+F4: tray or quit, as set in the settings
    favoritesChanged = Signal()
    paletteSaveRequested = Signal()
    paletteLoadRequested = Signal(str)
    paletteRenameRequested = Signal()
    paletteDeleteRequested = Signal()

    def __init__(self, model: ColorModel, favorites: Favorites, title_font: str, pinned: bool) -> None:
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.model, self.favorites = model, favorites
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("CoralPick")
        self.setWindowIcon(theme.app_icon())
        self._syncing = False
        self._exclude: Callable[[bool], object] = lambda excluded: None
        self._background = theme.background()
        self._scaled: tuple[tuple[int, int, float], QPixmap] | None = None

        root = QWidget(self)
        root.setObjectName("window")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(14, 8, 14, 12)
        layout.setSpacing(10)

        # Title bar: mascot, name, pin, settings, close.
        self.title_bar = QWidget()
        title = QHBoxLayout(self.title_bar)
        title.setContentsMargins(0, 0, 0, 0)
        title.setSpacing(4)
        mascot = QLabel()
        mascot.setPixmap(theme.app_icon().pixmap(QSize(22, 22)))
        mascot.setAccessibleName("Cory, mascotte de CoralPick")
        name = QLabel("CoralPick")
        name.setObjectName("title")
        self.pin = self._tool("pin", "Garder au premier plan")
        self.pin.setCheckable(True)
        self.pin.setChecked(pinned)
        self.pin.toggled.connect(self._pin_toggled)
        settings = self._tool("settings", "Paramètres")
        settings.clicked.connect(self.settingsRequested)
        close = self._tool("close", "Fermer")
        close.clicked.connect(self.closeRequested)
        title.addWidget(mascot)
        title.addSpacing(4)
        title.addWidget(name)
        title.addStretch()
        for button in (self.pin, settings, close):
            title.addWidget(button)
        layout.addWidget(self.title_bar)

        body = QHBoxLayout()
        body.setSpacing(14)
        selector = QVBoxLayout()
        selector.setSpacing(8)
        self.square = SaturationValueSquare()
        self.hue = HueBar()
        self.square.changed.connect(lambda s, v: self.model.set_hsv(self.model.hsv[0], s, v))
        self.hue.changed.connect(lambda h: self.model.set_hsv(h, *self.model.hsv[1:]))
        selector.addWidget(self.square, 1)
        selector.addWidget(self.hue)
        body.addLayout(selector)

        fields = QVBoxLayout()
        fields.setSpacing(8)
        self.swatch = Swatch()
        fields.addWidget(self.swatch)
        grid = QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(2)
        self.hex = QLineEdit()
        self.hex.setMaxLength(7)
        self.hex.setFixedWidth(92)
        self.hex.setAccessibleName("Code HEX")
        self.hex.setToolTip("Six chiffres hexadécimaux, avec ou sans #")
        self.hex.textEdited.connect(self.model.set_hex)
        self.hex.editingFinished.connect(lambda: self.hex.setText(self.model.hex))
        hex_label = self._field("HEX", self.hex)
        grid.addWidget(hex_label, 0, 0)
        grid.addWidget(self.hex, 1, 0, 1, 1)
        self.channels: list[QSpinBox] = []
        for i, (letter, name_text) in enumerate((("R", "Rouge"), ("V", "Vert"), ("B", "Bleu"))):
            box = QSpinBox()
            box.setRange(0, 255)
            box.setAccessibleName(f"{name_text} (0 à 255)")
            box.setFixedWidth(46)
            box.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.valueChanged.connect(lambda value, index=i: self._channel_changed(index, value))
            grid.addWidget(self._field(letter, box), 0, i + 1)
            grid.addWidget(box, 1, i + 1)
            self.channels.append(box)
        fields.addLayout(grid)
        pick = QPushButton("Prélever à l'écran")
        pick.setObjectName("primary")
        pick.setToolTip("Pipette : cliquez un pixel, Échap pour annuler")
        pick.clicked.connect(self.pickRequested)
        self.pick_button = pick
        copy_row = QHBoxLayout()
        copy_row.setSpacing(6)
        copy_hex = QPushButton("Copier HEX")
        copy_hex.setToolTip("Copie au format #RRGGBB")
        copy_hex.clicked.connect(lambda: self.copyRequested.emit("hex"))
        copy_rgb = QPushButton("Copier RVB")
        copy_rgb.setToolTip("Copie au format rgb(R, V, B)")
        copy_rgb.clicked.connect(lambda: self.copyRequested.emit("rgb"))
        copy_row.addWidget(copy_hex, 1)
        copy_row.addWidget(copy_rgb, 1)
        fields.addWidget(pick)
        fields.addLayout(copy_row)
        body.addLayout(fields, 1)
        layout.addLayout(body)

        palette = QFrame()
        palette.setObjectName("palette")
        band = QVBoxLayout(palette)
        band.setContentsMargins(7, 6, 7, 6)
        band.setSpacing(6)
        header = QHBoxLayout()
        header.setSpacing(6)
        palette_label = QLabel("Palette")
        palette_label.setObjectName("field")
        self.palette_menu = QMenu(self)
        self.palette_button = QPushButton()
        self.palette_button.setObjectName("paletteMenu")
        self.palette_button.setMenu(self.palette_menu)
        self.palette_menu.aboutToShow.connect(lambda: self.palette_menu.setMinimumWidth(self.palette_button.width()))
        palette_label.setBuddy(self.palette_button)
        self.save_palette = self._tool("save", "Enregistrer la palette")
        if self.save_palette.icon().isNull():
            # shortcut: system floppy until ReefKit has a save icon (assets/ASSETS.md), then drop this fallback.
            self.save_palette.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton))
        self.save_palette.clicked.connect(self.paletteSaveRequested)
        header.addWidget(palette_label)
        header.addWidget(self.palette_button, 1)
        header.addWidget(self.save_palette)
        band.addLayout(header)
        slots = QHBoxLayout()
        slots.setSpacing(0)
        band.addLayout(slots)
        self.slots: list[FavoriteSlot] = []
        for index in range(SLOTS):
            slot = FavoriteSlot(index)
            slot.clicked.connect(lambda _=False, i=index: self._slot_clicked(i))
            slot.removeRequested.connect(self._slot_removed)
            if index:
                slots.addStretch(1)  # spread the ten slots evenly over the row
            slots.addWidget(slot)
            self.slots.append(slot)
        layout.addWidget(palette)

        self.status = QLabel(" ")
        self.status.setObjectName("status")
        self.status.setAccessibleName("État")
        layout.addWidget(self.status)
        self._status_timer = QTimer(self, singleShot=True, interval=3500)
        self._status_timer.timeout.connect(lambda: self.status.setText(" "))

        self.model.subscribe(lambda _model: self._sync())
        self._sync()
        self.show_favorites()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, pinned)
        self.resize(self.sizeHint())
        self.pick_button.setFocus()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Sea floor scaled to cover the window (cached per size and DPI), under a night-blue veil that
        keeps text and controls readable. The #window frame then draws the border on top."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 12, 12)
        painter.setClipPath(clip)
        painter.fillRect(rect, QColor("#00192d"))
        if not self._background.isNull():
            ratio = self.devicePixelRatioF()
            key = (self.width(), self.height(), ratio)
            if self._scaled is None or self._scaled[0] != key:
                pixmap = self._background.scaled(
                    round(self.width() * ratio),
                    round(self.height() * ratio),
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
                pixmap.setDevicePixelRatio(ratio)
                self._scaled = (key, pixmap)
            pixmap = self._scaled[1]
            size = pixmap.deviceIndependentSize()
            painter.drawPixmap(QPointF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2), pixmap)
        veil = QLinearGradient(0, 0, 0, self.height())
        veil.setColorAt(0, QColor(0, 25, 45, 70))
        veil.setColorAt(0.6, QColor(0, 25, 45, 90))
        veil.setColorAt(1, QColor(0, 25, 45, 170))
        painter.fillRect(rect, veil)

    # -- construction helpers
    def _tool(self, kind: str, label: str) -> QToolButton:
        button = QToolButton()
        button.setIcon(theme.glyph(kind))
        button.setIconSize(QSize(16, 16))
        button.setAccessibleName(label)
        button.setToolTip(label)
        return button

    @staticmethod
    def _field(text: str, buddy: QWidget) -> QLabel:
        label = QLabel(text)
        label.setObjectName("field")
        label.setBuddy(buddy)
        return label

    # -- synchronisation: every control shows the model; the guard stops echoes
    def _sync(self) -> None:
        self._syncing = True
        try:
            h, s, v = self.model.hsv
            self.square.set_hsv(h, s, v)
            self.hue.set_hue(h)
            self.swatch.set_color(self.model.hex)
            if parse_hex(self.hex.text()) != self.model.rgb:  # leave a value being typed alone
                self.hex.setText(self.model.hex)
            for box, value in zip(self.channels, self.model.rgb, strict=True):
                box.setValue(value)
        finally:
            self._syncing = False

    def _channel_changed(self, index: int, value: int) -> None:
        if not self._syncing:
            self.model.set_channel(index, value)

    # -- favorites
    def _slot_clicked(self, index: int) -> None:
        color = self.favorites.click(index, self.model.hex)
        if color is not None:
            self.model.set_hex(color)
        self.show_favorites()
        self.favoritesChanged.emit()

    def _slot_removed(self, index: int) -> None:
        self.favorites.clear(index)
        self.show_favorites()
        self.slots[index].setFocus()
        self.favoritesChanged.emit()

    def show_favorites(self) -> None:
        for slot in self.slots:
            slot.show_state(self.favorites[slot.index], self.favorites.selected == slot.index)

    def show_palettes(self, names: list[str], current: str | None, unsaved: bool) -> None:
        """The drop-down: saved palettes (the loaded one checked), then rename and delete for the loaded one."""
        shown = current or "Non enregistrée"
        self.palette_button.setText(f"{shown} *" if unsaved and current else shown)
        state = " (modifiée, non enregistrée)" if unsaved and current else ""
        self.palette_button.setAccessibleName(f"Palette : {shown}{state}")
        self.palette_button.setToolTip(
            "Modifications non enregistrées : cliquez la disquette" if state else "Palettes enregistrées"
        )
        menu = self.palette_menu
        menu.clear()
        group = QActionGroup(menu)
        for name in names:
            action = QAction(name, menu, checkable=True, checked=name == current)
            action.triggered.connect(lambda _=False, n=name: self.paletteLoadRequested.emit(n))
            group.addAction(action)
            menu.addAction(action)
        if not names:
            menu.addAction("Aucune palette enregistrée").setEnabled(False)
        menu.addSeparator()
        for text, signal in (("Renommer…", self.paletteRenameRequested), ("Supprimer…", self.paletteDeleteRequested)):
            action = menu.addAction(text)
            action.setEnabled(current is not None)
            action.triggered.connect(signal)

    # -- feedback
    def show_status(self, text: str, error: bool = False) -> None:
        self.status.setProperty("error", error)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(text)
        self._status_timer.start()

    # -- title bar
    def _pin_toggled(self, pinned: bool) -> None:
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, pinned)
        if visible:
            self.show()
        self.pinToggled.emit(pinned)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and event.position().y() < self.title_bar.geometry().bottom() + 8
        ):
            handle = self.windowHandle()
            if handle is not None:
                handle.startSystemMove()

    def closeEvent(self, event: QCloseEvent) -> None:
        # Alt+F4 behaves like the close button; the application decides whether to hide or quit.
        event.ignore()
        self.closeRequested.emit()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hideRequested.emit()
        else:
            super().keyPressEvent(event)

    # -- WindowPort of the pipette session
    def set_capture_exclusion(self, exclude: Callable[[bool], object]) -> None:
        self._exclude = exclude

    def snapshot(self) -> object:
        return (self.isVisible(), self.isMinimized())

    def hide_for_capture(self) -> None:
        self._exclude(True)  # in case the window is still on screen for a frame
        self.hide()

    def restore(self, state: object) -> None:
        visible, minimized = state if isinstance(state, tuple) else (False, False)
        self._exclude(False)
        if minimized:
            self.showMinimized()
        elif visible:
            self.bring_to_front()

    def show_result(self) -> None:
        self._exclude(False)
        self.bring_to_front()

    def bring_to_front(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()


class SettingsDialog(QDialog):
    def __init__(
        self,
        parent: QWidget,
        hotkey: str,
        apply_hotkey: Callable[[str], str | None],
        autostart: bool,
        set_autostart: Callable[[bool], str | None],
        magnifier: bool,
        set_magnifier: Callable[[bool], None],
        close_to_tray: bool,
        set_close_to_tray: Callable[[bool], None],
    ) -> None:
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.WindowCloseButtonHint)
        self.setWindowTitle("Paramètres de CoralPick")
        self._apply_hotkey, self._set_autostart = apply_hotkey, set_autostart
        self._hotkey = hotkey
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        label = QLabel("Raccourci de la pipette")
        self.sequence = QKeySequenceEdit(QKeySequence(hotkey))
        self.sequence.setMaximumSequenceLength(1)
        self.sequence.setAccessibleName("Raccourci de la pipette")
        self.sequence.setToolTip("Cliquez puis appuyez sur la combinaison voulue")
        label.setBuddy(self.sequence)
        self.sequence.editingFinished.connect(self._sequence_finished)
        reset = QPushButton("Réinitialiser")
        reset.setToolTip(f"Revenir à {display_hotkey(DEFAULT_HOTKEY)}")
        reset.clicked.connect(lambda: self._try_hotkey(DEFAULT_HOTKEY))
        row = QHBoxLayout()
        row.addWidget(self.sequence, 1)
        row.addWidget(reset)
        self.error = QLabel("")
        self.error.setObjectName("error")
        self.error.setWordWrap(True)
        self.error.setAccessibleName("Erreur du raccourci")
        layout.addWidget(label)
        layout.addLayout(row)
        layout.addWidget(self.error)

        self.autostart = QCheckBox("Lancer au démarrage de Windows")
        self.autostart.setChecked(autostart)
        self.autostart.toggled.connect(self._autostart_toggled)
        self.magnifier = QCheckBox("Afficher la loupe")
        self.magnifier.setChecked(magnifier)
        self.magnifier.toggled.connect(set_magnifier)
        self.close_to_tray = QCheckBox("Garder dans la zone de notification à la fermeture")
        self.close_to_tray.setToolTip("Décoché, le × et Alt + F4 quittent CoralPick et libèrent le raccourci")
        self.close_to_tray.setChecked(close_to_tray)
        self.close_to_tray.toggled.connect(set_close_to_tray)
        layout.addWidget(self.autostart)
        layout.addWidget(self.magnifier)
        layout.addWidget(self.close_to_tray)
        close = QPushButton("Fermer")
        close.setObjectName("action")
        close.clicked.connect(self.accept)
        footer = QHBoxLayout()
        footer.addStretch()
        footer.addWidget(close)
        layout.addSpacing(6)
        layout.addLayout(footer)
        self.setMinimumWidth(360)

    def _sequence_finished(self) -> None:
        text = self.sequence.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
        if text:
            self._try_hotkey(text)
        else:
            self.sequence.setKeySequence(QKeySequence(self._hotkey))

    def _try_hotkey(self, text: str) -> None:
        error = self._apply_hotkey(text)
        if error is None:
            self._hotkey = text
            self.error.setText("")
        else:
            self.error.setText(f"{error} Le raccourci {display_hotkey(self._hotkey)} est conservé.")
        self.sequence.setKeySequence(QKeySequence(self._hotkey))

    def _autostart_toggled(self, enabled: bool) -> None:
        error = self._set_autostart(enabled)
        if error is not None:
            self.error.setText(error)
            self.autostart.blockSignals(True)
            self.autostart.setChecked(not enabled)
            self.autostart.blockSignals(False)
