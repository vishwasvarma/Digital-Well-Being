"""Foreground window inspection."""

import win32gui
import win32process


def get_foreground_window():
    """Return (hwnd, window_title, pid) for the current foreground window."""
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return None, None, None

    try:
        window_title = win32gui.GetWindowText(hwnd) or None
    except Exception:
        window_title = None

    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
    except Exception:
        pid = None

    if not window_title:
        window_title = None

    return hwnd, window_title, pid


def get_active_window_snapshot():
    """Return foreground window info as a dict."""
    hwnd, title, pid = get_foreground_window()
    return {
        "hwnd": hwnd,
        "active_window_title": title,
        "active_pid": pid,
    }
