"""ReefKit look (Reef design tokens 0.2.0-draft, as in Shrimp'It): night blue, cyan actions and focus,
copper glyphs. Colors that the user picks are always painted as they are, never tinted."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFontDatabase, QIcon, QPainter, QPainterPath, QPen, QPixmap

ASSETS = Path(__file__).resolve().parent / "assets"
COPPER = "#CE9258"  # metal: glyphs, 5.3:1 on abyssal blue
CYAN = "#27E0FF"  # border.focus
ABYSS = "#082D4D"  # fields and empty favorites
SURFACE = "#123A50"  # secondary buttons
ACTION = "#078BCE"  # primary action edge and hover; the fill is darker for 5:1 white text
LINE = "#1F5470"  # quiet borders
TEXT = "#E0F2FC"


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 20, 24, 32, 48, 64, 128):
        icon.addFile(str(ASSETS / "branding" / f"icon-{size}.png"))
    icon.addFile(str(ASSETS / "branding" / "cory.png"))
    return icon


def background() -> QPixmap:
    """Sea floor painted behind the pop-up (assets/backgrounds, see assets/ASSETS.md); null if missing."""
    return QPixmap(str(ASSETS / "backgrounds" / "ocean.webp"))


def title_font() -> str:
    font_id = QFontDatabase.addApplicationFont(str(ASSETS / "fonts" / "chakra-petch-bold.ttf"))
    families = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
    return families[0] if families else "Consolas"


def glyph(kind: str, color: str = COPPER) -> QIcon:
    """ReefKit's own icon when the suite has one (settings); otherwise a small copper line icon,
    drawn at 4x then scaled by Qt. Pin, close and remove have no suite icon yet (see assets/ASSETS.md)."""
    if kind == "settings":
        return QIcon(str(ASSETS / "icons" / "settings.png"))
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    if kind == "close":
        painter.drawLine(18, 18, 46, 46)
        painter.drawLine(46, 18, 18, 46)
    elif kind in ("pin", "pinned"):
        painter.translate(32, 32)
        painter.rotate(0 if kind == "pinned" else 40)
        head = QPainterPath()
        head.addRoundedRect(QRectF(-11, -26, 22, 18), 4, 4)
        if kind == "pinned":
            painter.fillPath(head, QColor(color))
        painter.drawPath(head)
        painter.drawLine(-17, -6, 17, -6)
        painter.drawLine(0, -6, 0, 26)
    elif kind == "remove":
        painter.setPen(QPen(QColor("#001A2A"), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(20, 20, 44, 44)
        painter.drawLine(44, 20, 20, 44)
    painter.end()
    return QIcon(pixmap)


def stylesheet(font: str) -> str:
    return f"""
    QWidget {{ color: {TEXT}; font-family: 'Segoe UI'; font-size: 14px; }}
    QWidget#window {{ background: transparent; border: 1px solid {LINE}; border-radius: 12px; }}
    QDialog {{ background: #061d30; }}
    QLabel {{ background: transparent; }}
    QLabel#title {{ font-family: '{font}'; font-size: 19px; font-weight: bold; color: {TEXT}; }}
    QLabel#muted {{ color: #acbce4; }}
    QLabel#field {{ color: #cfe4f3; font-size: 12px; font-weight: 600; padding-left: 2px; }}
    QLabel#status {{ color: #21dafa; font-weight: 600; padding-left: 2px; }}
    QLabel#status[error="true"] {{ color: #ffb3bd; }}
    QLabel#error {{ color: #ffb3bd; }}
    QFrame#palette {{ background: rgba(4, 24, 42, 175); border: 1px solid rgba(31, 84, 112, 190); border-radius: 10px; }}
    QPushButton {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; padding: 0 12px; min-height: 32px; }}
    QPushButton:hover {{ background: #184a66; border-color: #2f7396; }}
    QPushButton:pressed {{ background: #0d3045; }}
    QPushButton:focus, QLineEdit:focus, QSpinBox:focus, QKeySequenceEdit:focus, QCheckBox:focus {{ border: 1px solid {CYAN}; }}
    QPushButton#primary {{ background: #0676b0; color: #ffffff; border: 1px solid {ACTION}; font-weight: 600; min-height: 34px; }}
    QPushButton#primary:hover {{ background: #0780c0; border-color: #2aa6de; }}
    QPushButton#primary:pressed {{ background: #05669a; border-color: #0676b0; }}
    QPushButton#primary:focus {{ border: 1px solid #9fe8ff; }}
    QPushButton#action {{ background: #0676b0; color: #ffffff; border: 1px solid {ACTION}; font-weight: 600; }}
    QPushButton#action:hover {{ background: #0780c0; }}
    QPushButton#action:focus {{ border: 1px solid #9fe8ff; }}
    QPushButton:disabled, QPushButton#primary:disabled {{ background: #14354d; color: #7b92ad; border-color: #204762; }}
    QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 7px; padding: 3px; }}
    QToolButton:hover {{ background: rgba(18, 58, 80, 210); border-color: {LINE}; }}
    QToolButton:checked {{ background: #0b3e5e; border-color: #2aa6de; }}
    QToolButton:focus {{ border: 1px solid {CYAN}; }}
    QToolButton#remove {{ background: {TEXT}; border: 1px solid #001a2a; border-radius: 8px; padding: 0; }}
    QToolButton#remove:hover, QToolButton#remove:focus {{ background: {CYAN}; }}
    QPushButton#slot {{ padding: 0; min-height: 0; border-radius: 7px; font-size: 16px; color: #8fb3cc; }}
    QLineEdit, QSpinBox, QKeySequenceEdit {{ background: {ABYSS}; border: 1px solid {LINE}; border-radius: 8px; padding: 0 7px; min-height: 30px; selection-background-color: #087cac; }}
    QLineEdit:hover, QSpinBox:hover {{ border-color: #2f7396; }}
    QSpinBox::up-button, QSpinBox::down-button {{ width: 0; }}
    QCheckBox {{ spacing: 8px; border: 1px solid transparent; border-radius: 5px; padding: 2px; }}
    QMenu {{ background: #09243d; border: 1px solid {LINE}; }}
    QMenu::item {{ padding: 6px 18px; }}
    QMenu::item:selected {{ background: #126184; }}
    QToolTip {{ background: #08253d; color: #d8eeff; border: 1px solid #2d718b; }}
    """
