"""`CoralPick.exe --api REQUEST RESPONSE`: one assistant request, as two JSON files, then exit.

Files rather than standard streams: the application is a windowed program. A change goes through the open
window when there is one (over the single-instance pipe), so it shows at once and nothing unsaved is lost;
otherwise the saved preferences are updated directly, under a lock that the window also takes to load them.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from PySide6.QtCore import QLockFile
from PySide6.QtGui import QGuiApplication
from PySide6.QtNetwork import QLocalSocket

from . import agent, winapi
from .__main__ import instance_name
from .favorites import Favorites
from .palettes import Palettes
from .settings import Settings, SettingsStore

WAIT_MS = 10_000
MAX_REQUEST = 64 * 1024


@contextmanager
def data_lock(directory: Path) -> Iterator[None]:
    """Serialises the direct writes, and the window's first load against them."""
    lock = QLockFile(str(directory / "settings.lock"))
    if not lock.tryLock(WAIT_MS):
        raise agent.AgentError("busy", "Les préférences de CoralPick sont occupées ; réessayez.")
    try:
        yield
    finally:
        lock.unlock()


def library_of(settings: Settings) -> agent.Library:
    return agent.Library(
        settings.color,
        Favorites(settings.favorites),
        Palettes(settings.palettes, settings.palette),
        settings.history,
    )


def _saved(store: SettingsStore, op: str, args: dict[str, Any], dry_run: bool) -> agent.Result:
    try:
        settings = store.read()
    except (OSError, ValueError) as error:
        # Never start again from the defaults here: that would erase palettes the file still holds.
        raise agent.AgentError("unreadable", f"Préférences illisibles : {store.path}. Ouvrez CoralPick.") from error
    library = library_of(settings)
    result, changed = agent.state_op(op, args, library, dry_run)
    if changed:
        settings.favorites = library.favorites.slots
        settings.palettes = library.palettes.as_dict()
        settings.palette = library.palettes.current
        store.save(settings)
    return result


def _forward(name: str, op: str, args: dict[str, Any], dry_run: bool) -> agent.Result:
    socket = QLocalSocket()
    deadline = time.monotonic() + WAIT_MS / 1000
    while True:
        socket.connectToServer(name)
        if socket.waitForConnected(500):
            break
        if time.monotonic() > deadline:  # the window may still be starting
            raise agent.AgentError("unavailable", "CoralPick est ouvert mais ne répond pas.")
        time.sleep(0.2)
    message = {"api": agent.API_VERSION, "op": op, "args": args, "dry_run": dry_run}
    socket.write(json.dumps(message).encode() + b"\n")
    socket.flush()
    received = bytearray()
    while b"\n" not in received and socket.waitForReadyRead(WAIT_MS):
        received.extend(socket.readAll().data())
    received.extend(socket.readAll().data())
    socket.abort()
    if b"\n" not in received:
        raise agent.AgentError(
            "incompatible", "La fenêtre CoralPick ouverte n'a pas répondu : quittez CoralPick puis rouvrez-le."
        )
    answer = json.loads(received.split(b"\n", 1)[0])
    if not answer["ok"]:
        raise agent.AgentError(answer["error"]["code"], answer["error"]["message"])
    return answer["result"]


def call_state(store: SettingsStore, op: str, args: dict[str, Any], dry_run: bool) -> agent.Result:
    directory = store.path.parent
    name = instance_name(directory)
    if directory.is_dir():
        with data_lock(directory):
            if not winapi.instance_running("Local\\" + name):
                if store.path.is_file():
                    return _saved(store, op, args, dry_run)
                raise _never_opened()
    elif not winapi.instance_running("Local\\" + name):
        # Creating the folder from an assistant installed from the Store would write a copy only it can see.
        raise _never_opened()
    return _forward(name, op, args, dry_run)


def _never_opened() -> agent.AgentError:
    return agent.AgentError("not_configured", "Ouvrez CoralPick une première fois, puis réessayez.")


def answer(request: object, store: SettingsStore) -> dict[str, Any]:
    try:
        if not isinstance(request, dict) or request.get("api") != agent.API_VERSION:
            raise agent.AgentError("incompatible", f"Cette version de CoralPick parle l'interface {agent.API_VERSION}.")
        args = request.get("args") or {}
        if not isinstance(args, dict):
            raise agent.AgentError("invalid_input", "Arguments invalides.")
        result = agent.handle(
            str(request.get("op")),
            args,
            bool(request.get("dry_run")),
            lambda op, arguments, dry_run: call_state(store, op, arguments, dry_run),
        )
    except agent.AgentError as error:
        return {"ok": False, "error": {"code": error.code, "message": error.message}}
    except Exception as error:  # noqa: BLE001 - the caller must get an answer, not a crash dialog
        return {"ok": False, "error": {"code": "internal", "message": f"CoralPick : {type(error).__name__}"}}
    return {"ok": True, "result": result}


def run(request_path: Path, response_path: Path) -> int:
    _app = QGuiApplication.instance() or QGuiApplication(["coralpick"])  # image and text support, no window
    try:
        request = json.loads(request_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        request = None
    try:
        response_path.write_text(json.dumps(answer(request, SettingsStore()), ensure_ascii=False), encoding="utf-8")
    except OSError:
        return 1  # the caller reads the response file: a failure code tells it there is none
    return 0
