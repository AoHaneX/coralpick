"""Start CoralPick: ``python -m coralpick [--background]``; ``--self-test REPORT`` checks a build;
``--api REQUEST RESPONSE`` answers one request from an AI assistant (ReefKit Tools)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import traceback
from pathlib import Path


def instance_name(data_directory: Path) -> str:
    # One instance per user profile; a sandboxed profile (build smoke test) gets its own.
    digest = hashlib.sha256(str(data_directory).lower().encode("utf-8")).hexdigest()[:16]
    return f"BlueShrimp.CoralPick.{digest}"


def _check(condition: bool, failure: str) -> None:
    if not condition:
        raise RuntimeError(failure)


def self_test(report: Path) -> int:
    """Check, without touching the real profile, that a build has its code, Qt and its resources."""
    lines: list[str] = []
    try:
        from PySide6.QtGui import QImageReader
        from PySide6.QtWidgets import QApplication

        from . import __version__, agent, theme, winapi
        from .color import ColorModel
        from .favorites import Favorites
        from .settings import Settings, SettingsStore
        from .window import MainWindow

        _app = QApplication.instance() or QApplication(["coralpick"])
        lines.append(f"CoralPick {__version__}")
        _check(
            not theme.app_icon().isNull()
            and all(not theme.glyph(kind).isNull() for kind in ("settings", "pin", "minimize", "close")),
            "icônes introuvables",
        )
        _check(not theme.background().isNull(), "fond introuvable (module d'image WebP de Qt ?)")
        font = theme.title_font()
        _check(font != "Consolas", "police Chakra Petch introuvable")
        lines.append(f"Police du titre : {font}")
        formats = {bytes(f.data()).decode() for f in QImageReader.supportedImageFormats()}
        _check({"png", "jpg", "webp"} <= formats, "formats d'image manquants")
        marker = json.loads((theme.ASSETS / "agent.json").read_text(encoding="utf-8"))
        _check(marker == {"api": agent.API_VERSION, "version": __version__}, "interface assistant")
        with tempfile.TemporaryDirectory() as folder:
            store = SettingsStore(Path(folder) / "settings.json")
            store.save(Settings(color="#12AB34", favorites=["#000000"]))
            _check(store.load().color == "#12AB34", "préférences illisibles")
        model = ColorModel((18, 171, 52))
        window = MainWindow(model, Favorites(), font, False)
        window.hex.setText("#FFFFFF")
        window.hex.textEdited.emit("#FFFFFF")
        _check(window.channels[0].value() == 255, "synchronisation des champs")
        lines.append(f"Fenêtre : {window.sizeHint().width()} x {window.sizeHint().height()}")
        lines.append(f"Écrans détectés : {len(winapi.monitors())}")
        lines.append("OK")
        code = 0
    except Exception:  # noqa: BLE001 - the report must say what failed
        lines.append(traceback.format_exc())
        code = 1
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return code


def notify_running_instance(name: str, background: bool) -> None:
    from PySide6.QtNetwork import QLocalSocket

    socket = QLocalSocket()
    socket.connectToServer(name)
    if socket.waitForConnected(1500):
        socket.write(b"background" if background else b"show")
        socket.waitForBytesWritten(1000)
        socket.disconnectFromServer()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="coralpick", description="Pipette de couleurs à l'écran")
    parser.add_argument("--background", action="store_true", help="démarrer dans la zone de notification")
    parser.add_argument("--self-test", metavar="REPORT", type=Path, help="vérifier l'installation puis quitter")
    parser.add_argument("--api", nargs=2, metavar=("REQUEST", "RESPONSE"), type=Path,
                        help="répondre à une demande d'assistant (JSON) puis quitter")  # fmt: skip
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.self_test:
        return self_test(args.self_test)
    if args.api:
        from . import bridge

        return bridge.run(*args.api)

    from PySide6.QtWidgets import QApplication

    from . import theme, winapi
    from .app import CoralPickApp
    from .autostart import WindowsRunKey
    from .settings import SettingsStore

    winapi.set_app_id("BlueShrimp.CoralPick")
    qapp = QApplication(sys.argv[:1])
    qapp.setApplicationName("CoralPick")
    qapp.setQuitOnLastWindowClosed(False)
    qapp.setWindowIcon(theme.app_icon())
    qapp.setStyleSheet(theme.stylesheet(theme.title_font()))
    store = SettingsStore()
    name = instance_name(store.path.parent)
    if not winapi.claim_single_instance("Local\\" + name):
        notify_running_instance(name, args.background)
        return 0
    _app = CoralPickApp(qapp, store, WindowsRunKey(), winapi.HotkeyRegistrar(), name, args.background)
    return qapp.exec()


if __name__ == "__main__":
    raise SystemExit(main())
