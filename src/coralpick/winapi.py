"""The few Win32 calls CoralPick needs, through ctypes: no extra dependency.

Capture choice (prototype on a known test pattern: docs/decisions/0001-capture-ecran.md): GDI BitBlt from the
screen DC returns the composited desktop, including layered windows, so the pipette's own windows
are flagged WDA_EXCLUDEFROMCAPTURE (Windows 10 2004+). Without it the click-catching veil, alpha 1,
already turns #0000FF into #0000FE. CAPTUREBLT is not needed and makes the cursor flicker.
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes as w
from typing import Any

from .color import RGB
from .geometry import Monitor, Rect
from .session import CaptureError

if sys.platform != "win32":  # pragma: no cover - CoralPick is a Windows application
    raise ImportError("coralpick.winapi requires Windows")

WM_HOTKEY = 0x0312
WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0201, 0x0202
VK_ESCAPE = 0x1B
WDA_NONE, WDA_EXCLUDEFROMCAPTURE = 0x0, 0x11
SRCCOPY = 0x00CC0020
ERROR_ALREADY_EXISTS = 183

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shcore = ctypes.WinDLL("shcore", use_last_error=True)


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("rcMonitor", w.RECT), ("rcWork", w.RECT), ("dwFlags", w.DWORD),
                ("szDevice", w.WCHAR * 32)]  # fmt: skip


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", w.DWORD), ("biWidth", w.LONG), ("biHeight", w.LONG), ("biPlanes", w.WORD),
                ("biBitCount", w.WORD), ("biCompression", w.DWORD), ("biSizeImage", w.DWORD),
                ("biXPelsPerMeter", w.LONG), ("biYPelsPerMeter", w.LONG), ("biClrUsed", w.DWORD),
                ("biClrImportant", w.DWORD)]  # fmt: skip


MONITORENUMPROC = ctypes.WINFUNCTYPE(w.BOOL, w.HMONITOR, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)

_signatures: list[tuple[Any, list[Any], Any]] = [
    (user32.GetDC, [w.HWND], w.HDC),
    (user32.ReleaseDC, [w.HWND, w.HDC], ctypes.c_int),
    (user32.GetCursorPos, [ctypes.POINTER(w.POINT)], w.BOOL),
    (user32.EnumDisplayMonitors, [w.HDC, ctypes.POINTER(w.RECT), MONITORENUMPROC, w.LPARAM], w.BOOL),
    (user32.GetMonitorInfoW, [w.HMONITOR, ctypes.POINTER(MONITORINFOEXW)], w.BOOL),
    (user32.SetWindowDisplayAffinity, [w.HWND, w.DWORD], w.BOOL),
    (user32.RegisterHotKey, [w.HWND, ctypes.c_int, w.UINT, w.UINT], w.BOOL),
    (user32.UnregisterHotKey, [w.HWND, ctypes.c_int], w.BOOL),
    (shcore.GetDpiForMonitor, [w.HMONITOR, ctypes.c_int, ctypes.POINTER(w.UINT), ctypes.POINTER(w.UINT)],
     ctypes.c_long),
    (gdi32.CreateCompatibleDC, [w.HDC], w.HDC),
    (gdi32.CreateCompatibleBitmap, [w.HDC, ctypes.c_int, ctypes.c_int], w.HBITMAP),
    (gdi32.SelectObject, [w.HDC, w.HGDIOBJ], w.HGDIOBJ),
    (gdi32.BitBlt, [w.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HDC, ctypes.c_int,
                    ctypes.c_int, w.DWORD], w.BOOL),
    (gdi32.GetDIBits, [w.HDC, w.HBITMAP, w.UINT, w.UINT, ctypes.c_void_p, ctypes.POINTER(BITMAPINFOHEADER),
                       w.UINT], ctypes.c_int),
    (gdi32.DeleteObject, [w.HGDIOBJ], w.BOOL),
    (gdi32.DeleteDC, [w.HDC], w.BOOL),
    (kernel32.CreateMutexW, [ctypes.c_void_p, w.BOOL, w.LPCWSTR], w.HANDLE),
    (kernel32.OpenMutexW, [w.DWORD, w.BOOL, w.LPCWSTR], w.HANDLE),
    (kernel32.CloseHandle, [w.HANDLE], w.BOOL),
]  # fmt: skip
for _function, _arguments, _result in _signatures:
    _function.argtypes, _function.restype = _arguments, _result


def capture(rect: Rect) -> list[RGB]:
    """Pixels of a desktop rectangle in physical coordinates, row by row, kept in memory only."""
    screen = user32.GetDC(None)
    if not screen:
        raise CaptureError("L'écran ne peut pas être lu.")
    memory = gdi32.CreateCompatibleDC(screen)
    bitmap = gdi32.CreateCompatibleBitmap(screen, rect.width, rect.height)
    try:
        if not memory or not bitmap:
            raise CaptureError("Mémoire insuffisante pour lire l'écran.")
        previous = gdi32.SelectObject(memory, bitmap)
        copied = gdi32.BitBlt(memory, 0, 0, rect.width, rect.height, screen, rect.left, rect.top, SRCCOPY)
        gdi32.SelectObject(memory, previous)
        if not copied:
            raise CaptureError("Windows a refusé la lecture de l'écran (bureau sécurisé ou session verrouillée).")
        header = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), rect.width, -rect.height, 1, 32, 0)
        buffer = (ctypes.c_ubyte * (rect.width * rect.height * 4))()
        if gdi32.GetDIBits(memory, bitmap, 0, rect.height, buffer, ctypes.byref(header), 0) != rect.height:
            raise CaptureError("Les pixels de l'écran n'ont pas pu être lus.")
    finally:
        if bitmap:
            gdi32.DeleteObject(bitmap)
        if memory:
            gdi32.DeleteDC(memory)
        user32.ReleaseDC(None, screen)
    data = bytes(buffer)  # BGRA, top-down
    return [(data[i + 2], data[i + 1], data[i]) for i in range(0, len(data), 4)]


def monitors() -> list[Monitor]:
    found: list[Monitor] = []

    def visit(handle: int, _dc: int, _rect: object, _data: int) -> bool:
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        dpi_x, dpi_y = w.UINT(96), w.UINT(96)
        if user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            shcore.GetDpiForMonitor(handle, 0, ctypes.byref(dpi_x), ctypes.byref(dpi_y))
            r = info.rcMonitor
            found.append(Monitor(Rect(r.left, r.top, r.right, r.bottom), dpi_x.value / 96))
        return True

    user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(visit), 0)
    return found


def cursor_position() -> tuple[int, int]:
    point = w.POINT()
    if not user32.GetCursorPos(ctypes.byref(point)):
        raise CaptureError("La position du curseur n'est pas disponible.")
    return point.x, point.y


def exclude_from_capture(hwnd: int, excluded: bool = True) -> bool:
    return bool(user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE if excluded else WDA_NONE))


def message(address: int) -> w.MSG:
    return w.MSG.from_address(address)


class HotkeyRegistrar:
    """Thread hotkeys (no window): WM_HOTKEY reaches Qt's native event filter, even with no window shown."""

    def register(self, hotkey_id: int, modifiers: int, key: int) -> bool:
        return bool(user32.RegisterHotKey(None, hotkey_id, modifiers, key))

    def unregister(self, hotkey_id: int) -> None:
        user32.UnregisterHotKey(None, hotkey_id)


def claim_single_instance(name: str) -> bool:
    """True for the first process holding this name; the mutex lives until the process exits."""
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, name)
    return bool(handle) and ctypes.get_last_error() != ERROR_ALREADY_EXISTS


def instance_running(name: str) -> bool:
    """True when a process holds this name, without claiming it."""
    handle = kernel32.OpenMutexW(0x00100000, False, name)  # SYNCHRONIZE
    if handle:
        kernel32.CloseHandle(handle)
    return bool(handle)


def set_app_id(app_id: str) -> None:
    """Group the taskbar button with the installed shortcut, under CoralPick's own icon."""
    ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID(w.LPCWSTR(app_id))
