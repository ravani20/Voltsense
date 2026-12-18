"""Checksum-verified inference for KIT degradation, RUL and anomaly candidates."""
from __future__ import annotations

import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np

BACKEND_ROOT = Path(__file__).resolve().parents[3]
ARTIFACT_ROOT = (BACKEND_ROOT / "artifacts" / "kit_nmc").resolve()
MODELS = {
    "degradation": ("kit_nmc_degradation_50cycles_rf_v0.1.0", "future_regression_research_candidate"),
    "rul": ("kit_nmc_rul_to_80retention_rf_v0.1.0", "future_regression_research_candidate"),
    "anomaly": ("kit_nmc_operating_anomaly_iforest_v0.1.0", "unsupervised_operating_anomaly_research_candidate"),
    "multimodal": ("kit_nmc_multimodal_soh_rf_v0.1.0", "multimodal_soh_regression_research_candidate"),
}


class SecondaryModelError(RuntimeError):
    pass


def validate_features(features: dict[str, Any], required: list[str]) -> list[float]:
    if not isinstance(features, dict):
        raise ValueError("features must be a JSON object")
    missing = sorted(set(required) - set(features))
    extra = sorted(set(features) - set(required))
    if missing or extra:
        raise ValueError(f"Feature schema mismatch; missing={missing}, extra={extra}")
    values = []
    for name in required:
        value = features[name]
        if isinstance(value, bool):
            raise ValueError(f"Feature '{name}' must be numeric, not boolean")
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Feature '{name}' must be numeric") from exc
        if not math.isfinite(number):
            raise ValueError(f"Feature '{name}' must be finite")
        values.append(number)
    return values


@lru_cache(maxsize=6)
def _load_cached(stem: str, model_mtime: int, model_size: int, meta_mtime: int, meta_size: int):
    model_path = (ARTIFACT_ROOT / f"{stem}.joblib").resolve()
    metadata_path = (ARTIFACT_ROOT / f"{stem}.metadata.json").resolve()
    if not model_path.is_relative_to(ARTIFACT_ROOT) or not metadata_path.is_relative_to(ARTIFACT_ROOT):
        raise SecondaryModelError("Model path escapes the artifact directory")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(model_path.read_bytes()).hexdigest()
    if digest.lower() != str(metadata.get("model_sha256", "")).lower():
        raise SecondaryModelError(f"Checksum mismatch for {stem}")
    bundle = joblib.load(model_path)
    if not isinstance(bundle, dict) or not callable(getattr(bundle.get("pipeline"), "predict", None)):
        raise SecondaryModelError(f"Unexpected model bundle format for {stem}")
    features = bundle.get("feature_columns")
    if not isinstance(features, list) or not features or features != metadata.get("feature_columns"):
        raise SecondaryModelError(f"Feature schema mismatch for {stem}")
    return bundle, metadata


def load_model(name: str):
    if name not in MODELS:
        raise ValueError("Unknown KIT research model")
    stem, expected_type = MODELS[name]
    model_path = ARTIFACT_ROOT / f"{stem}.joblib"
    metadata_path = ARTIFACT_ROOT / f"{stem}.metadata.json"
    if not model_path.is_file() or not metadata_path.is_file():
        raise SecondaryModelError(f"{name} model artifacts are missing")
    ms, ds = model_path.stat(), metadata_path.stat()
    bundle, metadata = _load_cached(stem, ms.st_mtime_ns, ms.st_size, ds.st_mtime_ns, ds.st_size)
    if metadata.get("model_type") != expected_type:
        raise SecondaryModelError(f"Unexpected model type for {name}")
    if name != "anomaly" and metadata.get("status") != "research_candidate_not_production_approved":
        raise SecondaryModelError(f"{name} artifact did not pass its recorded research-candidate gate")
    if name == "anomaly" and metadata.get("status") != "exploratory_anomaly_detector_not_thermal_safety_model":
        raise SecondaryModelError("Anomaly artifact does not carry the required non-safety status")
    return bundle, metadata


def model_info(name: str) -> dict[str, Any]:
    bundle, metadata = load_model(name)
    return {
        "model_name": metadata.get("model_name"),
        "version": metadata.get("model_version"),
        "model_type": metadata.get("model_type"),
        "status": metadata.get("status"),
        "target": metadata.get("target"),
        "feature_columns": bundle["feature_columns"],
        "metrics": metadata.get("metrics"),
        "limitations": metadata.get("limitations", []),
        "production_approved": False,
        "model_sha256": metadata.get("model_sha256"),
    }


def predict_regression(name: str, features: dict[str, Any]) -> dict[str, Any]:
    if name not in {"degradation", "rul", "multimodal"}:
        raise ValueError("Regression prediction supports degradation, rul, or multimodal")
    bundle, metadata = load_model(name)
    values = validate_features(features, bundle["feature_columns"])
    prediction = float(bundle["pipeline"].predict(np.asarray([values], dtype=np.float32))[0])
    if not math.isfinite(prediction):
        raise SecondaryModelError("Model returned a non-finite prediction")
    if name == "rul" and prediction < 0:
        raise SecondaryModelError("RUL model returned a negative cycle estimate")
    return {
        "prediction": prediction,
        "target": metadata.get("target"),
        "model_name": metadata.get("model_name"),
        "model_version": metadata.get("model_version"),
        "status": metadata.get("status"),
        "production_approved": False,
        "limitations": metadata.get("limitations", []),
    }


def score_anomaly(features: dict[str, Any]) -> dict[str, Any]:
    bundle, metadata = load_model("anomaly")
    values = validate_features(features, bundle["feature_columns"])
    matrix = np.asarray([values], dtype=np.float32)
    pipeline = bundle["pipeline"]
    label = int(pipeline.predict(matrix)[0])
    score = float(pipeline.decision_function(matrix)[0])
    if not math.isfinite(score):
        raise SecondaryModelError("Anomaly model returned a non-finite score")
    return {
        "classification": "inlier" if label == 1 else "outlier",
        "anomaly_score": score,
        "model_name": metadata.get("model_name"),
        "model_version": metadata.get("model_version"),
        "status": metadata.get("status"),
        "is_thermal_safety_assessment": False,
        "warning": "Exploratory laboratory-distribution outlier score only; not a thermal runaway detector, alarm threshold, or protection system.",
    }
