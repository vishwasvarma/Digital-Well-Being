"""Windows process enumeration using Tool Help snapshots.

This module is the authoritative source for PID, parent PID, and process name.
It uses native Tool Help APIs because PyWin32 does not expose
CreateToolhelp32Snapshot in the expected location.
"""

import ctypes
from ctypes import wintypes

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
ERROR_NO_MORE_FILES = 18


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.Process32FirstW.restype = wintypes.BOOL
kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.Process32NextW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL


def enumerate_processes():
    """Return a dict keyed by PID with process_name and parent_pid.

    Uses a single Tool Help snapshot. Handles the empty/error case and
    processes that disappear between calls by relying on the snapshot view.
    """
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snapshot or snapshot == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())

    processes = {}
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)

        success = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        if not success:
            err = ctypes.get_last_error()
            if err != ERROR_NO_MORE_FILES:
                raise ctypes.WinError(err)
            return processes

        while success:
            pid = int(entry.th32ProcessID)
            processes[pid] = {
                "pid": pid,
                "parent_pid": int(entry.th32ParentProcessID),
                "process_name": entry.szExeFile or "",
            }
            success = kernel32.Process32NextW(snapshot, ctypes.byref(entry))

        err = ctypes.get_last_error()
        if err not in (0, ERROR_NO_MORE_FILES):
            # Snapshot completed but ended unexpectedly; return what we have.
            pass
    finally:
        kernel32.CloseHandle(snapshot)

    return processes


def get_parent_processes():
    """Backward-compatible map of pid -> parent_pid."""
    return {pid: info["parent_pid"] for pid, info in enumerate_processes().items()}


def list_process_ids():
    """Return a sorted list of PIDs from the Tool Help snapshot."""
    return sorted(enumerate_processes().keys())
