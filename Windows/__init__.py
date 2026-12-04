"""Windows monitoring package.

Modules:
    process_enumerator - Tool Help process enumeration
    process_details    - executable/path/status details
    window_monitor     - foreground window information
    resource_monitor   - CPU and memory measurement
    monitor            - orchestrator producing 12-field process records
    game_classifier    - bridge to the hybrid classifier
    session_tracker    - Phase 4 placeholder (no persistence yet)
    api_client         - Phase 5 placeholder (backend not built yet)
"""

__all__ = [
    "process_enumerator",
    "process_details",
    "window_monitor",
    "resource_monitor",
    "monitor",
    "game_classifier",
    "session_tracker",
    "api_client",
]
