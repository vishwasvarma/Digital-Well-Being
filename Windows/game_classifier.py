"""Windows wrapper that connects process collection to the hybrid classifier."""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from Backend.hybrid_classifier import (  # noqa: E402
    classify_processes,
    split_by_classification,
)


def classify_windows_processes(processes, use_online=True, use_cache=True):
    """Classify Windows process records; returns grouped results."""
    results = classify_processes(
        processes,
        use_online=use_online,
        use_cache=use_cache,
    )
    # attach classification metadata to the original process records (in-place)
    by_pid = {p.get("process_id"): p for p in processes}
    for result in results:
        proc = by_pid.get(result.get("process_id"))
        if proc is not None:
            proc.update({
                "classification": result.get("classification"),
                "game_name": result.get("game_name"),
                "detection_source": result.get("detection_source"),
                "confidence": result.get("confidence"),
                "classification_reason": result.get("reason"),
            })
    return split_by_classification(results)


__all__ = ["classify_windows_processes", "classify_processes", "split_by_classification"]
