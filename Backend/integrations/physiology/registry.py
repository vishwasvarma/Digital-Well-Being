"""Registry and factory for physiological data providers."""

from __future__ import annotations

from typing import Any

from .base import PhysiologicalDataProvider
from .import_provider import ImportPhysiologicalProvider
from .mock_provider import MockPhysiologicalProvider

_PROVIDER_FACTORIES: dict[str, type[PhysiologicalDataProvider]] = {
    MockPhysiologicalProvider.name: MockPhysiologicalProvider,
    ImportPhysiologicalProvider.name: ImportPhysiologicalProvider,
}

# Stable display order for the provider catalogue.
_PROVIDER_CATALOG = (MockPhysiologicalProvider, ImportPhysiologicalProvider)


def provider_names() -> list[str]:
    """Return the ids of all registered providers."""
    return list(_PROVIDER_FACTORIES)


def create_provider(name: str, **options: Any) -> PhysiologicalDataProvider:
    """Instantiate a provider by name.

    Unknown provider names raise :class:`ValueError` so callers can surface a
    clear error instead of silently returning no data.
    """
    key = (name or "").strip().lower()
    try:
        factory = _PROVIDER_FACTORIES[key]
    except KeyError as exc:
        raise ValueError(
            f"Unknown physiological provider '{name}'. "
            f"Available providers: {', '.join(provider_names())}"
        ) from exc
    return factory(**options)


def describe_providers() -> list[dict[str, Any]]:
    """Return catalogue entries describing each provider type."""
    catalogue: list[dict[str, Any]] = []
    for factory in _PROVIDER_CATALOG:
        catalogue.append(
            {
                "name": factory.name,
                "device": getattr(factory, "device", None),
                "description": getattr(factory, "description", ""),
                "available": True,
                "hardware_required": factory is not MockPhysiologicalProvider
                and factory is not ImportPhysiologicalProvider,
            }
        )
    return catalogue
