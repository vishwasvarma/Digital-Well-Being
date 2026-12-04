"""CPU and memory measurement for Windows processes."""

import ctypes
import os
import time
from ctypes import wintypes

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)


class FILETIME(ctypes.Structure):
    _fields_ = [
        ("dwLowDateTime", wintypes.DWORD),
        ("dwHighDateTime", wintypes.DWORD),
    ]


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.GetProcessTimes.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(FILETIME),
    ctypes.POINTER(FILETIME),
    ctypes.POINTER(FILETIME),
    ctypes.POINTER(FILETIME),
]
kernel32.GetProcessTimes.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL
psapi.GetProcessMemoryInfo.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
    wintypes.DWORD,
]
psapi.GetProcessMemoryInfo.restype = wintypes.BOOL

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def filetime_to_int(filetime):
    return (filetime.dwHighDateTime << 32) | filetime.dwLowDateTime


def get_process_resource_data(pid):
    """Retrieve cumulative CPU time and working-set memory for one process."""
    handle = kernel32.OpenProcess(
        PROCESS_QUERY_INFORMATION | PROCESS_QUERY_LIMITED_INFORMATION,
        False,
        pid,
    )
    if not handle:
        return None

    try:
        creation = FILETIME()
        exit_time = FILETIME()
        kernel_time = FILETIME()
        user_time = FILETIME()

        success = kernel32.GetProcessTimes(
            handle,
            ctypes.byref(creation),
            ctypes.byref(exit_time),
            ctypes.byref(kernel_time),
            ctypes.byref(user_time),
        )
        if not success:
            return None

        cpu_time = filetime_to_int(kernel_time) + filetime_to_int(user_time)

        memory = PROCESS_MEMORY_COUNTERS()
        memory.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        memory_success = psapi.GetProcessMemoryInfo(
            handle,
            ctypes.byref(memory),
            memory.cb,
        )
        memory_bytes = memory.WorkingSetSize if memory_success else None

        return {
            "cpu_time": cpu_time,
            "creation_id": filetime_to_int(creation),
            "memory_bytes": memory_bytes,
        }
    finally:
        kernel32.CloseHandle(handle)


def take_resource_snapshot(process_ids):
    """Collect resource information for the given process IDs."""
    snapshot = {}
    for pid in process_ids:
        if pid == 0:
            continue
        try:
            data = get_process_resource_data(pid)
            if data is not None:
                snapshot[pid] = data
        except (OSError, ctypes.ArgumentError, OverflowError, ValueError):
            continue
    return snapshot


def measure_process_resources(process_ids=None, interval=1.0):
    """Measure CPU usage using two snapshots.

    CPU usage is normalized across logical CPU cores.
    Memory usage is measured using the working set in MB.
    """
    if process_ids is None:
        from .process_enumerator import list_process_ids

        process_ids = list_process_ids()

    first_snapshot = take_resource_snapshot(process_ids)
    first_time = time.perf_counter()
    time.sleep(interval)
    second_snapshot = take_resource_snapshot(process_ids)
    second_time = time.perf_counter()

    elapsed = second_time - first_time
    logical_cpus = os.cpu_count() or 1
    results = {}

    for pid, second_data in second_snapshot.items():
        first_data = first_snapshot.get(pid)
        cpu_percent = 0.0

        if (
            first_data is not None
            and first_data["creation_id"] == second_data["creation_id"]
            and elapsed > 0
        ):
            cpu_delta = second_data["cpu_time"] - first_data["cpu_time"]
            cpu_seconds = max(0, cpu_delta) / 10_000_000
            cpu_percent = (cpu_seconds / elapsed / logical_cpus) * 100

        memory_bytes = second_data["memory_bytes"]
        memory_mb = (
            round(memory_bytes / (1024 * 1024), 2)
            if memory_bytes is not None
            else None
        )

        results[pid] = {
            "cpu_usage_percent": round(cpu_percent, 2),
            "memory_usage_mb": memory_mb,
        }

    return results


def top_cpu(processes, n=10):
    return sorted(
        processes,
        key=lambda p: p.get("cpu_usage_percent", 0.0) or 0.0,
        reverse=True,
    )[:n]


def top_memory(processes, n=10):
    return sorted(
        processes,
        key=lambda p: (
            p.get("memory_usage_mb") if p.get("memory_usage_mb") is not None else -1
        ),
        reverse=True,
    )[:n]
