"""In-memory physiological provider used for development and tests."""

from datetime import datetime, timezone

from .base import PhysiologicalProvider


class MockPhysiologicalProvider(PhysiologicalProvider):
    """Returns synthetic heart-rate / HRV readings."""

    name = "mock"

    def is_available(self) -> bool:
        return True

    def fetch_records(self, start_time=None, end_time=None):
        now = datetime.now(timezone.utc)
        records = []
        for index, (metric_type, value) in enumerate(
            (("heart_rate", 78.0), ("hrv", 45.0), ("heart_rate", 82.0))
        ):
            records.append(
                {
                    "provider": self.name,
                    "metric_type": metric_type,
                    "metric_value": value,
                    "unit": "bpm" if metric_type == "heart_rate" else "ms",
                    "timestamp": now,
                    "source_metadata": {"mock": True, "sequence": index},
                }
            )
        return records