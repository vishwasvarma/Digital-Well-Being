"""In-memory physiological provider used for development and tests.

The synthetic readings intentionally do not represent a real person.  They are
clearly tagged with ``mock`` metadata so they can never be mistaken for
validated measurements.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .base import PhysiologicalDataProvider
from .records import (
    METRIC_HEART_RATE,
    METRIC_HRV,
    METRIC_VENDOR_STRESS,
    PhysiologicalRecord,
    normalize_metric_type,
)


class MockPhysiologicalProvider(PhysiologicalDataProvider):
    """Returns deterministic synthetic heart-rate, HRV and stress readings."""

    name = "mock"
    device = "mock-device"
    description = "Synthetic readings for development and automated tests."

    DEFAULT_METRICS = (METRIC_HEART_RATE, METRIC_HRV, METRIC_VENDOR_STRESS)

    def __init__(
        self,
        metrics: list[str] | tuple[str, ...] | None = None,
        samples: int = 6,
        interval_seconds: int = 300,
    ) -> None:
        super().__init__()
        self.metrics = [
            normalize_metric_type(metric)
            for metric in (metrics or self.DEFAULT_METRICS)
        ]
        self.samples = max(1, int(samples))
        self.interval_seconds = max(1, int(interval_seconds))

    def connect(self) -> bool:
        self._connected = True
        return True

    def get_available_metrics(self) -> list[str]:
        return list(self.metrics)

    def _value_for(self, metric_type: str, index: int) -> float:
        if metric_type == METRIC_HEART_RATE:
            return float(72 + (index % 6) * 4)
        if metric_type == METRIC_HRV:
            return float(58 - (index % 5) * 4)
        if metric_type == METRIC_VENDOR_STRESS:
            return float(30 + (index % 4) * 10)
        return float(50 + index)

    def fetch_records(
        self,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> list[PhysiologicalRecord]:
        if not self._connected:
            raise RuntimeError("MockPhysiologicalProvider is not connected")

        end = end_time or datetime.now(timezone.utc)
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        span = timedelta(seconds=self.interval_seconds) * (self.samples - 1)
        default_start = end - span
        start = start_time or default_start
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)

        records: list[PhysiologicalRecord] = []
        for index in range(self.samples):
            timestamp = end - timedelta(
                seconds=self.interval_seconds * (self.samples - 1 - index)
            )
            if not self._within_range(timestamp, start, end):
                continue
            for metric_type in self.metrics:
                records.append(
                    PhysiologicalRecord(
                        provider=self.name,
                        device=self.device,
                        metric_type=metric_type,
                        metric_value=self._value_for(metric_type, index),
                        timestamp=timestamp,
                        data_quality="good",
                        is_clinically_validated=False,
                        source_metadata={
                            "mock": True,
                            "sequence": index,
                            "note": "Synthetic development data; not real vitals.",
                        },
                    )
                )
        return records
