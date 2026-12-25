"""ReefKit look (Reef design tokens 0.2.0-draft, as in Shrimp'It): night blue, cyan actions and focus,
copper glyphs. Colors that the user picks are always painted as they are, never tinted."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QFontDatabase, QIcon, QPixmap

ASSETS = Path(__file__).resolve().parent / "assets"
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


def glyph(kind: str) -> QIcon:
    """ReefKit's own pixel-art icons (assets/icons, see assets/ASSETS.md): settings, pin, minimize and close.
    The pin keeps one image; its pinned state is the checked button. Removing a favorite uses the cross."""
    path = ASSETS / "icons" / f"{'close' if kind == 'remove' else kind}.png"
    return QIcon(str(path)) if path.is_file() else QIcon()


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
    QTabWidget#tabs::pane {{ background: rgba(4, 24, 42, 185); border: 1px solid rgba(31, 84, 112, 190); border-radius: 10px; border-top-left-radius: 0; top: -1px; }}
    QTabWidget#tabs::tab-bar {{ left: 0; }}
    QWidget#tabPage {{ background: transparent; }}
    QTabBar::tab {{ width: 92px; padding: 4px 0; margin-right: 3px; color: #9fbfd4; font-size: 13px; background: rgba(8, 45, 77, 170); border: 1px solid rgba(31, 84, 112, 190); border-bottom: none; border-top-left-radius: 7px; border-top-right-radius: 7px; }}
    QTabBar::tab:hover {{ color: {TEXT}; background: rgba(18, 58, 80, 210); }}
    QTabBar::tab:selected {{ color: {TEXT}; font-weight: 600; background: rgba(4, 24, 42, 185); border-color: rgba(31, 84, 112, 190); }}
    QTabBar::tab:focus {{ border-color: {CYAN}; }}
    QPushButton#link {{ background: transparent; border: 1px solid transparent; color: #9fbfd4; padding: 0 6px; min-height: 24px; font-size: 13px; }}
    QPushButton#link:hover {{ color: {TEXT}; text-decoration: underline; }}
    QPushButton#link:focus {{ border: 1px solid {CYAN}; }}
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
    QToolButton#remove {{ background: rgba(8, 45, 77, 235); border: 1px solid rgba(224, 242, 252, 150); border-radius: 7px; padding: 0; }}
    QToolButton#remove:hover, QToolButton#remove:focus {{ background: #0e3a5c; border-color: {CYAN}; }}
    QPushButton#paletteMenu {{ background: {ABYSS}; text-align: left; padding-left: 10px; padding-right: 10px; min-height: 26px; }}
    QPushButton#paletteMenu::menu-indicator {{ subcontrol-origin: padding; subcontrol-position: right center; right: 8px; }}
    QPushButton#slot {{ padding: 0; min-height: 0; border-radius: 7px; font-size: 16px; color: #8fb3cc; }}
    QLineEdit, QSpinBox, QKeySequenceEdit {{ background: {ABYSS}; border: 1px solid {LINE}; border-radius: 8px; padding: 0 7px; min-height: 30px; selection-background-color: #087cac; }}
    QLineEdit:hover, QSpinBox:hover {{ border-color: #2f7396; }}
    QSpinBox::up-button, QSpinBox::down-button {{ width: 0; }}
    QCheckBox {{ spacing: 8px; border: 1px solid transparent; border-radius: 5px; padding: 2px; }}
    QCheckBox::indicator {{ width: 18px; height: 18px; border: 1px solid #214967; border-radius: 5px; background: #102b48; }}
    QCheckBox::indicator:hover {{ border-color: #23caec; }}
    QCheckBox::indicator:checked {{ background: #16c7ea; border-color: #27e0ff; image: url("{(ASSETS / "icons" / "check.png").as_posix()}"); }}
    QCheckBox::indicator:focus {{ width: 16px; height: 16px; border: 2px solid #27e0ff; }}
    QCheckBox::indicator:checked:focus {{ border-color: #e8edff; }}
    QCheckBox::indicator:disabled {{ background: #14354d; border-color: #204762; }}
    QCheckBox::indicator:checked:disabled {{ background: #7b92ad; }}
    QMenu {{ background: {ABYSS}; border: 1px solid {LINE}; padding: 4px; }}
    QMenu::item {{ padding: 6px 18px 6px 28px; border-radius: 6px; }}
    QMenu::item:selected {{ background: #0e4a6e; color: {TEXT}; }}
    QMenu::item:disabled {{ color: #6f8aa3; }}
    QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 8px; }}
    QMenu::indicator {{ width: 12px; height: 12px; left: 9px; }}
    QToolTip {{ background: #08253d; color: #d8eeff; border: 1px solid #2d718b; }}
    """
