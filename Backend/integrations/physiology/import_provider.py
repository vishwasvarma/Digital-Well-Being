"""Physiological data import provider for local CSV/JSON exports.

Supported exports use a simple, brand-independent column set (aliases are
accepted for convenience)::

    metric_type, metric_value, unit, timestamp, device, data_quality

Every row is converted into a canonical :class:`PhysiologicalRecord`.  Rows
without a usable metric name, value or timestamp are skipped rather than
filled with an invented default.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .base import PhysiologicalDataProvider
from .records import (
    METRIC_UNKNOWN,
    PhysiologicalRecord,
    normalize_metric_type,
    parse_bool,
)

_METRIC_KEYS = ("metric_type", "metric", "type", "measurement", "measurement_type", "metric_name", "name")
_VALUE_KEYS = ("metric_value", "value", "reading", "measurement_value")
_UNIT_KEYS = ("unit", "units")
_TIMESTAMP_KEYS = ("timestamp", "time", "datetime", "date_time", "recorded_at", "measured_at", "date")
_QUALITY_KEYS = ("data_quality", "quality", "reliability", "confidence")
_DEVICE_KEYS = ("device", "device_name", "source_device")
_PROVIDER_KEYS = ("provider", "source", "source_name")
_CLINICAL_KEYS = ("is_clinically_validated", "clinically_validated", "validated")
_METADATA_KEYS = ("source_metadata", "metadata")

_TIMESTAMP_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%m/%d/%Y %H:%M:%S",
    "%m/%d/%Y %H:%M",
)


def _normalize_key(key: Any) -> str:
    return str(key).strip().lower().replace(" ", "_").replace("-", "_")


def _normalize_row(row: dict[str, Any]) -> dict[str, Any]:
    return {_normalize_key(key): value for key, value in row.items()}


def _first(row: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in row and row[key] not in (None, ""):
            return row[key]
    return None


def parse_timestamp(value: Any) -> datetime | None:
    """Parse a timestamp without inventing one when it is missing."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value).strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return parsed.astimezone(timezone.utc) if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    for fmt in _TIMESTAMP_FORMATS:
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def parse_value(value: Any) -> float | None:
    """Convert a value to float, returning ``None`` when it is not numeric."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class ImportPhysiologicalProvider(PhysiologicalDataProvider):
    """Reads physiological records from a local CSV or JSON export."""

    name = "import"
    description = "Reads physiology records from a local CSV or JSON export file."

    SUPPORTED_EXTENSIONS = (".csv", ".json")

    def __init__(self, source_path: str | Path | None = None, device: str | None = None) -> None:
        super().__init__()
        self.source_path = Path(source_path).expanduser() if source_path else None
        self.device = device
        self._rows_cache: list[dict[str, Any]] | None = None

    def connect(self) -> bool:
        if self.source_path is None or not self.source_path.is_file():
            self._connected = False
            return False
        if self.source_path.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
            self._connected = False
            return False
        self._rows_cache = None
        self._connected = True
        return True

    def disconnect(self) -> None:
        self._rows_cache = None
        super().disconnect()

    def _load_rows(self) -> list[dict[str, Any]]:
        if self._rows_cache is not None:
            return self._rows_cache
        if self.source_path is None:
            self._rows_cache = []
            return self._rows_cache

        suffix = self.source_path.suffix.lower()
        if suffix == ".json":
            rows = self._load_json(self.source_path)
        elif suffix == ".csv":
            rows = self._load_csv(self.source_path)
        else:
            rows = []
        self._rows_cache = [_normalize_row(row) for row in rows]
        return self._rows_cache

    @staticmethod
    def _load_json(path: Path) -> list[dict[str, Any]]:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, list):
            rows = data
        elif isinstance(data, dict):
            rows = data.get("records") or data.get("data") or []
        else:
            rows = []
        return [row for row in rows if isinstance(row, dict)]

    @staticmethod
    def _load_csv(path: Path) -> list[dict[str, Any]]:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))

    def get_available_metrics(self) -> list[str]:
        if not self._connected:
            return []
        metrics: list[str] = []
        for index, row in enumerate(self._load_rows()):
            record = self._row_to_record(row, index)
            if record is None or record.metric_type in metrics:
                continue
            metrics.append(record.metric_type)
        return metrics

    def _row_to_record(self, row: dict[str, Any], index: int) -> PhysiologicalRecord | None:
        raw_metric = _first(row, _METRIC_KEYS)
        metric_type = normalize_metric_type(raw_metric)
        if metric_type == METRIC_UNKNOWN:
            return None

        value = parse_value(_first(row, _VALUE_KEYS))
        if value is None:
            return None

        timestamp = parse_timestamp(_first(row, _TIMESTAMP_KEYS))
        if timestamp is None:
            return None

        metadata: dict[str, Any] = {
            "source_file": self.source_path.name if self.source_path else None,
            "row_index": index,
        }
        raw_metadata = _first(row, _METADATA_KEYS)
        if isinstance(raw_metadata, dict):
            metadata.update(raw_metadata)
        elif isinstance(raw_metadata, str) and raw_metadata.strip():
            try:
                parsed_metadata = json.loads(raw_metadata)
                if isinstance(parsed_metadata, dict):
                    metadata.update(parsed_metadata)
            except ValueError:
                metadata["raw_metadata"] = raw_metadata

        return PhysiologicalRecord(
            provider=str(_first(row, _PROVIDER_KEYS) or self.name),
            device=_first(row, _DEVICE_KEYS) or self.device,
            metric_type=metric_type,
            metric_value=value,
            unit=_first(row, _UNIT_KEYS),
            timestamp=timestamp,
            data_quality=_first(row, _QUALITY_KEYS) or "unknown",
            is_clinically_validated=parse_bool(_first(row, _CLINICAL_KEYS), default=False),
            original_metric_name=str(raw_metric),
            source_metadata=metadata,
        )

    def fetch_records(
        self,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> list[PhysiologicalRecord]:
        if not self._connected:
            raise RuntimeError("ImportPhysiologicalProvider is not connected")

        records: list[PhysiologicalRecord] = []
        for index, row in enumerate(self._load_rows()):
            record = self._row_to_record(row, index)
            if record is None:
                continue
            if self._within_range(record.timestamp, start_time, end_time):
                records.append(record)
        records.sort(key=lambda item: item.timestamp)
        return records
