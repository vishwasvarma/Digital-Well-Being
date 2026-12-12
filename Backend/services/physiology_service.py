"""Physiological data pipeline: provider sync, persistence and retrieval.

Providers return canonical :class:`~Backend.integrations.physiology.records.
PhysiologicalRecord` objects.  This service is the single place that converts
them into database rows, so mock and imported data always share one schema.
"""

from __future__ import annotations

from datetime import datetime

from .. import session_store
from ..database import SessionLocal
from ..integrations.physiology.records import (
    METRIC_HEART_RATE,
    PhysiologicalRecord,
)
from ..integrations.physiology.registry import create_provider
from ..models import PhysiologicalRecord as PhysiologicalRecordModel
from .stress_service import add_stress_record, estimate_stress


def record_to_entity(record: PhysiologicalRecord) -> PhysiologicalRecordModel:
    """Convert a canonical record into an ORM entity (not yet persisted)."""
    return PhysiologicalRecordModel(
        provider=record.provider,
        device=record.device,
        metric_type=record.metric_type,
        metric_value=record.metric_value,
        unit=record.unit,
        timestamp=record.timestamp,
        data_quality=record.data_quality,
        is_clinically_validated=record.is_clinically_validated,
        original_metric_name=record.original_metric_name,
        source_metadata=record.source_metadata,
    )


def entity_to_dict(entity: PhysiologicalRecordModel) -> dict:
    """Convert an ORM entity into an API-friendly dict."""
    return {
        "id": entity.id,
        "provider": entity.provider,
        "device": entity.device,
        "metric_type": entity.metric_type,
        "metric_value": entity.metric_value,
        "unit": entity.unit,
        "timestamp": entity.timestamp,
        "data_quality": entity.data_quality,
        "is_clinically_validated": bool(entity.is_clinically_validated),
        "original_metric_name": entity.original_metric_name,
        "source_metadata": entity.source_metadata,
    }


def _is_duplicate(db, record: PhysiologicalRecord) -> bool:
    return (
        db.query(PhysiologicalRecordModel.id)
        .filter(
            PhysiologicalRecordModel.provider == record.provider,
            PhysiologicalRecordModel.metric_type == record.metric_type,
            PhysiologicalRecordModel.metric_value == record.metric_value,
            PhysiologicalRecordModel.timestamp == record.timestamp,
        )
        .first()
        is not None
    )


def persist_records(
    records: list[PhysiologicalRecord],
    dedupe: bool = True,
) -> list[dict]:
    """Store canonical records and return the persisted rows.

    Duplicate readings (same provider, metric, value and timestamp) are skipped
    when ``dedupe`` is true so repeated imports stay idempotent.
    """
    if not records:
        return []

    db = SessionLocal()
    stored: list[dict] = []
    try:
        for record in records:
            if dedupe and _is_duplicate(db, record):
                continue
            entity = record_to_entity(record)
            db.add(entity)
            db.flush()
            stored.append(entity_to_dict(entity))
        db.commit()
        return stored
    finally:
        db.close()


def list_records(
    provider: str | None = None,
    metric_type: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    limit: int = 100,
) -> list[dict]:
    """Return stored records, newest first, filtered by the given criteria."""
    db = SessionLocal()
    try:
        query = db.query(PhysiologicalRecordModel).order_by(
            PhysiologicalRecordModel.timestamp.desc()
        )
        if provider is not None:
            query = query.filter(PhysiologicalRecordModel.provider == provider)
        if metric_type is not None:
            query = query.filter(PhysiologicalRecordModel.metric_type == metric_type)
        if start_time is not None:
            query = query.filter(PhysiologicalRecordModel.timestamp >= start_time)
        if end_time is not None:
            query = query.filter(PhysiologicalRecordModel.timestamp <= end_time)
        return [entity_to_dict(entity) for entity in query.limit(limit).all()]
    finally:
        db.close()


def derive_stress(records: list[PhysiologicalRecord]) -> dict | None:
    """Derive an estimated stress value from the latest heart-rate reading.

    Vendor stress scores are deliberately ignored here: they are stored as data
    but are never treated as clinically validated stress measurements.
    """
    heart_rates = [r for r in records if r.metric_type == METRIC_HEART_RATE]
    if not heart_rates:
        return None
    latest = max(heart_rates, key=lambda item: item.timestamp)
    sessions = session_store.list_sessions(limit=50)
    active = [s for s in sessions if (s.get("session_status") or "") == "active"]
    estimate = estimate_stress(
        active,
        [
            {
                "metric_type": latest.metric_type,
                "metric_value": latest.metric_value,
                "timestamp": latest.timestamp,
            }
        ],
    )
    return add_stress_record(
        estimated_stress=estimate["estimated_stress"],
        stress_category=estimate["stress_category"],
        model_version=estimate["model_version"],
        confidence=estimate["confidence"],
        timestamp=latest.timestamp,
    )


def sync_from_provider(
    provider_name: str,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    options: dict | None = None,
    dedupe: bool = True,
) -> dict:
    """Run a provider end-to-end: connect, fetch, persist and derive stress."""
    provider = create_provider(provider_name, **(options or {}))
    if not provider.connect():
        raise ConnectionError(
            f"Provider '{provider_name}' could not be connected. "
            "Check that the source is available (e.g. export file path)."
        )
    try:
        records = provider.fetch_records(start_time, end_time)
    finally:
        provider.disconnect()

    all_metrics = [r.metric_type for r in records]
    stored = persist_records(records, dedupe=dedupe)
    stress = derive_stress(records)

    return {
        "provider": provider_name,
        "fetched": len(records),
        "stored": len(stored),
        "skipped": len(records) - len(stored),
        "metrics": sorted(set(all_metrics)),
        "estimated_stress": stress["estimated_stress"] if stress else None,
        "records": stored,
    }
