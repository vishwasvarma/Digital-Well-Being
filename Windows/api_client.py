"""Backend API client interface (Phase 5 placeholder).

The FastAPI backend does not exist yet. This client records the intended
request contract and fails safely if a caller tries to use it prematurely.
"""

from dataclasses import dataclass
from typing import Any


class BackendNotConfiguredError(RuntimeError):
    pass


@dataclass
class BackendClient:
    base_url: str = "http://127.0.0.1:8000"
    timeout: float = 10.0

    def _request(self, method, path, payload=None):
        raise BackendNotConfiguredError(
            "Backend API is not implemented yet (planned for Phase 5)."
        )

    def post_processes(self, records: list[dict[str, Any]]):
        return self._request("POST", "/api/processes", records)

    def post_session(self, session: dict[str, Any]):
        return self._request("POST", "/api/sessions", session)
