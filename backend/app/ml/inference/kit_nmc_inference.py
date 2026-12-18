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
ARTIFACTS_ROOT = (BACKEND_ROOT / "artifacts").resolve()
MODEL_RELATIVE = Path("kit_nmc") / "kit_nmc_soh_cap_rf_v0.1.0.joblib"
METADATA_RELATIVE = Path("kit_nmc") / "kit_nmc_soh_cap_rf_v0.1.0.metadata.json"


class KitModelError(RuntimeError):
    """Raised when a local KIT model candidate is missing or invalid."""


def validate_feature_values(features: dict[str, Any], required: list[str]) -> list[float]:
    if not isinstance(features, dict):
        raise ValueError("features must be a JSON object.")
    missing = sorted(set(required) - set(features))
    extra = sorted(set(features) - set(required))
    if missing or extra:
        parts = []
        if missing:
            parts.append(f"missing features: {missing}")
        if extra:
            parts.append(f"unexpected features: {extra}")
        raise ValueError("; ".join(parts))

    values: list[float] = []
    for name in required:
        value = features[name]
        if isinstance(value, bool):
            raise ValueError(f"Feature '{name}' must be numeric, not boolean.")
        try:
            numeric = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Feature '{name}' must be numeric.") from exc
        if not math.isfinite(numeric):
            raise ValueError(f"Feature '{name}' must be finite.")
        values.append(numeric)
    return values


@lru_cache(maxsize=2)
def _load_bundle_cached(
    model_path: str,
    metadata_path: str,
    model_mtime_ns: int,
    model_size: int,
    metadata_mtime_ns: int,
    metadata_size: int,
):
    model_file = Path(model_path)
    metadata_file = Path(metadata_path)
    metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
    digest = hashlib.sha256(model_file.read_bytes()).hexdigest()
    expected = metadata.get("model_sha256")
    if not expected or digest.lower() != str(expected).lower():
        raise KitModelError("KIT model artifact checksum does not match its metadata.")

    if metadata.get("status") != "research_candidate_not_production_approved":
        raise KitModelError(
            "This KIT model has not passed its required research-candidate status check."
        )

    bundle = joblib.load(model_file)
    if not isinstance(bundle, dict) or "pipeline" not in bundle:
        raise KitModelError("KIT model artifact has an unexpected bundle format.")
    features = bundle.get("feature_columns")
    metadata_features = metadata.get("feature_columns")
    if not isinstance(features, list) or features != metadata_features or not features:
        raise KitModelError("KIT model feature schema does not match its metadata.")
    pipeline = bundle["pipeline"]
    if not callable(getattr(pipeline, "predict", None)):
        raise KitModelError("KIT model pipeline does not support prediction.")
    return bundle, metadata


def load_kit_nmc_bundle():
    model_path = (ARTIFACTS_ROOT / MODEL_RELATIVE).resolve()
    metadata_path = (ARTIFACTS_ROOT / METADATA_RELATIVE).resolve()
    if not model_path.is_relative_to(ARTIFACTS_ROOT) or not metadata_path.is_relative_to(ARTIFACTS_ROOT):
        raise KitModelError("KIT model paths must remain inside backend/artifacts.")
    if not model_path.is_file() or not metadata_path.is_file():
        raise KitModelError(
            "KIT NMC SOH model v0.1.0 is not available under backend/artifacts/kit_nmc."
        )
    model_stat = model_path.stat()
    metadata_stat = metadata_path.stat()
    return _load_bundle_cached(
        str(model_path),
        str(metadata_path),
        model_stat.st_mtime_ns,
        model_stat.st_size,
        metadata_stat.st_mtime_ns,
        metadata_stat.st_size,
    )


def get_kit_nmc_model_info() -> dict[str, Any]:
    _, metadata = load_kit_nmc_bundle()
    test = metadata.get("metrics", {}).get("test_random_forest_row_weighted", {})
    return {
        "model_name": metadata.get("model_name"),
        "version": metadata.get("model_version"),
        "status": metadata.get("status"),
        "chemistry": metadata.get("chemistry"),
        "target": metadata.get("target"),
        "target_definition": metadata.get("target_definition"),
        "features": metadata.get("feature_columns", []),
        "test_metrics": test,
        "dataset_doi": metadata.get("dataset_doi"),
        "dataset_license": metadata.get("dataset_license"),
        "model_sha256": metadata.get("model_sha256"),
        "production_approved": False,
    }


def predict_kit_nmc_soh(features: dict[str, Any]) -> dict[str, Any]:
    bundle, metadata = load_kit_nmc_bundle()
    required = bundle["feature_columns"]
    values = validate_feature_values(features, required)
    prediction = float(bundle["pipeline"].predict(np.asarray([values], dtype=np.float32))[0])
    if not math.isfinite(prediction):
        raise KitModelError("KIT model produced a non-finite prediction.")
    return {
        "predicted_kit_soh_cap_pct": prediction,
        "target": metadata.get("target"),
        "target_definition": metadata.get("target_definition"),
        "model_name": metadata.get("model_name"),
        "model_version": metadata.get("model_version"),
        "model_status": metadata.get("status"),
        "production_approved": False,
        "confidence_interval": None,
        "note": "Research candidate for KIT NMC/C-SiO laboratory data; not a certified pack-level health assessment.",
    }
