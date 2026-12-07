"""Abstract physiological data provider interface."""

from datetime import datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class PhysiologicalProvider(Protocol):
    """Contract implemented by mock and device-specific providers."""

    name: str

    def is_available(self) -> bool:
        ...

    def fetch_records(
        self, start_time: datetime | None = None, end_time: datetime | None = None
    ) -> list[dict]:
        ...