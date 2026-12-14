"""Stress estimation and persistence (Phase 7).

Uses the explainable ML/heuristic module in ``backend.ml.stress_model``.
Outputs are estimated stress indicators only (not medical diagnosis).
"""

from datetime import datetime, timezone

from ..database import SessionLocal
from ..models import StressRecord
from .. import session_store
from ..ml.stress_model import (
    MODEL_VERSION,
    build_feature_rows,
    latest_prediction,
    load_bundle,
    train_and_persist,
)

DEFAULT_CONFIDENCE = 0.25


HEART_RATE_METRIC_TYPES = {"heart_rate", "heartrate", "hr"}


def estimate_stress(gaming_sessions, physiological_records) -> dict:
    """Return an estimated stress result.

    Keeps backward-compatible keys while adding model metadata.
    """
    result = latest_prediction(gaming_sessions or [], physiological_records or [])
    return {
        "estimated_stress": result.get("estimated_stress"),
        "stress_category": result.get("stress_category") or "Insufficient Data",
        "model_version": result.get("model_version") or MODEL_VERSION,
        "confidence": result.get("confidence", DEFAULT_CONFIDENCE),
        "explanation": result.get("explanation"),
        "features": result.get("features"),
        "estimation_mode": result.get("estimation_mode"),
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


def estimate_current_stress() -> dict:
    """Estimate stress from current stored sessions and recent physiology."""
    from ..services.physiology_service import list_records

    sessions = session_store.list_sessions(limit=500)
    phys = list_records(limit=500)
    return estimate_stress(sessions, phys)


def record_current_stress() -> dict:
    """Compute and persist a current stress estimate."""
    result = estimate_current_stress()
    if result.get("estimated_stress") is None or result.get("stress_category") == "Insufficient Data":
        return result
    stored = add_stress_record(
        estimated_stress=result["estimated_stress"],
        stress_category=result["stress_category"],
        model_version=result.get("model_version"),
        confidence=result.get("confidence"),
        timestamp=datetime.now(timezone.utc),
    )
    stored["explanation"] = result.get("explanation")
    stored["features"] = result.get("features")
    stored["estimation_mode"] = result.get("estimation_mode")
    return stored


def train_stress_model() -> dict:
    """Train/compare candidate models on available stored data."""
    try:
        from ..services.physiology_service import list_records
        from ..ml.stress_model import proxy_stress_score

        sessions = session_store.list_sessions(limit=2000)
        phys = list_records(limit=5000)
        rows = build_feature_rows(sessions, phys)
        for row in rows:
            score, category, explanation = proxy_stress_score(row)
            row["proxy_score"] = score
            row["proxy_category"] = category
            row["proxy_explanation"] = explanation
        report = train_and_persist(rows)
        report["feature_window_minutes"] = 5
        report["model_artifact_exists"] = load_bundle() is not None
        return report
    except ModuleNotFoundError as exc:
        return {
            "status": "dependency_missing",
            "message": f"ML training dependency missing: {exc.name}. Install scikit-learn to train/compare models. The API still provides transparent proxy fallback estimates.",
            "model_comparison": [],
        }


def get_model_status() -> dict:
    bundle = load_bundle()
    if bundle is None:
        return {
            "model_version": MODEL_VERSION,
            "artifact_present": False,
            "status": "no_trained_artifact",
            "message": "No trained ML artifact found. API can still return transparent proxy fallback estimates.",
        }
    return {
        "model_version": bundle.get("model_version", MODEL_VERSION),
        "artifact_present": True,
        "status": "ready",
        "selected_model": bundle.get("selected_model"),
        "trained_at": bundle.get("trained_at"),
        "training_rows": bundle.get("training_rows"),
        "label_type": bundle.get("label_type"),
        "label_warning": bundle.get("label_warning"),
    }
