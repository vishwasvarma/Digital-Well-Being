
import os
import time
import ctypes
import traceback
from ctypes import wintypes

import win32api
import win32con
import win32gui
import win32process



kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)


class FILETIME(ctypes.Structure):

    _fields_ = [
        ("dwLowDateTime", wintypes.DWORD),
        ("dwHighDateTime", wintypes.DWORD)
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
        ("PeakPagefileUsage", ctypes.c_size_t)
    ]



# 3. CONFIGURE WINDOWS API FUNCTIONS


kernel32.OpenProcess.argtypes = [
    wintypes.DWORD,
    wintypes.BOOL,
    wintypes.DWORD
]
kernel32.OpenProcess.restype = wintypes.HANDLE


kernel32.GetProcessTimes.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(FILETIME),
    ctypes.POINTER(FILETIME),
    ctypes.POINTER(FILETIME),
    ctypes.POINTER(FILETIME)
]
kernel32.GetProcessTimes.restype = wintypes.BOOL


kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL


psapi.GetProcessMemoryInfo.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
    wintypes.DWORD
]
psapi.GetProcessMemoryInfo.restype = wintypes.BOOL



# 4. GET PROCESS ID AND PARENT PROCESS ID


def get_parent_processes():

    """Retrieve PID and Parent PID using Windows API."""

    create_snapshot = kernel32.CreateToolhelp32Snapshot

    create_snapshot.argtypes = [
        wintypes.DWORD,
        wintypes.DWORD
    ]
    create_snapshot.restype = wintypes.HANDLE

    process_first = kernel32.Process32FirstW

    process_first.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(PROCESSENTRY32W)
    ]
    process_first.restype = wintypes.BOOL

    process_next = kernel32.Process32NextW

    process_next.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(PROCESSENTRY32W)
    ]
    process_next.restype = wintypes.BOOL

    TH32CS_SNAPPROCESS = 0x00000002

    snapshot = create_snapshot(TH32CS_SNAPPROCESS, 0)

    invalid_handle = ctypes.c_void_p(-1).value

    if not snapshot or snapshot == invalid_handle:
        raise ctypes.WinError(ctypes.get_last_error())

    parent_map = {}

    try:

        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)

        success = process_first(
            snapshot,
            ctypes.byref(entry)
        )

        while success:

            pid = entry.th32ProcessID
            parent_pid = entry.th32ParentProcessID

            parent_map[pid] = parent_pid

            success = process_next(
                snapshot,
                ctypes.byref(entry)
            )

    finally:

        kernel32.CloseHandle(snapshot)

    return parent_map



# 5. GET ACTIVE WINDOW DETAILS


def get_foreground_window():

    """Get current foreground window information."""

    hwnd = win32gui.GetForegroundWindow()

    if not hwnd:
        return None, None, None

    window_title = win32gui.GetWindowText(hwnd)

    _, pid = win32process.GetWindowThreadProcessId(hwnd)

    return hwnd, window_title, pid



# 6. FORMAT RUNNING TIME


def format_duration(seconds):

    """Convert seconds into HH:MM:SS format."""

    seconds = int(seconds)

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    remaining_seconds = seconds % 60

    return (
        f"{hours:02}:"
        f"{minutes:02}:"
        f"{remaining_seconds:02}"
    )



# 7. CONVERT WINDOWS FILETIME


def filetime_to_int(filetime):

    return (
        filetime.dwHighDateTime << 32
    ) | filetime.dwLowDateTime



# 8. GET CPU AND MEMORY INFORMATION FOR ONE PROCESS


def get_process_resource_data(pid):

    """Retrieve cumulative CPU time and working-set memory."""

    PROCESS_QUERY_INFORMATION = 0x0400
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

    handle = kernel32.OpenProcess(
        PROCESS_QUERY_INFORMATION |
        PROCESS_QUERY_LIMITED_INFORMATION,
        False,
        pid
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
            ctypes.byref(user_time)
        )

        if not success:
            return None

        cpu_time = (
            filetime_to_int(kernel_time) +
            filetime_to_int(user_time)
        )

        memory = PROCESS_MEMORY_COUNTERS()

        memory.cb = ctypes.sizeof(
            PROCESS_MEMORY_COUNTERS
        )

        memory_success = psapi.GetProcessMemoryInfo(
            handle,
            ctypes.byref(memory),
            memory.cb
        )

        memory_bytes = (
            memory.WorkingSetSize
            if memory_success else None
        )

        return {
            "cpu_time": cpu_time,
            "creation_id": filetime_to_int(creation),
            "memory_bytes": memory_bytes
        }

    finally:

        kernel32.CloseHandle(handle)



# 9. TAKE RESOURCE SNAPSHOT


def take_resource_snapshot():

    """Collect resource information for accessible processes."""

    snapshot = {}

    process_ids = win32process.EnumProcesses()

    for pid in process_ids:

        if pid == 0:
            continue

        try:

            data = get_process_resource_data(pid)

            if data is not None:
                snapshot[pid] = data

        except (OSError, ctypes.ArgumentError):
            continue

    return snapshot



# 10. MEASURE CPU AND MEMORY USAGE


def measure_process_resources(interval=1.0):

    """
    Measure CPU usage using two snapshots.

    CPU usage is normalized across logical CPU cores.
    Memory usage is measured using the working set.
    """

    print("\nCollecting process resource information...")

    first_snapshot = take_resource_snapshot()

    first_time = time.perf_counter()

    time.sleep(interval)

    second_snapshot = take_resource_snapshot()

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

            cpu_delta = (
                second_data["cpu_time"] -
                first_data["cpu_time"]
            )

            cpu_seconds = max(0, cpu_delta) / 10_000_000

            cpu_percent = (
                cpu_seconds / elapsed / logical_cpus
            ) * 100

        memory_bytes = second_data["memory_bytes"]

        memory_mb = (
            round(memory_bytes / (1024 * 1024), 2)
            if memory_bytes is not None else None
        )

        results[pid] = {
            "cpu_usage_percent": round(cpu_percent, 2),
            "memory_usage_mb": memory_mb
        }

    print("Resource measurement completed.")

    return results



# 11. EXTRACT PROCESS INFORMATION


def extract_processes(limit=None):

    """Extract process information and resource measurements."""

    processes = []

    # Measure CPU and memory first
    resource_data = measure_process_resources(interval=1.0)

    # Retrieve parent process information
    parent_map = get_parent_processes()

    # Retrieve active window information
    active_hwnd, active_title, active_pid = (
        get_foreground_window()
    )

    # Retrieve process IDs
    process_ids = win32process.EnumProcesses()

    print("\nExtracting process details...")

    for pid in process_ids:

        if pid == 0:
            continue

        handle = None

        try:

            # Open process
            handle = win32api.OpenProcess(
                win32con.PROCESS_QUERY_INFORMATION |
                win32con.PROCESS_VM_READ,
                False,
                pid
            )

            # Get executable path
            executable_path = (
                win32process.GetModuleFileNameEx(handle, 0)
            )

            if not executable_path:
                continue

            # Get executable name
            executable_name = executable_path.split("\\")[-1]

            process_name = executable_name

            # Get creation time
            process_times = win32process.GetProcessTimes(handle)

            creation_time = process_times["CreationTime"]

            # Calculate running time
            creation_timestamp = creation_time.timestamp()

            running_seconds = max(
                0,
                time.time() - creation_timestamp
            )

            running_duration = format_duration(
                running_seconds
            )

            # Get process status
            exit_code = win32process.GetExitCodeProcess(handle)

            process_status = (
                "Running" if exit_code == 259
                else "Not Running"
            )

            # Get parent PID
            parent_pid = parent_map.get(pid)

            # Get active window information
            if pid == active_pid:

                window_handle = active_hwnd
                window_title = active_title

            else:

                window_handle = None
                window_title = None

            # Get CPU and memory measurements
            metrics = resource_data.get(pid, {})

            cpu_usage = metrics.get(
                "cpu_usage_percent", 0.0
            )

            memory_usage = metrics.get(
                "memory_usage_mb"
            )

            # Store extracted information
            process_info = {

                "process_id": pid,

                "process_name": process_name,

                "parent_pid": parent_pid,

                "executable_name": executable_name,

                "process_status": process_status,

                "executable_path": executable_path,

                "creation_time": creation_time.strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),

                "running_time": running_duration,

                "active_window_title": window_title,

                "window_handle": window_handle,

                "cpu_usage_percent": cpu_usage,

                "memory_usage_mb": memory_usage
            }

            processes.append(process_info)

        except Exception:
            # Skip inaccessible or terminated processes
            continue

        finally:

            if handle is not None:
                win32api.CloseHandle(handle)

        # Optional process limit
        if limit is not None and len(processes) >= limit:
            break

    print("Process extraction completed.")

    return processes



# 12. DISPLAY TOP 10 CPU-CONSUMING PROCESSES


def display_top_cpu_processes(processes):

    cpu_ranked = sorted(
        processes,
        key=lambda p: p["cpu_usage_percent"],
        reverse=True
    )

    print("\n" + "=" * 100)

    print("                 TOP 10 CPU-CONSUMING PROCESSES")

    print("=" * 100)

    print(
        f"{'Rank':<8}"
        f"{'Process Name':<35}"
        f"{'PID':<12}"
        f"{'CPU Usage (%)':>18}"
    )

    print("-" * 100)

    for index, process in enumerate(cpu_ranked[:10], start=1):

        print(
            f"{index:<8}"
            f"{process['process_name']:<35}"
            f"{process['process_id']:<12}"
            f"{process['cpu_usage_percent']:>18.2f}"
        )



# 13. DISPLAY TOP 10 MEMORY-CONSUMING PROCESSES


def display_top_memory_processes(processes):

    memory_ranked = sorted(
        processes,
        key=lambda p: (
            p["memory_usage_mb"]
            if p["memory_usage_mb"] is not None else -1
        ),
        reverse=True
    )

    print("\n" + "=" * 100)

    print("               TOP 10 MEMORY-CONSUMING PROCESSES")

    print("=" * 100)

    print(
        f"{'Rank':<8}"
        f"{'Process Name':<35}"
        f"{'PID':<12}"
        f"{'Memory (MB)':>18}"
    )

    print("-" * 100)

    for index, process in enumerate(memory_ranked[:10], start=1):

        memory = process["memory_usage_mb"]

        memory_text = (
            f"{memory:.2f}"
            if memory is not None else "Unavailable"
        )

        print(
            f"{index:<8}"
            f"{process['process_name']:<35}"
            f"{process['process_id']:<12}"
            f"{memory_text:>18}"
        )



# 14. DISPLAY FULL PROCESS INFORMATION


def display_process_details(processes):

    print("\n" + "=" * 100)

    print("                    PROCESS DETAILS")

    print("=" * 100)

    for index, process in enumerate(processes, start=1):

        print(f"\nPROCESS {index}")

        print("-" * 100)

        for field, value in process.items():

            print(f"{field:<25}: {value}")

    print("\n" + "=" * 100)

    print(f"TOTAL ACCESSIBLE PROCESSES: {len(processes)}")

    print("=" * 100)



if __name__ == "__main__":

    try:

        extracted_processes = extract_processes()

        # Display CPU ranking
        display_top_cpu_processes(extracted_processes)

        # Display memory ranking
        display_top_memory_processes(extracted_processes)

        # Display complete extracted process information
        display_process_details(extracted_processes)

    except Exception:

        print("\nFULL ERROR DETAILS:")

        traceback.print_exc()
