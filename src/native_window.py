"""The dashboard in a window of its own (pywebview) instead of a browser tab.

The window shows the page the local server already serves, so there is one
dashboard, not two. This module owns only what a browser would otherwise
provide: the frame, its icon, where it was last time, and what closing it means.
"""

import json
import os
from pathlib import Path
from typing import Callable

#: Distinctive on purpose: a second launch finds the open window by this title.
TITLE = "Photosorter dashboard"
ICON = Path(__file__).resolve().parent / "pipeline" / "static" / "assets" / "favicon.ico"
BACKGROUND = "#10130f"
DEFAULT_SIZE = (1500, 900)
MIN_SIZE = (900, 500)


class WindowUnavailable(RuntimeError):
    """No native window can be shown on this machine (package or WebView2 missing)."""


def default_state_dir() -> Path:
    """Per-machine, so outside the Dropbox-synced project folder."""
    base = os.environ.get("LOCALAPPDATA")
    return (Path(base) if base else Path.home()) / "photosorter"


def load_geometry(path: Path) -> dict:
    """The saved size and place; anything unreadable counts as nothing saved."""
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(saved, dict):
        return {}
    geometry = {key: saved[key] for key in ("width", "height", "x", "y")
                if type(saved.get(key)) is int}
    geometry["maximized"] = saved.get("maximized") is True
    return geometry


def save_geometry(path: Path, geometry: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(geometry), encoding="utf-8")
    except OSError:
        pass  # forgetting the window's place must never stop it from closing


def placement(geometry: dict, screens) -> dict:
    """Size, and the position only while its title bar would still be on a screen."""
    width = max(geometry.get("width", DEFAULT_SIZE[0]), MIN_SIZE[0])
    height = max(geometry.get("height", DEFAULT_SIZE[1]), MIN_SIZE[1])
    x, y = geometry.get("x"), geometry.get("y")
    if x is not None and y is not None and any(
            s.x - width + 120 <= x <= s.x + s.width - 120
            and s.y <= y <= s.y + s.height - 60
            for s in screens):
        return {"width": width, "height": height, "x": x, "y": y}
    return {"width": width, "height": height}


def _user32():
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                  ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.LoadImageW.restype = wintypes.HANDLE
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
    return user32


def raise_existing() -> bool:
    """Bring an already open dashboard window forward; False when there is none."""
    user32 = _user32()
    hwnd = user32.FindWindowW(None, TITLE)
    if not hwnd:
        return False
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    return True


def _confirm_close(question: str) -> bool:
    user32 = _user32()
    # MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2: Enter keeps the run going.
    answer = user32.MessageBoxW(user32.FindWindowW(None, TITLE), question, TITLE, 0x4 | 0x30 | 0x100)
    return answer == 6  # IDYES


def _dress_window() -> None:
    """Our icon and a dark title bar; pywebview offers neither on Windows."""
    import ctypes
    from ctypes import wintypes

    user32 = _user32()
    hwnd = user32.FindWindowW(None, TITLE)
    if not hwnd:
        return
    for which, size in ((0, 16), (1, 48)):  # ICON_SMALL, ICON_BIG
        icon = user32.LoadImageW(None, str(ICON), 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
        if icon:
            user32.SendMessageW(hwnd, 0x80, which, icon)  # WM_SETICON
    dark = ctypes.c_int(1)
    ctypes.WinDLL("dwmapi").DwmSetWindowAttribute(
        wintypes.HWND(hwnd), 20, ctypes.byref(dark), ctypes.sizeof(dark))  # USE_IMMERSIVE_DARK_MODE


def show(url: str,
         close_question: Callable[[], str | None] = lambda: None,
         on_open: Callable[[Callable[[], None]], None] | None = None,
         state_dir: Path | None = None) -> None:
    """Show *url* in a native window and block until it is closed.

    Must run on the main thread. *close_question* returns what to ask before
    closing, or None to close at once. *on_open* runs on its own thread once the
    window is up, and is handed a function that closes it without asking.
    """
    import ctypes

    try:
        import webview
        from webview.platforms import winforms
    except Exception as error:  # the package, or the .NET runtime it loads on import
        raise WindowUnavailable(f"pywebview cannot be loaded: {error}") from error
    if not winforms.is_chromium:
        # pywebview would fall back to Internet Explorer, which cannot run the page.
        raise WindowUnavailable("the Microsoft Edge WebView2 runtime is not installed")

    state_dir = state_dir or default_state_dir()
    geometry_path = state_dir / "window.json"
    geometry = load_geometry(geometry_path)
    forced = False

    # Its own taskbar button and icon, rather than python.exe's.
    ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p("Photosorter"))

    window = webview.create_window(
        TITLE, url, min_size=MIN_SIZE, background_color=BACKGROUND, text_select=True,
        zoomable=True, maximized=geometry.get("maximized", False),
        **placement(geometry, webview.screens))

    def window_state() -> str:
        # Asked of the window itself: pywebview's maximized event can arrive
        # after the resize it caused, which would save the full screen as the size.
        return str(window.native.WindowState)

    def resized(width, height):
        if window_state() == "Normal":
            geometry.update(width=int(width), height=int(height))

    def moved(x, y):
        if window_state() == "Normal":
            geometry.update(x=int(x), y=int(y))

    def closing():
        question = None if forced else close_question()
        if question and not _confirm_close(question):
            return False
        geometry["maximized"] = window_state() == "Maximized"
        save_geometry(geometry_path, geometry)
        return True

    def close():
        nonlocal forced
        forced = True
        if not window.events.closed.is_set():
            window.destroy()

    window.events.resized += resized
    window.events.moved += moved
    window.events.shown += _dress_window
    window.events.closing += closing

    # The stored profile is what keeps the Sound switch where it was left.
    webview.start(on_open, (close,) if on_open else None, gui="edgechromium",
                  private_mode=False, storage_path=str(state_dir / "webview"))
