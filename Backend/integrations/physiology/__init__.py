"""Brand-independent physiological data integration package.

Public API::

    from Backend.integrations.physiology import (
        PhysiologicalDataProvider,
        PhysiologicalRecord,
        create_provider,
    )
"""

from .base import PhysiologicalDataProvider, PhysiologicalProvider
from .import_provider import ImportPhysiologicalProvider
from .mock_provider import MockPhysiologicalProvider
from .records import (
    KNOWN_METRICS,
    METRIC_ACTIVITY_STEPS,
    METRIC_HEART_RATE,
    METRIC_HRV,
    METRIC_RESPIRATORY_RATE,
    METRIC_SKIN_TEMPERATURE,
    METRIC_SPO2,
    METRIC_VENDOR_STRESS,
    QUALITY_FAIR,
    QUALITY_GOOD,
    QUALITY_POOR,
    QUALITY_UNKNOWN,
    PhysiologicalRecord,
    normalize_metric_type,
    normalize_quality,
)
from .registry import create_provider, describe_providers, provider_names

__all__ = [
    "KNOWN_METRICS",
    "METRIC_ACTIVITY_STEPS",
    "METRIC_HEART_RATE",
    "METRIC_HRV",
    "METRIC_RESPIRATORY_RATE",
    "METRIC_SKIN_TEMPERATURE",
    "METRIC_SPO2",
    "METRIC_VENDOR_STRESS",
    "QUALITY_FAIR",
    "QUALITY_GOOD",
    "QUALITY_POOR",
    "QUALITY_UNKNOWN",
    "ImportPhysiologicalProvider",
    "MockPhysiologicalProvider",
    "PhysiologicalDataProvider",
    "PhysiologicalProvider",
    "PhysiologicalRecord",
    "create_provider",
    "describe_providers",
    "normalize_metric_type",
    "normalize_quality",
    "provider_names",
]
