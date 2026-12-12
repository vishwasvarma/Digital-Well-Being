"""Backend API client for the FastAPI backend."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests


class BackendNotConfiguredError(RuntimeError):
    """Raised when the backend API is not reachable."""


class BackendClient:
    def __init__(self, base_url: str = "http://127.0.0.1:8000", timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, method: str, path: str, payload: Any = None):
        try:
            response = requests.request(
                method,
                f"{self.base_url}{path}",
                json=payload,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise BackendNotConfiguredError(f"Backend API request failed: {exc}") from exc
        response.raise_for_status()
        if not response.content:
            return None
        return response.json()

    def post_processes(self, records: list[dict[str, Any]]) -> dict[str, Any] | None:
        return self._request("POST", "/api/processes", records)

    def post_process_samples(self, processes: list[dict[str, Any]], *, top_n: int = 80) -> int:
        """Post a compact set of process samples for the dashboard."""
        rows = [p for p in (processes or []) if p.get("process_id")]
        rows.sort(
            key=lambda p: (
                float(p.get("cpu_usage_percent") or 0.0),
                float(p.get("memory_usage_mb") or 0.0),
            ),
            reverse=True,
        )
        selected = rows[: max(1, int(top_n))]
        ts = datetime.now(timezone.utc).isoformat()
        payload = []
        for p in selected:
            payload.append(
                {
                    "process_id": int(p.get("process_id")),
                    "process_name": p.get("process_name"),
                    "parent_pid": p.get("parent_pid"),
                    "executable_name": p.get("executable_name"),
                    "process_status": p.get("process_status"),
                    "executable_path": p.get("executable_path"),
                    "creation_time": p.get("creation_time"),
                    "running_time": p.get("running_time"),
                    "active_window_title": p.get("active_window_title"),
                    "window_handle": p.get("window_handle"),
                    "cpu_usage_percent": p.get("cpu_usage_percent"),
                    "memory_usage_mb": p.get("memory_usage_mb"),
                    "timestamp": ts,
                }
            )
        if not payload:
            return 0
        self.post_processes(payload)
        return len(payload)

    def post_session(self, session: dict[str, Any]) -> dict[str, Any] | None:
        return self._request("POST", "/api/sessions", session)
