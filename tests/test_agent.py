"""The assistant interface: analysis, exports, confirmations, and the real `--api` process."""

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import FakeRegistrar, FakeRunKey
from PySide6.QtCore import QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import QPushButton

from coralpick import __version__, agent, analysis, bridge, export, theme, winapi
from coralpick.__main__ import instance_name
from coralpick.app import CoralPickApp
from coralpick.settings import Settings, SettingsStore

SOURCE = Path(__file__).resolve().parents[1] / "src"


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [  # reference pairs published with the CIEDE2000 formula (Sharma, Wu and Dalal)
        ((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425),
        ((50, 2.5, 0), (73, 25, -18), 27.1492),
        ((50, 2.5, 0), (50, 0, -2.5), 4.3065),
        ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
    ],
)
def test_delta_e_2000(first, second, expected):
    assert analysis.delta_e2000(first, second) == pytest.approx(expected, abs=1e-4)


def test_contrast_and_wcag():
    assert analysis.contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21)
    assert analysis.wcag(4.49) == {"aa_normal": False, "aa_large": True, "aaa_normal": False, "aaa_large": False}
    assert analysis.wcag(7) == {"aa_normal": True, "aa_large": True, "aaa_normal": True, "aaa_large": True}


def illustration(path: Path) -> None:
    """60 % sea blue (with a nearly identical shade), 30 % coral, 10 % sand, plus a transparent half."""
    image = QImage(200, 100, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    for x, width, color in ((0, 30, "#08406E"), (30, 30, "#0A4270"), (60, 30, "#F2674A"), (90, 10, "#E8D4A0")):
        painter.fillRect(x, 0, width, 100, QColor(color))
    painter.end()
    assert image.save(str(path))


def library(**settings) -> agent.Library:
    return bridge.library_of(Settings.from_data(settings))


def handle(op, args, lib, dry_run=False):
    return agent.handle(op, args, dry_run, lambda o, a, d: agent.state_op(o, a, lib, d)[0])


def test_extraction_ignores_transparency_and_merges_look_alikes(tmp_path, qapp):
    illustration(tmp_path / "art.png")
    lib = library()
    result = handle("extract", {"image": str(tmp_path / "art.png")}, lib)
    assert [c["hex"] for c in result["colors"]][1:] == ["#F2674A", "#E8D4A0"]
    assert [c["proportion"] for c in result["colors"]] == [0.6, 0.3, 0.1]
    fewer = handle("extract", {"image": str(tmp_path / "art.png"), "count": 2, "save_as": "Marine"}, lib)
    assert [c["proportion"] for c in fewer["colors"]] == [0.6, 0.3]  # the sand left out is not moved onto them
    assert fewer["palette"]["saved"] and lib.palettes.names() == ["Marine"]


@pytest.mark.parametrize("bad", [{"image": "relative.png"}, {"image": "C:/nowhere/art.png"}, {"image": None}])
def test_extraction_refuses_unusable_paths(bad):
    with pytest.raises(agent.AgentError):
        handle("extract", bad, library())


def test_replacing_a_palette_needs_a_confirmation_and_keeps_unsaved_slots():
    lib = library(palettes={"Mer": ["#000000"]}, palette="Mer", favorites=["#000000"])
    preview = handle("save_palette", {"name": "mer", "colors": ["#FF0000"]}, lib)
    assert preview["needs_confirmation"] and preview["name"] == "Mer"
    assert lib.palettes.slots("Mer")[0] == "#000000"

    lib.favorites.add("#123456")  # a change the user has not saved
    assert handle("save_palette", {"name": "Mer", "colors": ["#FF0000"], "confirm": True}, lib)["saved"]
    assert lib.palettes.slots("Mer")[0] == "#FF0000"
    assert lib.favorites.slots[:2] == ["#000000", "#123456"]  # the window keeps the user's colors

    # loading over them asks first
    assert handle("load_palette", {"name": "Mer"}, lib)["unsaved_colors_that_would_be_lost"]
    assert lib.favorites.slots[1] == "#123456"
    handle("load_palette", {"name": "Mer", "confirm": True}, lib)
    assert lib.favorites.slots[:2] == ["#FF0000", None]


def test_creating_a_palette_leaves_the_screen_alone_and_respects_dry_run():
    lib = library(favorites=["#010203"])
    assert handle("save_palette", {"name": "Neuve", "colors": ["#fff000"]}, lib, dry_run=True)["dry_run"]
    assert lib.palettes.names() == []
    handle("save_palette", {"name": "Neuve", "colors": ["#fff000"]}, lib)
    assert lib.palettes.current is None and lib.favorites.slots[0] == "#010203"


def test_favorites_and_limits():
    lib = library(favorites=["#111111"] * 9)
    assert handle("add_favorite", {"color": "#222222"}, lib)["slot"] == 10
    assert handle("add_favorite", {"color": "222222"}, lib)["added"] is False
    with pytest.raises(agent.AgentError, match="pleines"):
        handle("add_favorite", {"color": "#333333"}, lib)
    with pytest.raises(agent.AgentError, match="10 couleurs"):
        handle("save_palette", {"name": "Trop", "colors": ["#000000"] * 11}, lib)
    with pytest.raises(agent.AgentError, match="Palette inconnue"):
        handle("get_palette", {"name": "Absente"}, lib)


def test_every_export_format(tmp_path, qapp):
    lib = library(palettes={"Été marin": ["#08406E", "#F2674A", "#E8D4A0"]})
    for fmt, suffix in export.EXTENSIONS.items():
        target = tmp_path / f"palette-{fmt}{suffix}"
        assert handle("export", {"name": "Été marin", "format": fmt, "output_path": str(target)}, lib)["written"]
        assert target.stat().st_size > 0
    assert "--ete-marin-1: #08406E;" in (tmp_path / "palette-css.css").read_text(encoding="utf-8")
    assert "--color-ete-marin-2: #F2674A;" in (tmp_path / "palette-tailwind.css").read_text(encoding="utf-8")
    assert json.loads((tmp_path / "palette-json.json").read_text(encoding="utf-8"))["colors"][0]["rgb"] == [8, 64, 110]
    assert QImage(str(tmp_path / "palette-png.png")).pixelColor(130, 100).name() == "#f2674a"

    complaints = []
    previous = qInstallMessageHandler(
        lambda kind, _context, text: complaints.append(text) if kind != QtMsgType.QtDebugMsg else None
    )
    try:
        widget = QPushButton("test")
        widget.setProperty("swatch", "2")
        widget.setStyleSheet((tmp_path / "palette-qss.qss").read_text(encoding="utf-8"))
        widget.ensurePolished()
    finally:
        qInstallMessageHandler(previous)
    assert complaints == []  # Qt reports a style sheet it cannot parse


def test_export_never_replaces_a_file_without_confirmation(tmp_path):
    lib = library()
    target = tmp_path / "theme.css"
    target.write_text("mine", encoding="utf-8")
    args = {"colors": ["#000000"], "format": "css", "output_path": str(target)}
    assert handle("export", args, lib)["needs_confirmation"] and target.read_text(encoding="utf-8") == "mine"
    assert handle("export", {**args, "confirm": True}, lib)["replaced_existing_file"]
    with pytest.raises(agent.AgentError, match="se termine par"):
        handle("export", {**args, "output_path": str(tmp_path / "script.py")}, lib)
    assert handle("export", {"colors": ["#000000"], "format": "txt"}, lib)["content"] == "#000000\n"


def test_the_marker_matches_the_application():
    marker = json.loads((theme.ASSETS / "agent.json").read_text(encoding="utf-8"))
    assert marker == {"api": agent.API_VERSION, "version": __version__}


def call(tmp_path, op, args=None, pump=None):
    """Run the real `--api` process; ``pump`` keeps an in-process window answering meanwhile."""
    request, response = tmp_path / "request.json", tmp_path / "response.json"
    response.unlink(missing_ok=True)
    request.write_text(json.dumps({"api": 1, "op": op, "args": args or {}}), encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, "-m", "coralpick", "--api", str(request), str(response)],
        env={**__import__("os").environ, "PYTHONPATH": str(SOURCE)},
    )
    deadline = time.monotonic() + 40
    while process.poll() is None and time.monotonic() < deadline:
        if pump:
            pump.processEvents()
        time.sleep(0.01)
    assert process.wait(1) == 0
    return json.loads(response.read_text(encoding="utf-8"))


def test_process_without_a_window_writes_the_preferences_and_never_replaces_a_broken_file(tmp_path, qapp):
    store = SettingsStore()  # under the temporary LOCALAPPDATA of the tests
    assert call(tmp_path, "state")["error"]["code"] == "not_configured"
    store.save(Settings(favorites=["#111111"]))
    assert call(tmp_path, "save_palette", {"name": "Hors ligne", "colors": ["#ABCDEF"]})["result"]["saved"]
    assert store.load().palettes["Hors ligne"][0] == "#ABCDEF" and store.load().favorites[0] == "#111111"
    store.path.write_text("{broken", encoding="utf-8")
    assert call(tmp_path, "add_favorite", {"color": "#000000"})["error"]["code"] == "unreadable"
    assert store.path.read_text(encoding="utf-8") == "{broken"


def test_process_with_an_open_window_updates_it(tmp_path, qapp):
    store = SettingsStore()
    store.save(Settings(favorites=["#111111"], palettes={"Mer": ["#111111"]}, palette="Mer"))
    name = instance_name(store.path.parent)
    assert winapi.claim_single_instance("Local\\" + name)
    app = CoralPickApp(qapp, store, FakeRunKey(), FakeRegistrar(), name, background=True)
    try:
        saved = call(tmp_path, "save_palette", {"name": "Mer", "colors": ["#222222"], "confirm": True}, qapp)
        assert saved["result"]["saved"], saved
        assert app.favorites.slots[0] == "#222222" and app.window.slots[0].accessibleName() == "Favori 1 : #222222"
        assert store.load().palettes["Mer"][0] == "#222222"
        state = call(tmp_path, "state", pump=qapp)["result"]
        assert state["loaded_palette"] == "Mer" and not state["unsaved_changes"]
    finally:
        app.shutdown()
        app.window.deleteLater()


def test_an_unwritable_response_is_a_failure_code_not_an_exception(tmp_path, qapp):
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"api": 1, "op": "info", "args": {}}), encoding="utf-8")
    assert bridge.run(request, tmp_path / "missing" / "response.json") == 1
    assert bridge.run(request, tmp_path / "response.json") == 0


def test_a_pipe_name_that_is_already_taken_is_reported(qapp, tmp_path, monkeypatch):
    shown: list[str] = []
    monkeypatch.setattr(CoralPickApp, "notify", lambda self, text, error=False: shown.append(text))
    # Windows refuses a pipe name that another account has reserved; the same account may open a second instance,
    # so the refusal is simulated here.
    monkeypatch.setattr(QLocalServer, "listen", lambda self, name: False)
    name = "BlueShrimp.CoralPick.test-name-taken"
    app = CoralPickApp(qapp, SettingsStore(tmp_path / "settings.json"), FakeRunKey(), FakeRegistrar(), name, True)
    try:
        assert app.server is None
        assert any("canal des assistants" in text for text in shown)
    finally:
        app.shutdown()
        app.window.deleteLater()


def test_a_request_with_arguments_that_are_not_an_object_gets_an_error_answer(qapp, tmp_path):
    app = CoralPickApp(qapp, SettingsStore(tmp_path / "settings.json"), FakeRunKey(), FakeRegistrar())
    try:
        answer = json.loads(app.serve_agent(b'{"api": 1, "op": "get_palette", "args": null}'))
        assert answer == {"ok": False, "error": {"code": "invalid_input", "message": "Arguments invalides."}}
        assert json.loads(app.serve_agent(b'{"api": 1, "op": "state", "args": {}}'))["ok"]
    finally:
        app.shutdown()
        app.window.deleteLater()
