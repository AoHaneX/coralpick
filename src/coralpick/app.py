"""Wiring: settings, window, pipette, global shortcut, notification area and single instance."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QAbstractNativeEventFilter, QByteArray, QObject, QTimer
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import QApplication, QInputDialog, QMenu, QMessageBox, QSystemTrayIcon

from . import agent, bridge, theme, winapi
from .autostart import Autostart, RunKey, current_command
from .color import ColorModel, parse_hex, to_rgb_text
from .favorites import Favorites, remember
from .hotkey import HotkeyError, HotkeyManager, Registrar, display_hotkey
from .overlay import ESCAPE_HOTKEY_ID, Pipette
from .palettes import MAX_NAME, Palettes, clean_name
from .session import ClipboardError, Outcome, PickerSession
from .settings import Settings, SettingsStore
from .window import MainWindow, SettingsDialog


class QtClipboard:
    def set_text(self, text: str) -> None:
        clipboard = QGuiApplication.clipboard()
        clipboard.setText(text)
        # Qt reports no error, but it only owns the clipboard if Windows accepted the data.
        if not clipboard.ownsClipboard():
            raise ClipboardError(text)


class HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, app: CoralPickApp) -> None:
        super().__init__()
        self.app = app

    def nativeEventFilter(self, event_type: QByteArray | bytes, message: int) -> tuple[bool, int]:  # type: ignore[override]
        msg = winapi.message(int(message))
        if msg.message == winapi.WM_HOTKEY:
            self.app.hotkey_pressed(int(msg.wParam))
            return True, 0
        return False, 0


def _load(store: SettingsStore) -> Settings:
    """Wait for an assistant's write in progress, so that the window does not start from older data."""
    directory: Path = store.path.parent
    if not directory.is_dir():
        return store.load()
    try:
        with bridge.data_lock(directory):
            return store.load()
    except agent.AgentError:
        return store.load()


class CoralPickApp(QObject):
    def __init__(
        self,
        qapp: QApplication,
        store: SettingsStore,
        run_key: RunKey,
        registrar: Registrar,
        server_name: str | None = None,
        background: bool = False,
    ) -> None:
        super().__init__()
        self.qapp, self.store, self.registrar = qapp, store, registrar
        self.settings: Settings = _load(store)
        self.autostart = Autostart(run_key, current_command())
        self.autostart.refresh()
        self.model = ColorModel(parse_hex(self.settings.color) or (0, 0, 0))
        self.favorites = Favorites(self.settings.favorites)
        self.palettes = Palettes(self.settings.palettes, self.settings.palette)
        self.window = MainWindow(self.model, self.favorites, theme.title_font(), self.settings.pinned)
        self.window.set_capture_exclusion(lambda on: winapi.exclude_from_capture(int(self.window.winId()), on))
        self.clipboard = QtClipboard()
        self.pipette = Pipette(registrar, lambda: self.settings.magnifier)
        self.session = PickerSession(
            self.window, self.pipette, self.pipette, self.clipboard, self.picked, self._auto_copy_format
        )
        self.pipette.session = self.session
        self.hotkeys = HotkeyManager(registrar)
        self.filter = HotkeyFilter(self)
        qapp.installNativeEventFilter(self.filter)

        self._save_timer = QTimer(self, singleShot=True, interval=500)
        self._save_timer.timeout.connect(self.save)
        self.model.subscribe(lambda _model: self._save_timer.start())
        self.window.pickRequested.connect(self.session.start)
        self.window.copyRequested.connect(self.copy)
        self.window.settingsRequested.connect(self.open_settings)
        self.window.pinToggled.connect(self._pinned)
        self.window.favoritesChanged.connect(self._favorites_changed)
        self.window.paletteSaveRequested.connect(self.save_palette)
        self.window.paletteLoadRequested.connect(self.load_palette)
        self.window.paletteRenameRequested.connect(self.rename_palette)
        self.window.paletteDeleteRequested.connect(self.delete_palette)
        self.window.historyClearRequested.connect(self.clear_history)
        self.window.show_history(self.settings.history, self.settings.history_enabled)
        self._show_palettes()
        self.window.hideRequested.connect(self.hide_window)
        self.window.closeRequested.connect(self.close_window)
        qapp.aboutToQuit.connect(self.shutdown)

        self.tray = QSystemTrayIcon(theme.app_icon(), self)
        menu = QMenu()
        open_action = QAction("Ouvrir CoralPick", menu)
        open_action.triggered.connect(self.window.bring_to_front)
        quit_action = QAction("Quitter", menu)
        quit_action.triggered.connect(self.qapp.quit)
        menu.addAction(open_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        menu.setDefaultAction(open_action)
        self._menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.messageClicked.connect(self.window.bring_to_front)
        self.has_tray = QSystemTrayIcon.isSystemTrayAvailable()
        if self.has_tray:
            self.tray.show()
        self._told_about_tray = False

        startup_errors: list[str] = []
        try:
            self.hotkeys.apply(self.settings.hotkey)
        except HotkeyError as error:
            startup_errors.append(f"{error} Choisissez-en un autre dans les paramètres.")
        self._update_tooltip()

        self.server: QLocalServer | None = None
        if server_name:
            self.server = QLocalServer(self)
            self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
            QLocalServer.removeServer(server_name)
            if self.server.listen(server_name):
                self.server.newConnection.connect(self._other_instance)
            else:  # the name is taken (another account may have reserved it): assistants cannot reach this window
                self.server.deleteLater()
                self.server = None
                startup_errors.append("Le canal des assistants est indisponible : un autre programme utilise son nom.")

        if not background or not self.has_tray:
            self.window.bring_to_front()
        if startup_errors:  # one message: a second one would replace the first in the status line
            self.notify(" ".join(startup_errors), error=True)

    # -- actions
    def hotkey_pressed(self, hotkey_id: int) -> None:
        if self.pipette.hotkey(hotkey_id):
            return
        if hotkey_id == self.hotkeys.current_id:
            self.session.start()  # ignored while a session is open

    def picked(self, outcome: Outcome) -> None:
        if outcome.kind == "picked" and outcome.color:
            self.model.set_hex(outcome.color)
            if self.settings.history_enabled:
                self.settings.history = remember(self.settings.history, outcome.color)
                self._show_history()
            self.save()
            self.window.show_status(outcome.message, error=outcome.error)
            if outcome.copied:
                self.window.flash_copied(self.settings.copy_format)
        elif outcome.kind == "failed":
            self.notify(outcome.message, error=True)

    def copy(self, kind: str) -> None:
        text = self.model.hex if kind == "hex" else to_rgb_text(self.model.rgb)
        try:
            self.clipboard.set_text(text)
        except ClipboardError:
            self.window.show_status("Copie impossible : le presse-papiers est occupé. Réessayez.", error=True)
            return
        self.window.flash_copied(kind)

    def _auto_copy_format(self) -> str | None:
        """Read by the pipette at each pick: only a pick is copied automatically, never a selection."""
        return self.settings.copy_format if self.settings.auto_copy else None

    def clear_history(self) -> None:
        self.settings.history = []
        self._show_history()
        self.save()
        self.window.show_status("Historique vidé")

    def _show_history(self) -> None:
        self.window.show_history(self.settings.history, self.settings.history_enabled)

    def notify(self, text: str, error: bool = False) -> None:
        if self.window.isVisible() and not self.window.isMinimized():
            self.window.show_status(text, error)
        elif self.has_tray:
            icon = QSystemTrayIcon.MessageIcon.Warning if error else QSystemTrayIcon.MessageIcon.Information
            self.tray.showMessage("CoralPick", text, icon, 6000)
        else:
            self.window.bring_to_front()
            self.window.show_status(text, error)

    def hide_window(self) -> None:
        self.window.hide()
        if self.has_tray and not self._told_about_tray:
            self._told_about_tray = True
            shortcut = display_hotkey(self.hotkeys.current) if self.hotkeys.current else "le menu"
            self.tray.showMessage("CoralPick", f"CoralPick reste dans la zone de notification ({shortcut}).",
                                  QSystemTrayIcon.MessageIcon.Information, 4000)  # fmt: skip

    def close_window(self) -> None:
        # Without a notification area a hidden window could not be reopened: quit instead.
        if self.settings.close_to_tray and self.has_tray:
            self.hide_window()
        else:
            self.qapp.quit()

    # -- palettes: the floppy saves the ten slots under a name; nothing else changes a saved palette
    def save_palette(self) -> None:
        name = self._ask_name("Enregistrer la palette", self.palettes.current or "")
        if not name:
            return
        if name in self.palettes and name != self.palettes.current:
            if not self._confirm(f"Une palette « {name} » existe déjà. La remplacer par les couleurs affichées ?"):
                return
        self.palettes.save(name, self.favorites.slots)
        self._palettes_changed(f"Palette « {name} » sauvegardée")

    def load_palette(self, name: str) -> None:
        if name == self.palettes.current and not self.palettes.unsaved(self.favorites.slots):
            return
        if self.palettes.unsaved(self.favorites.slots) and not self._confirm(
            f"Les couleurs affichées ne sont pas enregistrées. Charger « {name} » à leur place ?"
        ):
            self._show_palettes()  # put the check mark back on the loaded palette
            return
        self.favorites.replace(self.palettes.load(name))
        self.window.show_favorites()
        self._palettes_changed(f"Palette « {name} » chargée")

    def rename_palette(self) -> None:
        old = self.palettes.current
        if old is None:
            return
        new = self._ask_name("Renommer la palette", old)
        if not new or new == old:
            return
        try:
            self.palettes.rename(old, new)
        except ValueError:
            self.window.show_status(f"Une palette s'appelle déjà « {new} ».", error=True)
            return
        self._palettes_changed(f"Palette renommée en « {new} »")

    def delete_palette(self) -> None:
        name = self.palettes.current
        if name is None or not self._confirm(
            f"Supprimer la palette « {name} » ? Les couleurs affichées restent en place."
        ):
            return
        self.palettes.delete(name)
        self._palettes_changed(f"Palette « {name} » supprimée")

    def _palettes_changed(self, message: str) -> None:
        self._show_palettes()
        self.save()
        self.window.show_status(message)

    def _favorites_changed(self) -> None:
        self._show_palettes()
        self.save()

    def _show_palettes(self) -> None:
        self.window.show_palettes(
            self.palettes.names(), self.palettes.current, self.palettes.unsaved(self.favorites.slots)
        )

    def _ask_name(self, title: str, text: str) -> str:
        name, ok = QInputDialog.getText(
            self.window, title, f"Nom de la palette ({MAX_NAME} caractères au plus) :", text=text
        )
        return clean_name(name) if ok else ""

    def _confirm(self, question: str) -> bool:
        answer = QMessageBox.question(self.window, "CoralPick", question, defaultButton=QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def open_settings(self) -> None:
        dialog = SettingsDialog(
            self.window,
            self.hotkeys.current or self.settings.hotkey,
            self.change_hotkey,
            self.autostart.is_enabled(),
            self.change_autostart,
            [
                (
                    "Afficher la loupe",
                    "Loupe autour du pixel visé",
                    self.settings.magnifier,
                    lambda on: self.set_option("magnifier", on),
                ),
                (
                    "Garder dans la zone de notification à la fermeture",
                    "Décoché, le × et Alt + F4 quittent CoralPick et libèrent le raccourci",
                    self.settings.close_to_tray,
                    lambda on: self.set_option("close_to_tray", on),
                ),
                (
                    "Enregistrer l'historique des prélèvements",
                    "Les dix dernières couleurs prélevées, dans l'onglet Historique",
                    self.settings.history_enabled,
                    lambda on: self.set_option("history_enabled", on),
                ),
            ],  # fmt: skip
            self.settings.auto_copy,
            self.settings.copy_format,
            self.set_auto_copy,
        )
        dialog.exec()

    def change_hotkey(self, text: str) -> str | None:
        try:
            self.settings.hotkey = self.hotkeys.apply(text)
        except HotkeyError as error:
            return str(error)
        self._update_tooltip()
        self.save()
        return None

    def change_autostart(self, enabled: bool) -> str | None:
        try:
            self.autostart.set_enabled(enabled)
        except OSError as error:
            return f"Le démarrage automatique n'a pas pu être modifié ({error.strerror or error})."
        return None

    def set_option(self, name: str, enabled: bool) -> None:
        """magnifier, close_to_tray or history_enabled: read when used, so saving is enough."""
        setattr(self.settings, name, enabled)
        self._show_history()  # its header says when recording is off
        self.save()

    def set_auto_copy(self, enabled: bool, copy_format: str) -> None:
        self.settings.auto_copy, self.settings.copy_format = enabled, copy_format
        self.save()

    def _pinned(self, pinned: bool) -> None:
        self.settings.pinned = pinned
        self.save()

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.window.bring_to_front()

    def _update_tooltip(self) -> None:
        shortcut = display_hotkey(self.hotkeys.current) if self.hotkeys.current else "aucun raccourci"
        self.tray.setToolTip(f"CoralPick — {shortcut}")

    def _other_instance(self) -> None:
        socket = self.server.nextPendingConnection() if self.server is not None else None
        if socket is None:
            return

        received = bytearray()

        def read() -> None:
            received.extend(socket.readAll().data())
            if received.startswith(b"{"):  # an assistant's request, ended by a new line
                if b"\n" not in received and len(received) <= bridge.MAX_REQUEST:
                    return
                socket.write(self.serve_agent(bytes(received)) + b"\n")
            elif received.strip() != b"background":
                self.window.bring_to_front()
            socket.disconnectFromServer()

        socket.readyRead.connect(read)
        socket.disconnected.connect(socket.deleteLater)

    def serve_agent(self, line: bytes) -> bytes:
        """Apply an assistant's request to what is on screen, show it and save it."""
        try:
            request = json.loads(line)
            op, args = request["op"], request["args"]
            if not isinstance(args, dict):
                raise agent.AgentError("invalid_input", "Arguments invalides.")
            if request["api"] != agent.API_VERSION or op not in agent.READ_OPS | agent.WRITE_OPS:
                raise agent.AgentError("invalid_input", "Demande non prise en charge.")
            if op in agent.WRITE_OPS and QApplication.activeModalWidget() is not None:
                raise agent.AgentError("busy", "CoralPick attend une réponse dans une boîte de dialogue.")
            library = agent.Library(self.model.hex, self.favorites, self.palettes, self.settings.history)
            result, message = agent.state_op(op, args, library, bool(request.get("dry_run")))
            if message:
                self.window.show_favorites()
                self._show_palettes()
                if not self.save():
                    raise agent.AgentError("write_failed", "Changement affiché mais non enregistré sur le disque.")
                self.window.show_status(message)
            answer = {"ok": True, "result": result}
        except agent.AgentError as error:
            answer = {"ok": False, "error": {"code": error.code, "message": error.message}}
        except (ValueError, KeyError, TypeError):
            answer = {"ok": False, "error": {"code": "invalid_input", "message": "Demande illisible."}}
        return json.dumps(answer, ensure_ascii=False).encode()

    def save(self) -> bool:
        self.settings.color = self.model.hex
        self.settings.favorites = self.favorites.slots
        self.settings.palettes = self.palettes.as_dict()
        self.settings.palette = self.palettes.current
        try:
            self.store.save(self.settings)
        except OSError as error:
            self.notify(f"Les préférences n'ont pas pu être enregistrées ({error.strerror or error}).", error=True)
            return False
        return True

    def shutdown(self) -> None:
        """Quitter: close any pipette, free the shortcut and the tray icon, keep the preferences."""
        self.session.cancel()
        self.hotkeys.close()
        self.registrar.unregister(ESCAPE_HOTKEY_ID)
        self.qapp.removeNativeEventFilter(self.filter)
        self.tray.hide()
        if self.server is not None:
            self.server.close()
        self._save_timer.stop()
        self.save()
