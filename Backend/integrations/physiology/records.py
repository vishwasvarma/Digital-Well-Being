"""Brand-independent physiological data format and normalization helpers.

Every provider (mock, file import or a future smartwatch integration) converts
its raw readings into :class:`PhysiologicalRecord` objects.  The rest of the
application only ever sees this canonical shape, so switching devices never
changes the stored schema.

Design rules encoded here:

* A record always carries a value, unit, timestamp, provider and device.
* Missing or invalid values are never fabricated.  Callers must skip them.
* Smartwatch/vendor "stress" values are kept as their own metric type and are
  never marked as clinically validated.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

# Canonical metric types (brand independent).
METRIC_HEART_RATE = "heart_rate"
METRIC_HRV = "hrv"
METRIC_VENDOR_STRESS = "vendor_stress_score"
METRIC_SPO2 = "spo2"
METRIC_SKIN_TEMPERATURE = "skin_temperature"
METRIC_RESPIRATORY_RATE = "respiratory_rate"
METRIC_ACTIVITY_STEPS = "activity_steps"
METRIC_UNKNOWN = "unknown"

KNOWN_METRICS: tuple[str, ...] = (
    METRIC_HEART_RATE,
    METRIC_HRV,
    METRIC_VENDOR_STRESS,
    METRIC_SPO2,
    METRIC_SKIN_TEMPERATURE,
    METRIC_RESPIRATORY_RATE,
    METRIC_ACTIVITY_STEPS,
)

# Standard units for known metrics.  Used only to fill a missing unit for a
# metric whose unit is unambiguous; unknown metrics keep whatever they declare.
CANONICAL_UNITS: dict[str, str | None] = {
    METRIC_HEART_RATE: "bpm",
    METRIC_HRV: "ms",
    METRIC_VENDOR_STRESS: None,
    METRIC_SPO2: "%",
    METRIC_SKIN_TEMPERATURE: "°C",
    METRIC_RESPIRATORY_RATE: "breaths/min",
    METRIC_ACTIVITY_STEPS: "count",
}

# Data quality levels used to describe the reliability of a reading.
QUALITY_GOOD = "good"
QUALITY_FAIR = "fair"
QUALITY_POOR = "poor"
QUALITY_UNKNOWN = "unknown"
QUALITY_LEVELS = (QUALITY_GOOD, QUALITY_FAIR, QUALITY_POOR, QUALITY_UNKNOWN)

_METRIC_ALIASES: dict[str, str] = {
    "heart_rate": METRIC_HEART_RATE,
    "heartrate": METRIC_HEART_RATE,
    "heart_rate_bpm": METRIC_HEART_RATE,
    "hr": METRIC_HEART_RATE,
    "bpm": METRIC_HEART_RATE,
    "pulse": METRIC_HEART_RATE,
    "hrv": METRIC_HRV,
    "heart_rate_variability": METRIC_HRV,
    "rmssd": METRIC_HRV,
    "sdnn": METRIC_HRV,
    "pnn50": METRIC_HRV,
    "stress": METRIC_VENDOR_STRESS,
    "stress_score": METRIC_VENDOR_STRESS,
    "stress_level": METRIC_VENDOR_STRESS,
    "vendor_stress": METRIC_VENDOR_STRESS,
    "vendor_stress_score": METRIC_VENDOR_STRESS,
    "spo2": METRIC_SPO2,
    "sp02": METRIC_SPO2,
    "blood_oxygen": METRIC_SPO2,
    "oxygen_saturation": METRIC_SPO2,
    "skin_temperature": METRIC_SKIN_TEMPERATURE,
    "temperature": METRIC_SKIN_TEMPERATURE,
    "body_temperature": METRIC_SKIN_TEMPERATURE,
    "respiratory_rate": METRIC_RESPIRATORY_RATE,
    "respiration_rate": METRIC_RESPIRATORY_RATE,
    "breathing_rate": METRIC_RESPIRATORY_RATE,
    "steps": METRIC_ACTIVITY_STEPS,
    "step_count": METRIC_ACTIVITY_STEPS,
    "activity_steps": METRIC_ACTIVITY_STEPS,
}


def normalize_metric_type(raw: Any) -> str:
    """Map a device/export metric name onto a canonical metric type."""
    if raw is None:
        return METRIC_UNKNOWN
    key = re.sub(r"[\s\-/]+", "_", str(raw).strip().lower())
    key = re.sub(r"_+", "_", key).strip("_")
    if not key:
        return METRIC_UNKNOWN
    return _METRIC_ALIASES.get(key, key)


def normalize_quality(raw: Any) -> str:
    """Map a free-form quality label onto one of the known quality levels."""
    if raw is None:
        return QUALITY_UNKNOWN
    key = str(raw).strip().lower()
    if key in ("good", "high", "ok", "valid", "1", "true"):
        return QUALITY_GOOD
    if key in ("fair", "medium", "moderate"):
        return QUALITY_FAIR
    if key in ("poor", "low", "bad", "invalid", "0", "false"):
        return QUALITY_POOR
    return QUALITY_UNKNOWN


def default_unit(metric_type: str) -> str | None:
    """Return the canonical unit for a known metric, else ``None``."""
    return CANONICAL_UNITS.get(metric_type)


def parse_bool(raw: Any, default: bool = False) -> bool:
    """Parse common boolean representations without inventing values."""
    if raw is None:
        return default
    if isinstance(raw, bool):
        return raw
    return str(raw).strip().lower() in ("1", "true", "yes", "y", "on")


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class PhysiologicalRecord:
    """A single, brand-independent physiological measurement."""

    provider: str
    metric_type: str
    metric_value: float
    timestamp: datetime
    unit: str | None = None
    device: str | None = None
    data_quality: str = QUALITY_UNKNOWN
    is_clinically_validated: bool = False
    original_metric_name: str | None = None
    source_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.provider or not str(self.provider).strip():
            raise ValueError("PhysiologicalRecord.provider is required")

        if not isinstance(self.timestamp, datetime):
            raise TypeError("PhysiologicalRecord.timestamp must be a datetime")

        try:
            value = float(self.metric_value)
        except (TypeError, ValueError) as exc:
            raise ValueError("PhysiologicalRecord.metric_value must be numeric") from exc
        if not math.isfinite(value):
            raise ValueError("PhysiologicalRecord.metric_value must be finite")

        original_name = self.original_metric_name or str(self.metric_type)
        canonical = normalize_metric_type(self.metric_type)

        unit = self.unit
        if unit is None or str(unit).strip() == "":
            unit = default_unit(canonical)

        clinically_validated = bool(self.is_clinically_validated)
        # A vendor stress score is never a clinically validated measurement.
        if canonical == METRIC_VENDOR_STRESS:
            clinically_validated = False

        object.__setattr__(self, "metric_type", canonical)
        object.__setattr__(self, "original_metric_name", original_name)
        object.__setattr__(self, "metric_value", value)
        object.__setattr__(self, "timestamp", _as_utc(self.timestamp))
        object.__setattr__(self, "unit", unit)
        object.__setattr__(self, "device", str(self.device) if self.device else None)
        object.__setattr__(self, "data_quality", normalize_quality(self.data_quality))
        object.__setattr__(self, "is_clinically_validated", clinically_validated)
        object.__setattr__(self, "source_metadata", dict(self.source_metadata or {}))

    @property
    def is_vendor_stress(self) -> bool:
        return self.metric_type == METRIC_VENDOR_STRESS

    def to_dict(self) -> dict[str, Any]:
        """Return a plain dict suitable for persistence or API responses."""
        return {
            "provider": self.provider,
            "device": self.device,
            "metric_type": self.metric_type,
            "metric_value": self.metric_value,
            "unit": self.unit,
            "timestamp": self.timestamp,
            "data_quality": self.data_quality,
            "is_clinically_validated": self.is_clinically_validated,
            "original_metric_name": self.original_metric_name,
            "source_metadata": dict(self.source_metadata),
        }
