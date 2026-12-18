"""Train a research-only KIT NMC multimodal SOH candidate."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

from app.ml.training.build_kit_multimodal_features import EIS_FEATURES, PULSE_FEATURES, FORBIDDEN
from app.ml.training.kit_nmc_adapter import MODEL_FEATURES
from app.ml.training.train_kit_soh_model import _cell_equal_weights

GROUP = "cell_id"
TARGET = "kit_soh_cap_pct"


def split_cells(frame: pd.DataFrame, random_state: int = 42) -> dict[str, pd.DataFrame]:
    cells = frame[GROUP].astype(str).unique().tolist()
    if len(cells) < 10:
        raise ValueError("At least 10 physical cells are required for multimodal training.")
    random.Random(random_state).shuffle(cells)
    n_test = max(1, round(len(cells) * 0.15))
    n_val = max(1, round(len(cells) * 0.15))
    test_cells = set(cells[:n_test])
    val_cells = set(cells[n_test:n_test + n_val])
    train_cells = set(cells[n_test + n_val:])
    result = {
        "train": frame.loc[frame[GROUP].astype(str).isin(train_cells)].copy(),
        "validation": frame.loc[frame[GROUP].astype(str).isin(val_cells)].copy(),
        "test": frame.loc[frame[GROUP].astype(str).isin(test_cells)].copy(),
    }
    cell_sets = {name: set(part[GROUP].astype(str).unique()) for name, part in result.items()}
    if (cell_sets["train"] & cell_sets["validation"] or
        cell_sets["train"] & cell_sets["test"] or
        cell_sets["validation"] & cell_sets["test"]):
        raise RuntimeError("Physical cell leakage detected across splits.")
    return result


def _metrics(y: np.ndarray, prediction: np.ndarray, weights: np.ndarray) -> dict[str, Any]:
    return {
        "mae": float(mean_absolute_error(y, prediction, sample_weight=weights)),
        "rmse": float(math.sqrt(mean_squared_error(y, prediction, sample_weight=weights))),
        "r2": float(r2_score(y, prediction, sample_weight=weights)) if len(y) > 1 and np.var(y) > 0 else None,
        "rows": int(len(y)),
    }


def train_multimodal(input_csv: str | Path, output_dir: str | Path, version: str = "0.1.0",
                     max_modality_age_days: float = 30.0) -> dict[str, Any]:
    source = Path(input_csv).expanduser().resolve()
    output = Path(output_dir).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    feature_candidates = list(dict.fromkeys([*MODEL_FEATURES, *EIS_FEATURES, *PULSE_FEATURES,
                                              "eis_age_days", "pulse_age_days"]))
    required = {GROUP, TARGET, *feature_candidates}
    frame = pd.read_csv(source, usecols=lambda col: col in required, low_memory=False)
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError("Multimodal CSV missing columns: " + ", ".join(missing))
    forbidden_present = FORBIDDEN.intersection(feature_candidates)
    if forbidden_present:
        raise RuntimeError("Forbidden target proxies entered the multimodal feature allow-list.")
    for col in feature_candidates + [TARGET]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame = frame.replace([np.inf, -np.inf], np.nan).dropna(subset=[GROUP, TARGET])
    # Require at least one genuine EIS or pulse measurement for every training row.
    modality_cols = EIS_FEATURES + PULSE_FEATURES
    frame = frame.loc[frame[modality_cols].notna().any(axis=1)].copy()
    if frame[GROUP].nunique() < 10:
        raise ValueError("Fewer than 10 cells remain after requiring an EIS or pulse observation.")
    parts = split_cells(frame)
    active_features = [c for c in feature_candidates if c in frame.columns and parts["train"][c].nunique(dropna=True) > 1]
    if not set(EIS_FEATURES + PULSE_FEATURES).intersection(active_features):
        raise ValueError("No non-constant EIS/pulse features are available in training cells.")
    x_train = parts["train"][active_features].to_numpy(dtype=np.float32, copy=True)
    x_val = parts["validation"][active_features].to_numpy(dtype=np.float32, copy=True)
    x_test = parts["test"][active_features].to_numpy(dtype=np.float32, copy=True)
    y_train = parts["train"][TARGET].to_numpy(dtype=np.float64)
    y_val = parts["validation"][TARGET].to_numpy(dtype=np.float64)
    y_test = parts["test"][TARGET].to_numpy(dtype=np.float64)
    w_train = _cell_equal_weights(parts["train"][GROUP])
    w_val = _cell_equal_weights(parts["validation"][GROUP])
    w_test = _cell_equal_weights(parts["test"][GROUP])
    model = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("model", RandomForestRegressor(
            n_estimators=140, max_depth=18, min_samples_leaf=5,
            max_features=0.8, max_samples=0.7, bootstrap=True,
            random_state=42, n_jobs=2,
        )),
    ])
    baseline = DummyRegressor(strategy="mean")
    baseline.fit(np.zeros((len(y_train), 1), dtype=np.float32), y_train, sample_weight=w_train)
    model.fit(x_train, y_train, model__sample_weight=w_train)
    val_pred = model.predict(x_val)
    test_pred = model.predict(x_test)
    val_base = baseline.predict(np.zeros((len(y_val), 1), dtype=np.float32))
    test_base = baseline.predict(np.zeros((len(y_test), 1), dtype=np.float32))
    metrics = {
        "validation_model": _metrics(y_val, val_pred, w_val),
        "validation_baseline": _metrics(y_val, val_base, w_val),
        "test_model": _metrics(y_test, test_pred, w_test),
        "test_baseline": _metrics(y_test, test_base, w_test),
    }
    beats = metrics["test_model"]["mae"] < metrics["test_baseline"]["mae"]
    output.mkdir(parents=True, exist_ok=True)
    stem = f"kit_nmc_multimodal_soh_rf_v{version}"
    model_path = output / f"{stem}.joblib"
    meta_path = output / f"{stem}.metadata.json"
    joblib.dump({"pipeline": model, "feature_columns": active_features, "target": TARGET}, model_path, compress=3)
    metadata = {
        "model_name": stem,
        "model_version": version,
        "model_type": "multimodal_soh_regression_research_candidate",
        "target": TARGET,
        "target_definition": "KIT-native capacity SOH; not conventional capacity retention",
        "feature_columns": active_features,
        "excluded_target_proxies": sorted(FORBIDDEN),
        "modalities": ["EOCV", "EIS", "PULSE"],
        "max_modality_age_days": float(max_modality_age_days),
        "dataset_doi": "10.35097/1969",
        "dataset_license": "CC BY 4.0",
        "dataset_csv_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "rows": int(len(frame)),
        "cells": int(frame[GROUP].nunique()),
        "cell_counts": {name: int(part[GROUP].nunique()) for name, part in parts.items()},
        "row_counts": {name: int(len(part)) for name, part in parts.items()},
        "metrics": metrics,
        "test_mae_beats_baseline": bool(beats),
        "status": "research_candidate_not_production_approved" if beats else "candidate_did_not_beat_baseline",
        "limitations": [
            "Evaluation holds out complete physical cells.",
            "EIS/pulse features are joined using past-only observations within 30 days.",
            "Laboratory KIT NMC/C-SiO data; pack-level field generalisation is unproven.",
            "Research candidate only; not production-approved.",
        ],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    metadata["model_sha256"] = hashlib.sha256(model_path.read_bytes()).hexdigest()
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def main() -> int:
    parser = argparse.ArgumentParser(description="Train past-only KIT EOCV+EIS+pulse SOH candidate.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-dir", default="artifacts/kit_nmc")
    parser.add_argument("--version", default="0.1.0")
    args = parser.parse_args()
    result = train_multimodal(args.input, args.output_dir, args.version)
    print(json.dumps(result, indent=2))
    print("Status:", result["status"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
