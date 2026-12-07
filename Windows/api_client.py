"""Backend API client for the FastAPI backend (Phase 5)."""

from typing import Any

import requests


class BackendNotConfiguredError(RuntimeError):
    """Raised when the backend API is not reachable."""


class BackendClient:
    def __init__(self, base_url: str = "http://127.0.0.1:8000", timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None):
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

    def post_session(self, session: dict[str, Any]) -> dict[str, Any] | None:
        return self._request("POST", "/api/sessions", session)
