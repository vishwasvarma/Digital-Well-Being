"""Common physiological data provider interface.

All device-specific integrations (mock, CSV/JSON import and any future
smartwatch bridge) implement :class:`PhysiologicalDataProvider`.  The rest of
the application consumes only canonical :class:`PhysiologicalRecord` objects
through :meth:`fetch_records`, so adding a new device never changes the
downstream schema.
"""

from __future__ import annotations

from datetime import datetime

from .records import PhysiologicalRecord


class PhysiologicalDataProvider:
    """Abstract contract implemented by every physiological data source."""

    #: Short machine-readable provider id (for example ``"mock"``).
    name: str = "base"
    #: Human-readable device/brand label, when one is known.
    device: str | None = None
    #: Short description shown in the provider catalogue.
    description: str = ""

    def __init__(self) -> None:
        self._connected = False

    def connect(self) -> bool:
        """Establish a connection to the underlying source.

        Returns ``True`` when the provider is ready to serve data, otherwise
        ``False``.  Providers must not raise for an expected "not available"
        condition (for example a missing import file).
        """
        raise NotImplementedError

    def get_available_metrics(self) -> list[str]:
        """Return the canonical metric types this provider can supply."""
        raise NotImplementedError

    def fetch_records(
        self,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> list[PhysiologicalRecord]:
        """Return canonical records within the optional ``[start, end]`` window."""
        raise NotImplementedError

    # ------------------------------------------------------------------
    # Lifecycle helpers shared by concrete providers.
    # ------------------------------------------------------------------
    def disconnect(self) -> None:
        """Release any resources held by the provider."""
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    @staticmethod
    def _within_range(
        timestamp: datetime,
        start_time: datetime | None,
        end_time: datetime | None,
    ) -> bool:
        """Return ``True`` when ``timestamp`` falls inside the requested range."""
        if start_time is not None and timestamp < start_time:
            return False
        return not (end_time is not None and timestamp > end_time)

    def __enter__(self) -> "PhysiologicalDataProvider":
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.disconnect()


# Backwards-compatible alias for the previous protocol name.
PhysiologicalProvider = PhysiologicalDataProvider
