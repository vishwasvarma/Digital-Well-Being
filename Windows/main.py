r"""Windows monitoring entry point.

Collects all running processes, separates them into Game / Non-game / Unknown
using the hybrid classifier, and prints a summary. Run once with --once or
continuously with --loop.

Usage:
    python -m Windows.main --once
    python -m Windows.main --loop --interval 30
    python Windows\main.py --once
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
except ImportError:
    # Allow `python Windows\main.py` (no parent package) as well as -m.
    from Windows.monitor import (  # type: ignore
        collect_processes,
        display_top_cpu_processes,
        display_top_memory_processes,
    )
    from Windows.game_classifier import classify_windows_processes  # type: ignore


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


def run_once(use_online=True, use_cache=True, show_details=False):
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

    if show_details:
        try:
            from .monitor import display_process_details
        except ImportError:
            from Windows.monitor import display_process_details  # type: ignore

        display_process_details(processes)


def run_loop(interval, use_online, use_cache):
    print(f"Monitoring every {interval}s. Press Ctrl+C to stop.")
    try:
        while True:
            run_once(use_online=use_online, use_cache=use_cache)
            time.sleep(max(1, interval))
    except KeyboardInterrupt:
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
        "--interval", type=int, default=30, help="Seconds between loop cycles"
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
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    use_online = not args.offline
    use_cache = not args.no_cache

    try:
        if args.loop:
            run_loop(args.interval, use_online, use_cache)
        else:
            run_once(
                use_online=use_online,
                use_cache=use_cache,
                show_details=args.details,
            )
    except Exception:
        print("\nFULL ERROR DETAILS:")
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
