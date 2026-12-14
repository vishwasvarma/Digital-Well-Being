"""Orchestrates Windows process monitoring.

This module keeps the original 12 process fields and existing value shapes.
"""

from .process_details import collect_process_details
from .process_enumerator import enumerate_processes
from .resource_monitor import measure_process_resources, top_cpu, top_memory
from .window_monitor import get_active_window_snapshot


PROCESS_FIELDS = [
    "process_id",
    "process_name",
    "parent_pid",
    "executable_name",
    "process_status",
    "executable_path",
    "creation_time",
    "running_time",
    "active_window_title",
    "window_handle",
    "cpu_usage_percent",
    "memory_usage_mb",
]


def collect_processes(limit=None, resource_interval=1.0, include_resources=True):
    """Collect process records with the original 12-field schema."""
    process_map = enumerate_processes()
    process_ids = list(process_map.keys())

    resource_data = {}
    if include_resources:
        resource_data = measure_process_resources(
            process_ids=process_ids,
            interval=resource_interval,
        )

    window = get_active_window_snapshot()
    active_pid = window["active_pid"]
    active_hwnd = window["hwnd"]
    active_title = window["active_window_title"]

    details = collect_process_details(limit=limit)

    records = []
    for pid, detail in details.items():
        if pid == 0:
            continue

        enum_info = process_map.get(pid, {})
        metrics = resource_data.get(pid, {})

        # Preserve old behavior: process_name matched executable_name.
        process_name = detail.get("executable_name")

        record = {
            "process_id": pid,
            "process_name": process_name,
            "parent_pid": enum_info.get("parent_pid"),
            "executable_name": detail.get("executable_name"),
            "process_status": detail.get("process_status"),
            "executable_path": detail.get("executable_path"),
            "creation_time": detail.get("creation_time"),
            "running_time": detail.get("running_time"),
            "active_window_title": active_title if pid == active_pid else None,
            "window_handle": active_hwnd if pid == active_pid else None,
            "cpu_usage_percent": metrics.get("cpu_usage_percent", 0.0),
            "memory_usage_mb": metrics.get("memory_usage_mb"),
        }
        records.append(record)

        if limit is not None and len(records) >= limit:
            break

    return records


def extract_processes(limit=None):
    """Compatibility name for the old monitor API."""
    return collect_processes(limit=limit, resource_interval=1.0, include_resources=True)


def display_top_cpu_processes(processes, n=10):
    ranked = top_cpu(processes, n=n)
    print("\n" + "=" * 100)
    print("                 TOP 10 CPU-CONSUMING PROCESSES")
    print("=" * 100)
    print(f"{'Rank':<8}{'Process Name':<35}{'PID':<12}{'CPU Usage (%)':>18}")
    print("-" * 100)
    for index, process in enumerate(ranked, start=1):
        print(
            f"{index:<8}"
            f"{str(process.get('process_name', ''))[:34]:<35}"
            f"{str(process.get('process_id', '')):<12}"
            f"{float(process.get('cpu_usage_percent', 0.0) or 0.0):>18.2f}"
        )


def display_top_memory_processes(processes, n=10):
    ranked = top_memory(processes, n=n)
    print("\n" + "=" * 100)
    print("               TOP 10 MEMORY-CONSUMING PROCESSES")
    print("=" * 100)
    print(f"{'Rank':<8}{'Process Name':<35}{'PID':<12}{'Memory (MB)':>18}")
    print("-" * 100)
    for index, process in enumerate(ranked, start=1):
        memory = process.get("memory_usage_mb")
        memory_text = f"{memory:.2f}" if memory is not None else "Unavailable"
        print(
            f"{index:<8}"
            f"{str(process.get('process_name', ''))[:34]:<35}"
            f"{str(process.get('process_id', '')):<12}"
            f"{memory_text:>18}"
        )


def display_process_details(processes):
    print("\n" + "=" * 100)
    print("                    PROCESS DETAILS")
    print("=" * 100)
    for index, process in enumerate(processes, start=1):
        print(f"\nPROCESS {index}")
        print("-" * 100)
        for field in PROCESS_FIELDS:
            print(f"{field:<25}: {process.get(field)}")
    print("\n" + "=" * 100)
    print(f"TOTAL ACCESSIBLE PROCESSES: {len(processes)}")
    print("=" * 100)
