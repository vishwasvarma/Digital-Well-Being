"""Stress estimation and persistence backed by the SQLite stress records."""

from datetime import datetime, timezone

from ..database import SessionLocal
from ..models import StressRecord

MODEL_VERSION = "phase5-heuristic-1"
DEFAULT_CONFIDENCE = 0.5


HEART_RATE_METRIC_TYPES = {"heart_rate", "heartrate", "hr"}


def estimate_stress(gaming_sessions, physiological_records) -> dict:
    """Estimate stress from the latest heart-rate reading and session data.

    Vendor-provided "stress" scores are intentionally ignored: they are stored
    as data but are not clinically validated measurements, so they never feed
    this estimate.
    """
    latest_hr = None
    for record in physiological_records or []:
        metric_type = str(record.get("metric_type") or "").lower()
        if metric_type not in HEART_RATE_METRIC_TYPES:
            continue
        value = float(record.get("metric_value") or 0.0)
        if latest_hr is None or str(record.get("timestamp") or "") > str(latest_hr.get("timestamp") or ""):
            latest_hr = {"metric_value": value, "timestamp": record.get("timestamp")}

    stress = 15.0
    if latest_hr is not None:
        stress += max(0.0, float(latest_hr.get("metric_value") or 0.0) - 70.0) * 0.05
    for session in gaming_sessions or []:
        if (session.get("session_status") or "") == "active":
            stress += min(20.0, float(session.get("duration_seconds") or 0.0) / 3600.0 * 10.0)
    estimated_stress = round(min(100.0, float(stress)), 2)
    stress_category = "Low" if estimated_stress < 35 else ("Moderate" if estimated_stress < 60 else "High")
    return {
        "estimated_stress": estimated_stress,
        "stress_category": stress_category,
        "model_version": MODEL_VERSION,
        "confidence": DEFAULT_CONFIDENCE,
    }


def add_stress_record(
    estimated_stress,
    stress_category,
    model_version,
    confidence,
    timestamp=None,
) -> dict:
    db = SessionLocal()
    try:
        record = StressRecord(
            estimated_stress=float(estimated_stress),
            stress_category=str(stress_category),
            model_version=model_version,
            confidence=float(confidence) if confidence is not None else None,
            timestamp=timestamp or datetime.now(timezone.utc),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return {
            "id": int(record.id),
            "estimated_stress": float(record.estimated_stress),
            "stress_category": record.stress_category,
            "model_version": record.model_version,
            "confidence": float(record.confidence) if record.confidence is not None else None,
            "timestamp": record.timestamp,
        }
    finally:
        db.close()


def list_stress_history(limit: int = 100, since=None) -> list:
    db = SessionLocal()
    try:
        query = db.query(StressRecord).order_by(StressRecord.timestamp.desc())
        if since is not None:
            query = query.filter(StressRecord.timestamp > since)
        records = query.limit(limit).all()
        return [
            {
                "id": int(r.id),
                "estimated_stress": float(r.estimated_stress),
                "stress_category": r.stress_category,
                "model_version": r.model_version,
                "confidence": float(r.confidence) if r.confidence is not None else None,
                "timestamp": r.timestamp,
            }
            for r in records
        ]
    finally:
        db.close()