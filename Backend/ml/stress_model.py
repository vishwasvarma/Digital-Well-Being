"""Explainable stress-estimation module (Phase 7).

Important boundaries:
- Outputs are ESTIMATED stress indicators for digital well-being support.
- This module does NOT provide medical diagnosis.
- No real ground-truth stress labels exist in this project; for model
  comparison/training we use a transparent proxy label derived from the same
  behavioural/physiological rules documented below. Proxy labels are not
  clinical ground truth.
- Missing physiological data is never treated as zero; it is represented as
  missing and yields "Insufficient Data" when a reliable estimate cannot be made.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
from statistics import mean, pstdev
from typing import Any

MODEL_VERSION = "phase7-ml-1"
MODEL_DIR = Path(__file__).resolve().parents[2] / "Model"
MODEL_PATH = MODEL_DIR / "stress_model.json"

FEATURE_NAMES = [
    "session_duration_minutes",
    "continuous_gaming_minutes",
    "break_frequency_per_hour",
    "gaming_time_of_day_sin",
    "gaming_time_of_day_cos",
    "gaming_frequency_per_day",
    "heart_rate_bpm",
    "hrv_ms",
]
BEHAVIOURAL_FEATURES = {
    "session_duration_minutes",
    "continuous_gaming_minutes",
    "break_frequency_per_hour",
    "gaming_time_of_day_sin",
    "gaming_time_of_day_cos",
    "gaming_frequency_per_day",
}
PHYSIO_FEATURES = {"heart_rate_bpm", "hrv_ms"}
CATEGORIES = ["Low", "Moderate", "High", "Insufficient Data"]


def _utc(dt: Any) -> datetime | None:
    if dt is None:
        return None
    if isinstance(dt, str):
        s = dt.replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(s)
        except ValueError:
            return None
    if not isinstance(dt, datetime):
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def floor_5min(dt: datetime) -> datetime:
    dt = _utc(dt)
    assert dt is not None
    minute = (dt.minute // 5) * 5
    return dt.replace(minute=minute, second=0, microsecond=0)


def _safe_mean(values: list[float]) -> float | None:
    return float(mean(values)) if values else None


def _parse_ts(value: Any) -> datetime | None:
    return _utc(value)


def _session_bounds(session: dict[str, Any], now: datetime) -> tuple[datetime | None, datetime | None]:
    start = _parse_ts(session.get("start_time"))
    end = _parse_ts(session.get("end_time")) or (now if (session.get("session_status") == "active") else None)
    if start is None or end is None or end < start:
        return None, None
    return start, end


def build_feature_rows(
    sessions: list[dict[str, Any]],
    physiological_records: list[dict[str, Any]],
    window_minutes: int = 5,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Build 5-minute aggregated feature rows from behavioural + physiological data.

    Missing physiological values are left as None (never coerced to zero).
    """
    now = _utc(now) or datetime.now(timezone.utc)
    window = timedelta(minutes=window_minutes)
    phys_by_bin: dict[datetime, dict[str, list[float]]] = {}
    for rec in physiological_records or []:
        ts = _parse_ts(rec.get("timestamp"))
        if ts is None:
            continue
        mtype = str(rec.get("metric_type") or "").lower()
        if mtype not in {"heart_rate", "hr", "heartrate", "hrv"}:
            continue
        try:
            val = float(rec.get("metric_value"))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(val):
            continue
        b = floor_5min(ts)
        bucket = phys_by_bin.setdefault(b, {"heart_rate": [], "hrv": []})
        key = "heart_rate" if mtype in {"heart_rate", "hr", "heartrate"} else "hrv"
        bucket[key].append(val)

    # Determine bins to emit: bins touched by sessions plus bins with physiology.
    bins: set[datetime] = set(phys_by_bin.keys())
    norm_sessions = []
    for s in sessions or []:
        start, end = _session_bounds(s, now)
        if start is None or end is None:
            continue
        norm_sessions.append((s, start, end))
        cur = floor_5min(start)
        end_bin = floor_5min(end)
        while cur <= end_bin:
            bins.add(cur)
            cur += window

    # Precompute gaming frequency per local day (number of sessions starting that day).
    sessions_per_day: dict[str, int] = {}
    for _, start, _ in norm_sessions:
        day = start.date().isoformat()
        sessions_per_day[day] = sessions_per_day.get(day, 0) + 1

    # Precompute breaks: gaps between session ends and next starts per day.
    by_day: dict[str, list[tuple[datetime, datetime]]] = {}
    for _, start, end in norm_sessions:
        by_day.setdefault(start.date().isoformat(), []).append((start, end))
    breaks_per_day: dict[str, int] = {}
    for day, spans in by_day.items():
        spans.sort()
        breaks = 0
        for i in range(1, len(spans)):
            gap = (spans[i][0] - spans[i - 1][1]).total_seconds()
            if gap >= 5 * 60:  # a break of >=5 min
                breaks += 1
        breaks_per_day[day] = breaks

    rows: list[dict[str, Any]] = []
    for b in sorted(bins):
        b_end = b + window
        active = [(s, start, end) for s, start, end in norm_sessions if start < b_end and end > b]
        session_duration_minutes = 0.0
        continuous_gaming_minutes = 0.0
        for _, start, end in active:
            overlap = (min(end, b_end) - max(start, b)).total_seconds() / 60.0
            if overlap > 0:
                session_duration_minutes += overlap
                continuous = (b_end - start).total_seconds() / 60.0
                if continuous > continuous_gaming_minutes:
                    continuous_gaming_minutes = continuous
        day = b.date().isoformat()
        gaming_hours = max(session_duration_minutes / 60.0, window_minutes / 60.0)
        break_freq = (breaks_per_day.get(day, 0) / gaming_hours) if active else 0.0
        # time of day as cyclic encoding
        tod_minutes = b.hour * 60 + b.minute
        angle = 2 * math.pi * (tod_minutes / (24 * 60))
        phys = phys_by_bin.get(b, {})
        heart_rate = _safe_mean(phys.get("heart_rate", []))
        hrv = _safe_mean(phys.get("hrv", []))
        rows.append(
            {
                "window_start": b.isoformat(),
                "session_duration_minutes": round(_clip(session_duration_minutes, 0.0, 5.0), 3),
                "continuous_gaming_minutes": round(max(0.0, continuous_gaming_minutes), 3),
                "break_frequency_per_hour": round(max(0.0, break_freq), 3),
                "gaming_time_of_day_sin": round(math.sin(angle), 6),
                "gaming_time_of_day_cos": round(math.cos(angle), 6),
                "gaming_frequency_per_day": int(sessions_per_day.get(day, 0)),
                "heart_rate_bpm": None if heart_rate is None else round(heart_rate, 3),
                "hrv_ms": None if hrv is None else round(hrv, 3),
                "has_behavioural_data": bool(active),
                "has_physiological_data": heart_rate is not None or hrv is not None,
            }
        )
    return rows


def proxy_stress_score(row: dict[str, Any]) -> tuple[float | None, str, dict[str, Any]]:
    """Transparent proxy score used only for model training/comparison.

    NOT a clinical label. Returns (score 0-100 or None, category, explanation).
    Missing physiology is not imputed as zero; if there is no behavioural signal
    and no physiology, the result is Insufficient Data.
    """
    has_behaviour = bool(row.get("has_behavioural_data"))
    has_phys = bool(row.get("has_physiological_data"))
    if not has_behaviour and not has_phys:
        return None, "Insufficient Data", {
            "reason": "No behavioural or physiological data in this window.",
            "label_type": "none",
        }

    score = 20.0
    contributions: dict[str, float] = {}

    # Behavioural contributions
    cont = _clip(float(row.get("continuous_gaming_minutes") or 0.0) / 180.0, 0.0, 1.0) * 25.0
    contributions["continuous_gaming_minutes"] = round(cont, 3)
    score += cont

    dur = _clip(float(row.get("session_duration_minutes") or 0.0) / 5.0, 0.0, 1.0) * 10.0
    contributions["session_duration_minutes"] = round(dur, 3)
    score += dur

    breaks = float(row.get("break_frequency_per_hour") or 0.0)
    break_relief = _clip(breaks / 2.0, 0.0, 1.0) * 8.0
    contributions["break_frequency_per_hour"] = round(-break_relief, 3)
    score -= break_relief

    freq = _clip(float(row.get("gaming_frequency_per_day") or 0.0) / 10.0, 0.0, 1.0) * 10.0
    contributions["gaming_frequency_per_day"] = round(freq, 3)
    score += freq

    # Physiological contributions (only when present)
    hr = row.get("heart_rate_bpm")
    if hr is not None:
        hr_c = _clip((float(hr) - 70.0) / 50.0, -0.2, 1.0) * 20.0
        contributions["heart_rate_bpm"] = round(hr_c, 3)
        score += hr_c
    else:
        contributions["heart_rate_bpm"] = None

    hrv = row.get("hrv_ms")
    if hrv is not None:
        hrv_c = _clip((50.0 - float(hrv)) / 50.0, -0.2, 1.0) * 15.0
        contributions["hrv_ms"] = round(hrv_c, 3)
        score += hrv_c
    else:
        contributions["hrv_ms"] = None

    # Confidence/availability rule: behavioural-only windows are allowed but lower confidence.
    score = round(_clip(score, 0.0, 100.0), 2)
    if score < 35:
        category = "Low"
    elif score < 60:
        category = "Moderate"
    else:
        category = "High"
    explanation = {
        "label_type": "proxy_rule_based",
        "proxy_score": score,
        "contributions": contributions,
        "note": "Proxy label for model comparison only; not clinical ground truth.",
    }
    return score, category, explanation


def _impute_for_model(rows: list[dict[str, Any]]) -> tuple[list[list[float]], list[str], dict[str, float]]:
    """Impute missing values for ML models using dataset medians; also return medians.

    Imputation is for model input only. The original missingness is preserved in
    feature rows and surfaced in explanations.
    """
    medians: dict[str, float] = {}
    for name in FEATURE_NAMES:
        vals = [float(r[name]) for r in rows if r.get(name) is not None]
        if vals:
            medians[name] = float(sorted(vals)[len(vals) // 2])
        else:
            # neutral defaults when no data exists at all
            defaults = {
                "session_duration_minutes": 0.0,
                "continuous_gaming_minutes": 0.0,
                "break_frequency_per_hour": 0.0,
                "gaming_time_of_day_sin": 0.0,
                "gaming_time_of_day_cos": 1.0,
                "gaming_frequency_per_day": 0.0,
                "heart_rate_bpm": 75.0,
                "hrv_ms": 45.0,
            }
            medians[name] = defaults[name]
    X = []
    y = []
    for r in rows:
        X.append([float(r[name]) if r.get(name) is not None else medians[name] for name in FEATURE_NAMES])
        y.append(r["proxy_category"])
    return X, y, medians


def _metrics(y_true: list[str], y_pred: list[str], labels: list[str]) -> dict[str, Any]:
    total = len(y_true)
    correct = sum(1 for a, b in zip(y_true, y_pred) if a == b)
    accuracy = (correct / total) if total else None
    per_class = {}
    f1s = []
    precisions = []
    recalls = []
    for label in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == label and p == label)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != label and p == label)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == label and p != label)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        per_class[label] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": sum(1 for t in y_true if t == label),
        }
        precisions.append(precision)
        recalls.append(recall)
        f1s.append(f1)
    # confusion matrix
    matrix = {label: {l2: 0 for l2 in labels} for label in labels}
    for t, p in zip(y_true, y_pred):
        if t in matrix and p in matrix[t]:
            matrix[t][p] += 1
    return {
        "accuracy": None if accuracy is None else round(accuracy, 4),
        "macro_precision": round(mean(precisions), 4) if precisions else None,
        "macro_recall": round(mean(recalls), 4) if recalls else None,
        "macro_f1": round(mean(f1s), 4) if f1s else None,
        "per_class": per_class,
        "confusion_matrix": matrix,
        "samples": total,
    }


def _build_models():
    from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    return {
        "logistic_regression": Pipeline(
            [("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=500, multi_class="auto"))]
        ),
        "random_forest": RandomForestClassifier(n_estimators=120, random_state=42, min_samples_leaf=2),
        "gradient_boosting": GradientBoostingClassifier(random_state=42),
    }


def train_and_evaluate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Train/evaluate candidate models on proxy-labeled windows.

    Uses a stratified holdout split when possible; falls back to in-sample
    evaluation for tiny datasets. Metrics are for proxy-label comparison only.
    """
    from sklearn.model_selection import train_test_split

    usable = [r for r in rows if r.get("proxy_category") in {"Low", "Moderate", "High"}]
    labels = ["Low", "Moderate", "High"]
    if len(usable) < 9 or len({r["proxy_category"] for r in usable}) < 2:
        # not enough data for a meaningful split; return heuristic-only assessment
        return {
            "status": "insufficient_training_data",
            "message": "Not enough labeled windows to train/compare ML models. Need at least 9 usable windows across 2+ stress categories.",
            "usable_windows": len(usable),
            "model_comparison": [],
            "selected_model": None,
        }

    X, y, medians = _impute_for_model(usable)
    # stratified split when feasible
    class_counts = {c: y.count(c) for c in labels}
    can_stratify = all(class_counts.get(c, 0) >= 2 for c in set(y)) and len(usable) >= 12
    try:
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.25, random_state=42, stratify=y if can_stratify else None
        )
    except ValueError:
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42, stratify=None)

    models = _build_models()
    comparison = []
    fitted = {}
    for name, model in models.items():
        model.fit(X_train, y_train)
        pred = model.predict(X_test).tolist()
        m = _metrics(y_test, pred, labels)
        m["model"] = name
        comparison.append(m)
        fitted[name] = model

    # rank by macro_f1 then accuracy
    comparison.sort(key=lambda x: (x.get("macro_f1") or 0.0, x.get("accuracy") or 0.0), reverse=True)
    best_name = comparison[0]["model"]
    best_model = fitted[best_name]

    # feature importance / coefficients for explainability
    importance = _extract_importance(best_name, best_model)

    return {
        "status": "ok",
        "label_type": "proxy_rule_based",
        "label_warning": "Models were trained/evaluated on transparent proxy labels derived from rules, not clinical ground-truth stress labels.",
        "usable_windows": len(usable),
        "train_samples": len(y_train),
        "test_samples": len(y_test),
        "medians": medians,
        "model_comparison": comparison,
        "selected_model": best_name,
        "selected_model_metrics": comparison[0],
        "feature_importance": importance,
        "feature_names": FEATURE_NAMES,
    }


def _extract_importance(model_name: str, model: Any) -> dict[str, float]:
    import numpy as np

    if model_name == "logistic_regression":
        clf = model.named_steps["clf"]
        # average absolute coefficient magnitude across classes
        coefs = np.abs(np.array(clf.coef_))
        if coefs.ndim == 1:
            vals = coefs
        else:
            vals = coefs.mean(axis=0)
        raw = {n: float(v) for n, v in zip(FEATURE_NAMES, vals)}
    elif model_name in {"random_forest", "gradient_boosting"}:
        vals = getattr(model, "feature_importances_", None)
        raw = {n: float(v) for n, v in zip(FEATURE_NAMES, vals)} if vals is not None else {}
    else:
        raw = {}
    total = sum(raw.values()) or 1.0
    return {k: round(v / total, 6) for k, v in raw.items()}


def _predict_with_model(bundle: dict[str, Any], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # lightweight runtime predictor using stored model parameters; avoids pickle.
    model_name = bundle["selected_model"]
    medians = bundle.get("medians", {})
    out = []
    for row in rows:
        if not row.get("has_behavioural_data") and not row.get("has_physiological_data"):
            out.append({
                "stress_category": "Insufficient Data",
                "estimated_stress": None,
                "confidence": 0.0,
                "reason": "No behavioural or physiological data available for this window.",
            })
            continue
        x = [float(row[name]) if row.get(name) is not None else float(medians.get(name, 0.0)) for name in FEATURE_NAMES]
        if model_name == "logistic_regression":
            pred, probs = _predict_logreg(bundle["model_params"], x)
        elif model_name == "random_forest":
            pred, probs = _predict_random_forest(bundle["model_params"], x)
        elif model_name == "gradient_boosting":
            pred, probs = _predict_gb(bundle["model_params"], x)
        else:
            pred, probs = "Insufficient Data", {}
        confidence = float(max(probs.values())) if probs else 0.0
        # map category to an indicative score for UI (not clinical)
        score_map = {"Low": 25.0, "Moderate": 50.0, "High": 75.0}
        est = score_map.get(pred)
        # refine with proxy score when available for continuity
        proxy, _, _ = proxy_stress_score(row)
        if est is not None and proxy is not None:
            est = round((est * 0.6) + (proxy * 0.4), 2)
        # lower confidence when physiology missing
        if not row.get("has_physiological_data"):
            confidence = round(confidence * 0.75, 4)
        else:
            confidence = round(confidence, 4)
        out.append({
            "stress_category": pred,
            "estimated_stress": est,
            "confidence": confidence,
            "probabilities": {k: round(float(v), 4) for k, v in probs.items()},
        })
    return out


def _predict_logreg(params: dict[str, Any], x: list[float]) -> tuple[str, dict[str, float]]:
    import numpy as np
    scaler_mean = np.array(params["scaler_mean"], dtype=float)
    scaler_scale = np.array(params["scaler_scale"], dtype=float)
    coefs = np.array(params["coef"], dtype=float)
    intercept = np.array(params["intercept"], dtype=float)
    classes = params["classes"]
    xs = (np.array(x, dtype=float) - scaler_mean) / np.where(scaler_scale == 0, 1.0, scaler_scale)
    logits = coefs @ xs + intercept
    logits = logits - np.max(logits)
    exps = np.exp(logits)
    probs = exps / exps.sum()
    idx = int(np.argmax(probs))
    return classes[idx], {c: float(p) for c, p in zip(classes, probs)}


def _predict_tree(tree: dict[str, Any], x: list[float]) -> list[float]:
    node = tree
    while "value" not in node:
        if x[node["feature"]] <= node["threshold"]:
            node = node["left"]
        else:
            node = node["right"]
    return node["value"]


def _predict_random_forest(params: dict[str, Any], x: list[float]) -> tuple[str, dict[str, float]]:
    classes = params["classes"]
    agg = [0.0] * len(classes)
    trees = params["trees"]
    for tree in trees:
        vals = _predict_tree(tree, x)
        s = sum(vals) or 1.0
        for i, v in enumerate(vals):
            agg[i] += v / s
    total = sum(agg) or 1.0
    probs = [v / total for v in agg]
    idx = max(range(len(probs)), key=lambda i: probs[i])
    return classes[idx], {c: float(p) for c, p in zip(classes, probs)}


def _predict_gb(params: dict[str, Any], x: list[float]) -> tuple[str, dict[str, float]]:
    import numpy as np
    classes = params["classes"]
    # sklearn GradientBoosting stores per-class estimators for multiclass
    init = np.array(params["init"], dtype=float)
    scores = init.copy()
    for stage in params["stages"]:
        for k, tree in enumerate(stage):
            scores[k] += params["learning_rate"] * _predict_tree(tree, x)[0]
    scores = scores - np.max(scores)
    exps = np.exp(scores)
    probs = exps / exps.sum()
    idx = int(np.argmax(probs))
    return classes[idx], {c: float(p) for c, p in zip(classes, probs)}


def _serialize_tree(tree) -> dict[str, Any]:
    from sklearn.tree import _tree
    t = tree.tree_
    def rec(node: int) -> dict[str, Any]:
        if t.feature[node] == _tree.TREE_UNDEFINED:
            value = t.value[node][0].tolist()
            return {"value": value}
        return {
            "feature": int(t.feature[node]),
            "threshold": float(t.threshold[node]),
            "left": rec(int(t.children_left[node])),
            "right": rec(int(t.children_right[node])),
        }
    return rec(0)


def _serialize_model(name: str, model: Any, medians: dict[str, float], feature_names: list[str]) -> dict[str, Any]:
    import numpy as np
    if name == "logistic_regression":
        clf = model.named_steps["clf"]
        scaler = model.named_steps["scaler"]
        params = {
            "scaler_mean": scaler.mean_.tolist(),
            "scaler_scale": scaler.scale_.tolist(),
            "coef": clf.coef_.tolist(),
            "intercept": clf.intercept_.tolist(),
            "classes": clf.classes_.tolist(),
        }
    elif name == "random_forest":
        params = {
            "classes": model.classes_.tolist(),
            "trees": [_serialize_tree(est) for est in model.estimators_],
        }
    elif name == "gradient_boosting":
        # multiclass: estimators_ shape [n_estimators, n_classes]
        stages = []
        for stage in model.estimators_:
            stages.append([_serialize_tree(est) for est in stage])
        init = model.init_.class_prior_.tolist() if hasattr(model.init_, "class_prior_") else [0.0] * len(model.classes_)
        # convert priors to log-odds-ish init used by sklearn? easier use predict raw init via dummy
        # store init as log(prior)
        import numpy as np
        priors = np.array(init, dtype=float)
        priors = np.clip(priors, 1e-9, 1.0)
        log_priors = np.log(priors)
        log_priors = log_priors - np.mean(log_priors)
        params = {
            "classes": model.classes_.tolist(),
            "learning_rate": float(model.learning_rate),
            "init": log_priors.tolist(),
            "stages": stages,
        }
    else:
        raise ValueError(f"Unsupported model: {name}")
    return {
        "selected_model": name,
        "feature_names": feature_names,
        "medians": medians,
        "model_params": params,
    }


def save_bundle(bundle: dict[str, Any], path: Path = MODEL_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")


def load_bundle(path: Path = MODEL_PATH) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def train_and_persist(rows: list[dict[str, Any]]) -> dict[str, Any]:
    report = train_and_evaluate(rows)
    if report.get("status") != "ok":
        return report
    # refit selected model on full usable data for deployment
    from sklearn.model_selection import train_test_split  # noqa: F401
    usable = [r for r in rows if r.get("proxy_category") in {"Low", "Moderate", "High"}]
    X, y, medians = _impute_for_model(usable)
    models = _build_models()
    model = models[report["selected_model"]]
    model.fit(X, y)
    bundle = _serialize_model(report["selected_model"], model, medians, FEATURE_NAMES)
    bundle.update({
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "training_rows": len(usable),
        "label_type": "proxy_rule_based",
        "label_warning": report["label_warning"],
        "evaluation": report,
    })
    save_bundle(bundle)
    report["model_version"] = MODEL_VERSION
    report["artifact_path"] = str(MODEL_PATH)
    return report


def explain_prediction(row: dict[str, Any], prediction: dict[str, Any], bundle: dict[str, Any] | None = None) -> dict[str, Any]:
    _, _, proxy = proxy_stress_score(row)
    importance = (bundle or {}).get("evaluation", {}).get("feature_importance") or (bundle or {}).get("feature_importance") or {}
    # human-readable top factors
    contributions = proxy.get("contributions", {}) if isinstance(proxy, dict) else {}
    ranked = []
    for name, val in contributions.items():
        if val is None:
            continue
        ranked.append({"feature": name, "contribution": val, "direction": "increases_stress" if val > 0 else "decreases_stress"})
    ranked.sort(key=lambda x: abs(x["contribution"]), reverse=True)
    missing = [n for n in FEATURE_NAMES if row.get(n) is None]
    data_sources = {
        "behavioural_features": [n for n in FEATURE_NAMES if n in BEHAVIOURAL_FEATURES],
        "physiological_features": [n for n in FEATURE_NAMES if n in PHYSIO_FEATURES],
        "present_physiological_features": [n for n in PHYSIO_FEATURES if row.get(n) is not None],
        "missing_features": missing,
    }
    prediction_summary = {k: prediction.get(k) for k in ("stress_category", "estimated_stress", "confidence", "model_version", "estimation_mode") if k in prediction}
    return {
        "model_version": (bundle or {}).get("model_version", MODEL_VERSION),
        "prediction_summary": prediction_summary,
        "top_factors": ranked[:5],
        "feature_importance": importance,
        "data_sources": data_sources,
        "proxy_explanation": proxy,
        "disclaimer": "Estimated stress indicator for digital well-being support only. Not a medical diagnosis.",
    }


def predict_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    bundle = load_bundle()
    results = []
    if bundle is None:
        # fallback: transparent rule-based estimate (still clearly labeled)
        for row in rows:
            score, category, explanation = proxy_stress_score(row)
            conf = 0.35 if category != "Insufficient Data" else 0.0
            if category != "Insufficient Data" and not row.get("has_physiological_data"):
                conf = 0.25
            pred = {
                "stress_category": category,
                "estimated_stress": score,
                "confidence": conf,
                "probabilities": {},
                "model_version": "phase7-proxy-fallback",
                "estimation_mode": "proxy_rule_based_fallback",
            }
            pred["explanation"] = explain_prediction(row, pred, None)
            pred["features"] = row
            results.append(pred)
        return {
            "model_version": "phase7-proxy-fallback",
            "status": "fallback_proxy",
            "message": "No trained ML artifact found; using transparent proxy rule-based estimate (not clinical).",
            "results": results,
        }

    preds = _predict_with_model(bundle, rows)
    for row, pred in zip(rows, preds):
        pred["model_version"] = bundle.get("model_version", MODEL_VERSION)
        pred["estimation_mode"] = "ml_model"
        pred["explanation"] = explain_prediction(row, pred, bundle)
        pred["features"] = row
        results.append(pred)
    return {
        "model_version": bundle.get("model_version", MODEL_VERSION),
        "status": "ok",
        "selected_model": bundle.get("selected_model"),
        "results": results,
    }


def latest_prediction(sessions: list[dict[str, Any]], physiological_records: list[dict[str, Any]]) -> dict[str, Any]:
    rows = build_feature_rows(sessions, physiological_records)
    if not rows:
        return {
            "model_version": MODEL_VERSION,
            "stress_category": "Insufficient Data",
            "estimated_stress": None,
            "confidence": 0.0,
            "message": "No data available for stress estimation.",
            "explanation": {"disclaimer": "Estimated stress indicator for digital well-being support only. Not a medical diagnosis."},
        }
    result = predict_rows(rows[-1:])
    item = result["results"][0]
    item["status"] = result["status"]
    item["model_status"] = result["status"]
    return item
