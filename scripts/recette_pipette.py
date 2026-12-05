"""Semi-automatic acceptance test of the real pipette on this PC's monitors (moves the mouse!).

    python scripts/recette_pipette.py [--exe path\\to\\CoralPick.exe]

Shows a test pattern of known colors on every monitor (centre patches and 8 x 8 corner marks),
starts CoralPick in a sandboxed profile, then for each target: sends the shortcut, moves the
cursor, clicks with SendInput and compares the clipboard with the expected HEX. It also checks
that the click never reaches the pattern below, that Escape keeps the clipboard, that a held
shortcut opens one session, that a second launch adds no process, and that a fast move right
before the click validates the pixel under the click. Do not touch the mouse while it runs.
"""

from __future__ import annotations

import argparse
import ctypes
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes as w
from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import QApplication, QWidget

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from coralpick import winapi  # noqa: E402

user32 = ctypes.WinDLL("user32", use_last_error=True)
PATCHES = ["#12AB34", "#FE0102", "#0000FF", "#7F7F7F", "#FFFFFF", "#000000", "#01FE10", "#808081"]
CORNERS = ["#C0FFEE", "#BADA55", "#DECADE", "#FACADE"]
VK_CONTROL, VK_MENU, VK_P, VK_ESCAPE = 0x11, 0x12, 0x50, 0x1B


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        class KI(ctypes.Structure):
            _fields_ = [("wVk", w.WORD), ("wScan", w.WORD), ("dwFlags", w.DWORD), ("time", w.DWORD),
                        ("dwExtraInfo", ctypes.c_size_t)]  # fmt: skip

        class MI(ctypes.Structure):
            _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("mouseData", w.DWORD), ("dwFlags", w.DWORD),
                        ("time", w.DWORD), ("dwExtraInfo", ctypes.c_size_t)]  # fmt: skip

        _fields_ = [("ki", KI), ("mi", MI), ("pad", ctypes.c_byte * 32)]

    _anonymous_ = ("u",)
    _fields_ = [("type", w.DWORD), ("u", _U)]


def send(*inputs: INPUT) -> None:
    array = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), array, ctypes.sizeof(INPUT))


def key(vk: int, up: bool = False) -> INPUT:
    item = INPUT(type=1)
    item.ki.wVk, item.ki.dwFlags = vk, 0x2 if up else 0
    return item


def mouse(flags: int) -> INPUT:
    item = INPUT(type=0)
    item.mi.dwFlags = flags
    return item


def click() -> None:
    send(mouse(0x2), mouse(0x4))


def shortcut(hold_repeats: int = 0) -> None:
    send(key(VK_CONTROL), key(VK_MENU), key(VK_P), *[key(VK_P) for _ in range(hold_repeats)])
    send(key(VK_P, True), key(VK_MENU, True), key(VK_CONTROL, True))


class Pattern(QWidget):
    def __init__(self, rect: QRect, colors: list[str], columns: int) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
        super().__init__(None, flags)
        self.colors, self.columns, self.clicks = colors, columns, 0
        self.setGeometry(rect)

    def cell(self) -> int:
        return self.width() // self.columns

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        c = self.cell()
        for i, color in enumerate(self.colors):
            painter.fillRect((i % self.columns) * c, (i // self.columns) * c, c, c, QColor(color))

    def mousePressEvent(self, _event: object) -> None:
        self.clicks += 1


def pump(app: QApplication, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def coralpick_pid() -> int | None:
    """The venv's python.exe starts the real interpreter as a child: find the process by its window."""
    for hwnd, title, _ in windows(None):
        name = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, name, 64)
        if title == "CoralPick" and name.value.startswith("Qt") and not is_tool(hwnd):
            owner = w.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            return owner.value
    return None


def is_tool(hwnd: int) -> bool:
    # The veils are tool windows; Qt gives untitled windows the application name, so titles do not tell.
    return bool(user32.GetWindowLongW(hwnd, -20) & 0x80)


def veil_count(pid: int | None) -> int:
    return sum(1 for hwnd, _title, shown in windows(pid) if shown and is_tool(hwnd))


def windows(pid: int | None) -> list[tuple[int, str, bool]]:
    found: list[tuple[int, str, bool]] = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def visit(hwnd: int, _lparam: int) -> bool:
        owner = w.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if pid is None or owner.value == pid:
            title = ctypes.create_unicode_buffer(64)
            user32.GetWindowTextW(hwnd, title, 64)
            found.append((hwnd, title.value, bool(user32.IsWindowVisible(hwnd))))
        return True

    user32.EnumWindows(visit, 0)
    return found


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", help="CoralPick.exe to test instead of python -m coralpick")
    args = parser.parse_args()
    user32.GetForegroundWindow.restype = w.HWND
    app = QApplication(sys.argv[:1])
    monitors = winapi.monitors()
    patterns: list[tuple[Pattern, list[tuple[int, int, str, str]]]] = []
    for index, monitor in enumerate(monitors):
        r = monitor.rect
        cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
        centre = Pattern(QRect(cx - 160, cy - 80, 320, 160), PATCHES, 4)
        targets = [(cx - 160 + (i % 4) * 80 + 40, cy - 80 + (i // 4) * 80 + 40, c, f"écran {index + 1} centre")
                   for i, c in enumerate(PATCHES)]  # fmt: skip
        patterns.append((centre, targets))
        for (x, y), color, name in zip(
            [(r.left, r.top), (r.right - 8, r.top), (r.left, r.bottom - 8), (r.right - 8, r.bottom - 8)],
            CORNERS,
            ["haut gauche", "haut droit", "bas gauche", "bas droit"],
            strict=True,
        ):
            px, py = (r.left if x == r.left else r.right - 1), (r.top if y == r.top else r.bottom - 1)
            patterns.append((Pattern(QRect(x, y, 8, 8), [color], 1), [(px, py, color, f"écran {index + 1} {name}")]))
    for pattern, _ in patterns:
        pattern.show()
    pump(app, 0.5)

    sandbox = Path(tempfile.mkdtemp(prefix="coralpick-recette-"))
    env = dict(os.environ, LOCALAPPDATA=str(sandbox))
    command = [args.exe] if args.exe else [str(ROOT / ".venv" / "Scripts" / "python.exe"), "-m", "coralpick"]
    process = subprocess.Popen(command, env=env, cwd=sandbox)
    results: list[tuple[bool, str]] = []
    clipboard = QGuiApplication.clipboard()

    def check(ok: bool, label: str) -> None:
        results.append((ok, label))
        print(("OK    " if ok else "ÉCHEC ") + label, flush=True)

    try:
        pump(app, 3.0)
        pid = coralpick_pid()
        main_window = (
            next((h for h, t, _ in windows(pid) if t == "CoralPick" and not is_tool(h)), None) if pid else None
        )
        rect = w.RECT()
        user32.GetWindowRect(main_window, ctypes.byref(rect))
        print(f"fenêtre CoralPick : ({rect.left}, {rect.top}) - ({rect.right}, {rect.bottom})")
        check(main_window is not None, "CoralPick démarre et affiche sa fenêtre")
        for _pattern, targets in patterns:
            for x, y, color, label in targets:
                clipboard.setText("sentinelle")
                pump(app, 0.15)
                shortcut()
                pump(app, 0.45)
                opened = veil_count(pid)
                if opened != len(monitors):
                    print(f"      pipette non ouverte avant le clic ({opened} voile(s))")
                user32.SetCursorPos(x, y)
                pump(app, 0.12)
                click()
                pump(app, 0.45)
                got = clipboard.text()
                visible = bool(main_window and user32.IsWindowVisible(main_window))
                check(got == color and visible, f"{label} ({x}, {y}) : attendu {color}, collé {got}")
        check(all(p.clicks == 0 for p, _ in patterns), "aucun clic n'a atteint la mire sous la pipette")
        check(user32.GetForegroundWindow() == main_window, "CoralPick est au premier plan après la validation")

        # Fast move right before the click: the pixel under the click is validated, not an older one.
        _pattern, targets = patterns[0]
        x, y, color, _ = targets[2]
        clipboard.setText("sentinelle")
        shortcut()
        pump(app, 0.45)
        user32.SetCursorPos(targets[0][0], targets[0][1])
        pump(app, 0.05)
        user32.SetCursorPos(x, y)
        click()  # no pause: the loupe has not refreshed yet
        pump(app, 0.45)
        check(clipboard.text() == color, f"déplacement rapide puis clic : attendu {color}, collé {clipboard.text()}")

        # Escape keeps the clipboard and the color.
        clipboard.setText("sentinelle")
        shortcut()
        pump(app, 0.45)
        send(key(VK_ESCAPE), key(VK_ESCAPE, True))
        pump(app, 0.45)
        visible = bool(main_window and user32.IsWindowVisible(main_window))
        check(clipboard.text() == "sentinelle" and visible, "Échap : presse-papiers intact, fenêtre restaurée")

        # Held shortcut (auto-repeat): one session only.
        shortcut(hold_repeats=12)
        pump(app, 0.5)
        veils = veil_count(pid)
        check(veils == len(monitors), f"raccourci maintenu : {veils} voile(s) pour {len(monitors)} écran(s)")
        send(key(VK_ESCAPE), key(VK_ESCAPE, True))
        pump(app, 0.5)
        veils = veil_count(pid)
        check(not veils, "la pipette se ferme entièrement après Échap")

        # Second launch: it hands over to the running instance and exits.
        second = subprocess.Popen(command, env=env, cwd=sandbox)
        try:
            code = second.wait(timeout=15)
        except subprocess.TimeoutExpired:
            second.kill()
            code = None
        check(code == 0 and process.poll() is None, f"seconde ouverture : code {code}, première instance active")
    finally:
        process.kill()
        process.wait()
    failed = [label for ok, label in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} vérifications réussies")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
