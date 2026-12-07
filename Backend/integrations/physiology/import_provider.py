"""Physiological data import provider for local file exports."""

import csv
import json
from datetime import datetime

from .base import PhysiologicalProvider


class ImportPhysiologicalProvider(PhysiologicalProvider):
    """Reads physiological records from a local JSON or CSV export."""

    name = "import"

    def __init__(self, source_path: str | None = None):
        self.source_path = source_path

    def is_available(self) -> bool:
        return bool(self.source_path)

    def _parse_timestamp(self, value):
        if isinstance(value, datetime):
            return value
        try:
            return datetime.fromisoformat(str(value))
        except ValueError:
            return None

    def _from_json(self) -> list[dict]:
        records = []
        with open(self.source_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        rows = data if isinstance(data, list) else data.get("records") or []
        for row in rows:
            records.append(
                {
                    "provider": row.get("provider") or self.name,
                    "metric_type": row.get("metric_type") or "heart_rate",
                    "metric_value": float(row.get("metric_value") or 0.0),
                    "unit": row.get("unit"),
                    "timestamp": self._parse_timestamp(row.get("timestamp")),
                    "source_metadata": row.get("source_metadata") or {},
                }
            )
        return records

    def _from_csv(self) -> list[dict]:
        records = []
        with open(self.source_path, "r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                records.append(
                    {
                        "provider": row.get("provider") or self.name,
                        "metric_type": row.get("metric_type") or "heart_rate",
                        "metric_value": float(row.get("metric_value") or 0.0),
                        "unit": row.get("unit"),
                        "timestamp": self._parse_timestamp(row.get("timestamp")),
                        "source_metadata": row.get("source_metadata") or {},
                    }
                )
        return records

    def fetch_records(self, start_time=None, end_time=None) -> list[dict]:
        if not self.source_path:
            return []
        if self.source_path.lower().endswith(".json"):
            records = self._from_json()
        elif self.source_path.lower().endswith(".csv"):
            records = self._from_csv()
        else:
            return []
        return [r for r in records if r.get("timestamp") is not None]