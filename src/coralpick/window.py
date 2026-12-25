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
    QComboBox,
    QDialog,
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
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .color import ColorModel, parse_hex
from .favorites import SLOTS, Favorites
from .harmonies import harmonies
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


class ColorSlot(QPushButton):
    """A 32 px color cell, shared by the Palette, Historique and Harmonies tabs. An empty cell is dashed."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("slot")
        self.setFixedSize(32, 32)
        self.color: str | None = None
        self._shown: tuple[object, ...] = ()

    def show_color(self, color: str | None, name: str, tooltip: str, selected: bool = False, empty: str = "") -> None:
        if self._shown == (color, name, tooltip, selected, empty):
            return  # restyling is the costly part, and harmonies refresh while the picker is dragged
        self._shown = (color, name, tooltip, selected, empty)
        self.color = color
        self.setText("" if color else empty)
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
            f"QPushButton#slot:disabled {{ border: 1px dashed #2f6688; background: {theme.ABYSS}; }}"
        )
        self.setAccessibleName(name)
        self.setToolTip(tooltip)


class FavoriteSlot(ColorSlot):
    removeRequested = Signal(int)

    def __init__(self, index: int) -> None:
        super().__init__()
        self.index = index
        self.remove = QToolButton(self)
        self.remove.setObjectName("remove")
        self.remove.setIcon(theme.glyph("remove"))
        self.remove.setIconSize(QSize(8, 8))
        self.remove.setFixedSize(14, 14)
        self.remove.move(self.width() - 15, 1)
        self.remove.setAccessibleName(f"Retirer le favori {index + 1}")
        self.remove.setToolTip("Retirer ce favori (Suppr)")
        self.remove.clicked.connect(lambda: self.removeRequested.emit(self.index))
        self.remove.hide()

    def show_state(self, color: str | None, selected: bool) -> None:
        number = self.index + 1
        if color:
            name, tooltip = f"Favori {number} : {color}", f"{color} — Suppr pour retirer" if selected else color
        else:
            name, tooltip = f"Favori {number} vide : enregistrer la couleur active", "Enregistrer la couleur active"
        self.show_color(color, name, tooltip, selected, empty="+")
        self.remove.setVisible(selected and color is not None)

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
    historyClearRequested = Signal()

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

        # Title bar: mascot, name, pin, settings, minimize, close.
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
        minimize = self._tool("minimize", "Réduire")
        minimize.clicked.connect(self.showMinimized)
        close = self._tool("close", "Fermer")
        close.clicked.connect(self.closeRequested)
        title.addWidget(mascot)
        title.addSpacing(4)
        title.addWidget(name)
        title.addStretch()
        for button in (self.pin, settings, minimize, close):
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
        self.copy_buttons = {"hex": copy_hex, "rgb": copy_rgb}
        self._copy_labels = {"hex": "Copier HEX", "rgb": "Copier RVB"}
        self._flash_timer = QTimer(self, singleShot=True, interval=1500)
        self._flash_timer.timeout.connect(self._end_flash)
        fields.addWidget(pick)
        fields.addLayout(copy_row)
        body.addLayout(fields, 1)
        layout.addLayout(body)

        self.palette_menu = QMenu(self)
        self.palette_button = QPushButton()
        self.palette_button.setObjectName("paletteMenu")
        self.palette_button.setMenu(self.palette_menu)
        # Ignored: a long palette name (up to 40 characters) is cut, it never widens the window.
        self.palette_button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.palette_menu.aboutToShow.connect(lambda: self.palette_menu.setMinimumWidth(self.palette_button.width()))
        self.save_palette = self._tool("save", "Enregistrer la palette")
        if self.save_palette.icon().isNull():
            # shortcut: system floppy until ReefKit has a save icon (assets/ASSETS.md), then drop this fallback.
            self.save_palette.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton))
        self.save_palette.clicked.connect(self.paletteSaveRequested)
        self.slots = [FavoriteSlot(index) for index in range(SLOTS)]
        for slot in self.slots:
            slot.clicked.connect(lambda _=False, i=slot.index: self._slot_clicked(i))
            slot.removeRequested.connect(self._slot_removed)

        self.history_label = self._muted("")
        self.clear_history = QPushButton("Vider")
        self.clear_history.setObjectName("link")
        self.clear_history.setToolTip("Vider l'historique des prélèvements")
        self.clear_history.setAccessibleName("Vider l'historique")
        self.clear_history.clicked.connect(self.historyClearRequested)
        self.history_slots = [ColorSlot() for _ in range(SLOTS)]
        self.harmony_label = self._muted("")
        self.harmony_slots = [ColorSlot() for _ in range(SLOTS)]
        for cell in (*self.history_slots, *self.harmony_slots):
            cell.clicked.connect(lambda _=False, c=cell: self._color_clicked(c))
        self._harmonies: list[tuple[str, str]] = []
        self._keep_harmonies = False

        self.tabs = QTabWidget()
        self.tabs.setObjectName("tabs")
        self.tabs.addTab(self._tab_page([self.palette_button, self.save_palette], self.slots), "Palette")
        self.tabs.addTab(
            self._tab_page([self.history_label, None, self.clear_history], self.history_slots), "Historique"
        )
        self.tabs.addTab(self._tab_page([self.harmony_label], self.harmony_slots), "Harmonies")
        self.tabs.currentChanged.connect(lambda _index: self._show_harmonies())
        layout.addWidget(self.tabs)

        self.status = QLabel(" ")
        self.status.setObjectName("status")
        self.status.setAccessibleName("État")
        # Ignored: a long message must never widen the window (it would not shrink back); it is elided instead.
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(self.status)
        self._status_timer = QTimer(self, singleShot=True, interval=3500)
        self._status_timer.timeout.connect(lambda: self.status.setText(" "))

        self.model.subscribe(lambda _model: self._sync())
        self.model.subscribe(lambda _model: self._show_harmonies())
        self._sync()
        self.show_favorites()
        self.show_history([], True)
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
    def _muted(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("muted")
        return label

    @staticmethod
    def _tab_page(header: list[QWidget | None], cells: list[ColorSlot] | list[FavoriteSlot]) -> QWidget:
        """Same layout for the three tabs: a 28 px header (None = spring) over ten evenly spread cells."""
        page = QWidget()
        page.setObjectName("tabPage")
        column = QVBoxLayout(page)
        column.setContentsMargins(7, 6, 7, 7)
        column.setSpacing(6)
        top = QWidget()
        top.setFixedHeight(28)
        row = QHBoxLayout(top)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        for widget in header:
            if widget is None:
                row.addStretch(1)
            else:
                row.addWidget(widget, 1 if widget.objectName() == "paletteMenu" else 0)
        column.addWidget(top)
        cells_row = QHBoxLayout()
        cells_row.setSpacing(0)
        for index, cell in enumerate(cells):
            if index:
                cells_row.addStretch(1)
            cells_row.addWidget(cell)
        column.addLayout(cells_row)
        return page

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

    # -- history and harmonies: a click only selects the color (no history entry, no copy)
    def show_history(self, colors: list[str], enabled: bool) -> None:
        for index, cell in enumerate(self.history_slots):
            color = colors[index] if index < len(colors) else None
            cell.setEnabled(color is not None)
            name = f"Historique {index + 1} : {color}" if color else ""
            cell.show_color(color, name, color or "", color == self.model.hex)
        self.clear_history.setVisible(bool(colors))
        if not enabled:
            text = "Enregistrement désactivé (paramètres)"
        else:
            text = "Dernières couleurs prélevées" if colors else "Aucun prélèvement pour l'instant"
        self.history_label.setText(text)

    def _color_clicked(self, cell: ColorSlot) -> None:
        if cell.color is None:
            return
        self._keep_harmonies = cell in self.harmony_slots  # selecting a harmony keeps the set on screen
        try:
            self.model.set_hex(cell.color)
        finally:
            self._keep_harmonies = False

    def _show_harmonies(self) -> None:
        """Recomputed from the active color while the tab is shown; the cell of the active color is outlined."""
        if not self._keep_harmonies and self.tabs.currentIndex() == 2:
            self._harmonies = harmonies(self.model.rgb)
            self.harmony_label.setText(f"Harmonies de {self.model.hex}")
        for index, cell in enumerate(self.harmony_slots):
            color, label = self._harmonies[index] if index < len(self._harmonies) else (None, "")
            cell.setEnabled(color is not None)
            name = f"{label} : {color}" if color else ""
            cell.show_color(color, name, f"{color} — {label}" if color else "", color == self.model.hex)
        for cell in self.history_slots:
            if cell.color:
                cell.show_color(cell.color, cell.accessibleName(), cell.toolTip(), cell.color == self.model.hex)

    # -- feedback
    def flash_copied(self, kind: str) -> None:
        """The copy button reads "HEX copié" or "RVB copié" for a moment, then its usual label again."""
        self._end_flash()
        self.copy_buttons[kind].setText("HEX copié" if kind == "hex" else "RVB copié")
        self._flash_timer.start()

    def _end_flash(self) -> None:
        for kind, button in self.copy_buttons.items():
            button.setText(self._copy_labels[kind])

    def show_status(self, text: str, error: bool = False) -> None:
        self.status.setProperty("error", error)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        shown = self.status.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, max(self.status.width(), 200))
        self.status.setText(shown)
        self.status.setToolTip(text if shown != text else "")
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
        options: list[tuple[str, str, bool, Callable[[bool], None]]],
        auto_copy: bool,
        copy_format: str,
        set_auto_copy: Callable[[bool, str], None],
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
        layout.addWidget(self.autostart)
        self.options: list[QCheckBox] = []
        for text, tooltip, checked, setter in options:  # plain on/off preferences
            box = QCheckBox(text)
            box.setToolTip(tooltip)
            box.setChecked(checked)
            box.toggled.connect(setter)
            layout.addWidget(box)
            self.options.append(box)
        self.auto_copy = QCheckBox("Copier automatiquement après prélèvement")
        self.auto_copy.setToolTip("Chaque couleur prélevée avec la pipette ou le raccourci est copiée dans ce format")
        self.auto_copy.setChecked(auto_copy)
        self.copy_format = QComboBox()
        self.copy_format.addItem("HEX", "hex")
        self.copy_format.addItem("RVB", "rgb")
        self.copy_format.setCurrentIndex(1 if copy_format == "rgb" else 0)
        self.copy_format.setAccessibleName("Format de la copie automatique")
        self.copy_format.setEnabled(auto_copy)
        self.auto_copy.toggled.connect(self.copy_format.setEnabled)
        self.auto_copy.toggled.connect(lambda on: set_auto_copy(on, self.copy_format.currentData()))
        self.copy_format.currentIndexChanged.connect(
            lambda _index: set_auto_copy(self.auto_copy.isChecked(), self.copy_format.currentData())
        )
        copy_row = QHBoxLayout()
        copy_row.addWidget(self.auto_copy)
        copy_row.addWidget(self.copy_format)
        copy_row.addStretch()
        layout.addLayout(copy_row)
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
