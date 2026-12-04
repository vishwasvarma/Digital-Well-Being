"""Process detail retrieval using PyWin32 with native fallbacks."""

import ctypes
import time
from ctypes import wintypes

import win32api
import win32con
import win32process

from .process_enumerator import enumerate_processes

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259


def format_duration(seconds):
    seconds = int(seconds)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    remaining_seconds = seconds % 60
    return f"{hours:02}:{minutes:02}:{remaining_seconds:02}"


def _open_process_handle(pid):
    """Open a process for information; prefer broad access, fall back to limited."""
    access = (
        win32con.PROCESS_QUERY_INFORMATION
        | win32con.PROCESS_VM_READ
    )
    try:
        return win32api.OpenProcess(access, False, pid)
    except Exception:
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return None
        return handle


def _close_handle(handle):
    """Close either a PyWin32 or ctypes handle safely."""
    try:
        if isinstance(handle, int):
            kernel32.CloseHandle(wintypes.HANDLE(handle))
        else:
            win32api.CloseHandle(handle)
    except Exception:
        pass


def _query_full_process_image_name(handle):
    """Native fallback for protected processes, when PyWin32 path lookup fails."""
    try:
        kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        ]
        kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    except AttributeError:
        return None

    buffer = ctypes.create_unicode_buffer(32768)
    size = wintypes.DWORD(len(buffer))
    raw = int(handle) if isinstance(handle, int) else int(handle.handle)
    if not kernel32.QueryFullProcessImageNameW(raw, 0, buffer, ctypes.byref(size)):
        return None
    return buffer.value or None


def _executable_name_from_path(path):
    return path.replace("/", "\\").split("\\")[-1] if path else None


def get_process_details(pid, toolhelp_name=None):
    """Return executable/path/creation/running/status details for one PID."""
    handle = _open_process_handle(pid)
    if handle is None:
        return None

    try:
        executable_path = None
        try:
            executable_path = win32process.GetModuleFileNameEx(handle, 0)
        except Exception:
            executable_path = _query_full_process_image_name(handle)

        if not executable_path:
            return None

        executable_name = _executable_name_from_path(executable_path)

        try:
            process_times = win32process.GetProcessTimes(handle)
            creation_time = process_times["CreationTime"]
            running_seconds = max(0, time.time() - creation_time.timestamp())
            running_time = format_duration(running_seconds)
            creation_text = creation_time.strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            creation_text = None
            running_time = None

        try:
            exit_code = win32process.GetExitCodeProcess(handle)
            process_status = "Running" if exit_code == STILL_ACTIVE else "Not Running"
        except Exception:
            process_status = "Unknown"

        return {
            "pid": pid,
            "executable_name": executable_name,
            "executable_path": executable_path,
            "creation_time": creation_text,
            "running_time": running_time,
            "process_status": process_status,
            "toolhelp_name": toolhelp_name,
        }
    finally:
        _close_handle(handle)


def collect_process_details(limit=None):
    """Collect details for every process currently in the Tool Help snapshot."""
    results = {}
    processes = enumerate_processes()

    for pid, info in processes.items():
        if pid == 0:
            continue
        try:
            details = get_process_details(pid, info["process_name"])
            if details is not None:
                results[pid] = details
        except Exception:
            continue

        if limit is not None and len(results) >= limit:
            break

    return results
