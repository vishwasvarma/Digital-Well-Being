"""Windows monitoring entry point.

Collects running processes, classifies games, tracks sessions, and optionally
syncs process samples to the local FastAPI backend for the dashboard.

Usage:
    python -m Windows.main --once
    python -m Windows.main --loop --interval 10
    python -m Windows.main --loop --interval 10 --api http://127.0.0.1:8000
"""

import argparse
import os
import sys
import time
import traceback

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

try:
    from .monitor import (
        collect_processes,
        display_top_cpu_processes,
        display_top_memory_processes,
    )
    from .game_classifier import classify_windows_processes
    from .session_tracker import SessionTracker
    from .api_client import BackendClient, BackendNotConfiguredError
except ImportError:
    # Allow python Windows\main.py (no parent package) as well as -m.
    from Windows.monitor import (  # type: ignore
        collect_processes,
        display_top_cpu_processes,
        display_top_memory_processes,
    )
    from Windows.game_classifier import classify_windows_processes  # type: ignore
    from Windows.session_tracker import SessionTracker  # type: ignore
    from Windows.api_client import BackendClient, BackendNotConfiguredError  # type: ignore


def collect_and_classify(use_online=True, use_cache=True, resource_interval=1.0):
    processes = collect_processes(
        resource_interval=resource_interval, include_resources=True
    )
    grouped = classify_windows_processes(
        processes, use_online=use_online, use_cache=use_cache
    )
    return processes, grouped


def _print_group(title, results, include_game_name=False):
    print("\n" + "=" * 100)
    print(f"{title} ({len(results)})")
    print("=" * 100)
    if not results:
        print("  (none)")
        return

    print(
        f"{'Process Name':<35}"
        f"{'PID':<10}"
        f"{'Source':<22}"
        f"{'Confidence':>10}"
        + (f"  {'Game':<30}" if include_game_name else "")
    )
    print("-" * 100)
    for item in results:
        line = (
            f"{str(item.get('process_name') or '')[:34]:<35}"
            f"{str(item.get('process_id') or ''):<10}"
            f"{str(item.get('detection_source') or '-'): <22}"
            f"{float(item.get('confidence') or 0.0):>10.2f}"
        )
        if include_game_name:
            line += f"  {str(item.get('game_name') or '-'):<30}"
        print(line)


def _format_duration(seconds):
    seconds = int(max(0, seconds or 0))
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def _print_sessions(tracker, session_event=None):
    active = tracker.get_active()
    history = tracker.get_history(limit=10)
    print("\n" + "=" * 100)
    print(f"ACTIVE GAME SESSIONS ({len(active)})")
    print("=" * 100)
    if not active:
        print("  (none)")
    else:
        print(f"{'Game':<30}{'PIDs':<24}{'Started (UTC)':<26}{'Status':<12}{'Samples':>8}")
        print("-" * 100)
        for s in active:
            pids = ",".join(str(p) for p in (s.get("process_ids") or [])[:4])
            if len(s.get("process_ids") or []) > 4:
                pids += ",..."
            summary = s.get("resource_summary") or {}
            print(
                f"{str(s.get('game_name') or '')[:29]:<30}"
                f"{pids[:23]:<24}"
                f"{str(s.get('start_time') or '')[:25]:<26}"
                f"{str(s.get('session_status') or ''):<12}"
                f"{int(summary.get('sample_count') or 0):>8}"
            )

    if session_event:
        for label in ("started", "ended"):
            items = session_event.get(label) or []
            if items:
                print(f"\nSessions {label}: " + ", ".join(
                    f"{i.get('game_name')} ({i.get('session_status')}, {_format_duration(i.get('duration_seconds'))})"
                    for i in items
                ))

    print("\n" + "=" * 100)
    print("RECENT SESSION HISTORY (latest 10)")
    print("=" * 100)
    if not history:
        print("  (none)")
        return
    print(f"{'Game':<30}{'Status':<12}{'Duration':<12}{'Start (UTC)':<26}{'Source':<18}")
    print("-" * 100)
    for s in history:
        print(
            f"{str(s.get('game_name') or '')[:29]:<30}"
            f"{str(s.get('session_status') or ''):<12}"
            f"{_format_duration(s.get('duration_seconds')):<12}"
            f"{str(s.get('start_time') or '')[:25]:<26}"
            f"{str(s.get('detection_source') or '-')[:17]:<18}"
        )


def _sync_processes_to_backend(api_client, processes):
    if api_client is None:
        return 0
    return api_client.post_process_samples(processes, top_n=80)


def run_once(use_online=True, use_cache=True, show_details=False, tracker=None, api_client=None):
    processes, grouped = collect_and_classify(
        use_online=use_online, use_cache=use_cache
    )

    print(f"\nCollected {len(processes)} accessible processes.")

    games = sorted(
        grouped.get("Game", []),
        key=lambda item: item.get("cpu_usage_percent") or 0.0,
        reverse=True,
    )
    _print_group("GAMES DETECTED", games, include_game_name=True)
    _print_group("NON-GAMES (known)", grouped.get("Non-game", []))
    _print_group("UNKNOWN (insufficient evidence)", grouped.get("Unknown", []))

    display_top_cpu_processes(processes)
    display_top_memory_processes(processes)

    session_event = None
    if tracker is not None:
        process_by_pid = {p.get("process_id"): p for p in processes}
        session_event = tracker.sync(grouped.get("Game", []), process_by_pid=process_by_pid)
        _print_sessions(tracker, session_event=session_event)

    if api_client is not None:
        try:
            count = _sync_processes_to_backend(api_client, processes)
            print(f"\nBackend sync: posted {count} process samples to {api_client.base_url}")
        except Exception as exc:
            print(f"\nBackend sync warning: {exc}")

    if show_details:
        try:
            from .monitor import display_process_details
        except ImportError:
            from Windows.monitor import display_process_details  # type: ignore

        display_process_details(processes)
    return processes, grouped, session_event


def run_loop(interval, use_online, use_cache, api_client=None):
    print(f"Monitoring every {interval}s. Press Ctrl+C to stop.")
    tracker = SessionTracker()
    resumed = tracker.load_active_sessions()
    if resumed:
        print(f"Resumed {resumed} active session(s) from previous run (will close if not running).")
    try:
        while True:
            run_once(use_online=use_online, use_cache=use_cache, tracker=tracker, api_client=api_client)
            time.sleep(max(1, interval))
    except KeyboardInterrupt:
        ended = tracker.end_all(status="ended")
        if ended:
            print(f"\nClosed {len(ended)} active session(s) on shutdown.")
        print("\nStopping monitor (graceful shutdown).")


def build_parser():
    parser = argparse.ArgumentParser(
        description="Windows Digital Well-Being process monitor"
    )
    parser.add_argument(
        "--once", action="store_true", help="Run a single collection cycle"
    )
    parser.add_argument(
        "--loop", action="store_true", help="Run continuously until Ctrl+C"
    )
    parser.add_argument(
        "--interval", type=int, default=10, help="Seconds between loop cycles (default: 10)"
    )
    parser.add_argument(
        "--offline", action="store_true", help="Disable online game lookup"
    )
    parser.add_argument(
        "--no-cache", action="store_true", help="Ignore and skip the SQLite cache"
    )
    parser.add_argument(
        "--details", action="store_true", help="Print full process details"
    )
    parser.add_argument(
        "--api", default="http://127.0.0.1:8000", help="Backend base URL for dashboard sync (set empty to disable)"
    )
    parser.add_argument(
        "--no-api", action="store_true", help="Disable posting process samples to backend"
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    use_online = not args.offline
    use_cache = not args.no_cache
    api_client = None
    if not args.no_api and str(args.api).strip():
        api_client = BackendClient(base_url=args.api)

    try:
        if args.loop:
            run_loop(args.interval, use_online, use_cache, api_client=api_client)
        else:
            tracker = SessionTracker()
            tracker.load_active_sessions()
            run_once(
                use_online=use_online,
                use_cache=use_cache,
                show_details=args.details,
                tracker=tracker,
                api_client=api_client,
            )
            # For --once, leave still-running games as active (not ended); do not close.
    except Exception:
        print("\nFULL ERROR DETAILS:")
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
