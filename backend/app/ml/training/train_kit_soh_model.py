"""Memory-conscious KIT-specific SOH regression training.

Target: KIT-native `kit_soh_cap_pct` only. This is not conventional capacity
retention. Physical cells are split as groups before model fitting. The model
uses an explicit allowlist from kit_nmc_adapter.MODEL_FEATURES; capacity and
SOH target/proxy fields are never model inputs.

Defaults are deliberately bounded for a 16 GB Windows development laptop:
120 trees, max depth 18, leaf size 5, at most two parallel jobs, and 70%
bootstrap samples per tree. This is a research candidate, not production approval.
"""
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

from app.ml.training.kit_nmc_adapter import (
    DATASET_DOI,
    DATASET_LICENSE,
    DATASET_URL,
    MODEL_FEATURES,
)

TARGET = "kit_soh_cap_pct"
GROUP = "cell_id"
FORBIDDEN_FEATURES = {
    TARGET,
    "soh_cap",
    "cap_aged_est_ah",
    "delta_q_ah",
    "delta_q_chg_ah",
    "delta_q_dischg_ah",
    "delta_e_wh",
    "delta_e_chg_wh",
    "delta_e_dischg_wh",
    "soh_imp",
}


def _validate_feature_policy() -> None:
    overlap = sorted(set(MODEL_FEATURES) & FORBIDDEN_FEATURES)
    if overlap:
        raise ValueError(f"Target/proxy leakage in MODEL_FEATURES: {overlap}")
    if GROUP in MODEL_FEATURES:
        raise ValueError("Cell identifier must not be a model feature.")


def load_kit_frame(input_path: str | Path, condition: int | None = None) -> pd.DataFrame:
    path = Path(input_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    _validate_feature_policy()
    required = [GROUP, TARGET, "cyc_condition", *MODEL_FEATURES]
    # Read only the columns needed by the model. The audit-only capacity column
    # remains in the source CSV but is never loaded into the feature matrix.
    frame = pd.read_csv(
        path,
        usecols=lambda column: column in set(required),
        dtype={GROUP: "category"},
        low_memory=False,
    )
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise ValueError("KIT CSV missing required columns: " + ", ".join(missing))
    for name in [TARGET, "cyc_condition", *MODEL_FEATURES]:
        frame[name] = pd.to_numeric(frame[name], errors="coerce")
    frame = frame.replace([np.inf, -np.inf], np.nan)
    frame = frame.dropna(subset=[GROUP, TARGET]).copy()
    if condition is not None:
        frame = frame.loc[frame["cyc_condition"].round().eq(condition)].copy()
    if frame.empty:
        raise ValueError("No labelled KIT observations remain after filtering.")
    cells = int(frame[GROUP].nunique())
    if cells < 5:
        raise ValueError(f"At least 5 distinct physical cells are required; found {cells}.")
    if not np.isfinite(frame[TARGET].to_numpy(dtype=np.float64)).all():
        raise ValueError("Target contains non-finite values after cleaning.")
    return frame.reset_index(drop=True)


def split_cells(frame: pd.DataFrame, random_state: int = 42) -> dict[str, pd.DataFrame]:
    cells = sorted(frame[GROUP].astype(str).unique().tolist())
    if len(cells) < 5:
        raise ValueError(f"At least 5 distinct cells are required; found {len(cells)}.")
    rng = random.Random(random_state)
    rng.shuffle(cells)
    test_n = max(1, round(len(cells) * 0.15))
    val_n = max(1, round(len(cells) * 0.15))
    test_cells = set(cells[:test_n])
    val_cells = set(cells[test_n:test_n + val_n])
    train_cells = set(cells[test_n + val_n:])
    if len(train_cells) < 3:
        raise ValueError("At least three training cells must remain after grouped splitting.")

    cell_as_text = frame[GROUP].astype(str)
    parts = {
        "train": frame.loc[cell_as_text.isin(train_cells)].copy(),
        "validation": frame.loc[cell_as_text.isin(val_cells)].copy(),
        "test": frame.loc[cell_as_text.isin(test_cells)].copy(),
    }
    groups = {name: set(part[GROUP].astype(str).unique()) for name, part in parts.items()}
    if (groups["train"] & groups["validation"] or groups["train"] & groups["test"]
            or groups["validation"] & groups["test"]):
        raise RuntimeError("Physical cell leakage detected across splits.")
    return parts


def _cell_equal_weights(cell_ids: pd.Series) -> np.ndarray:
    """Give each physical cell equal total weight using a writable array.

    Pandas may expose a read-only NumPy view from ``Series.to_numpy`` (for
    example with categorical/extension-backed data). Always materialise an
    owned, writable float64 array before in-place normalisation.
    """
    if len(cell_ids) == 0:
        raise ValueError("Cannot calculate cell-equal weights for an empty series.")

    cell_text = cell_ids.astype(str)
    counts = cell_text.value_counts()
    weights = np.array(
        cell_text.map(lambda value: 1.0 / float(counts[value])).to_numpy(),
        dtype=np.float64,
        copy=True,
    )

    total = float(weights.sum())
    if not np.isfinite(total) or total <= 0.0:
        raise ValueError("Cell-equal sample weights could not be normalised.")

    # Normalise to mean one; each physical cell still has equal total weight.
    weights *= len(weights) / total
    return weights


def _metrics(y_true: np.ndarray, y_pred: np.ndarray, weights: np.ndarray | None = None) -> dict[str, float | None]:
    result: dict[str, float | None] = {
        "mae": float(mean_absolute_error(y_true, y_pred, sample_weight=weights)),
        "rmse": float(math.sqrt(mean_squared_error(y_true, y_pred, sample_weight=weights))),
        "r2": None,
        "n_rows": int(len(y_true)),
    }
    try:
        if len(y_true) >= 2 and float(np.var(y_true)) > 0:
            result["r2"] = float(r2_score(y_true, y_pred, sample_weight=weights))
    except ValueError:
        result["r2"] = None
    return result


def _cell_mean_metrics(frame: pd.DataFrame, predictions: np.ndarray) -> dict[str, float | int | None]:
    scored = pd.DataFrame({
        GROUP: frame[GROUP].astype(str).to_numpy(),
        "actual": frame[TARGET].to_numpy(dtype=np.float64),
        "predicted": predictions.astype(np.float64),
    })
    by_cell = scored.groupby(GROUP, observed=True)[["actual", "predicted"]].mean()
    actual = by_cell["actual"].to_numpy()
    predicted = by_cell["predicted"].to_numpy()
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "rmse": float(math.sqrt(mean_squared_error(actual, predicted))),
        "r2": float(r2_score(actual, predicted)) if len(actual) >= 2 and np.var(actual) > 0 else None,
        "n_cells": int(len(by_cell)),
    }


def select_active_features(train_frame: pd.DataFrame) -> list[str]:
    """Return varying, non-empty allowlisted inputs for the training cohort."""
    return [
        name for name in MODEL_FEATURES
        if train_frame[name].notna().any()
        and train_frame[name].nunique(dropna=True) > 1
    ]


def _make_matrix(frame: pd.DataFrame, features: list[str]) -> np.ndarray:
    return frame[features].to_numpy(dtype=np.float32, copy=True)


def train(
    input_path: str | Path,
    output_dir: str | Path,
    *,
    version: str = "0.1.0",
    random_state: int = 42,
    condition: int | None = 1,
    n_estimators: int = 120,
    max_depth: int = 18,
    min_samples_leaf: int = 5,
    n_jobs: int = 2,
    max_samples: float = 0.7,
) -> dict[str, Any]:
    frame = load_kit_frame(input_path, condition=condition)
    splits = split_cells(frame, random_state=random_state)

    # A feature that is constant in the selected cohort contains no predictive
    # information. For example, cyc_condition is always 1 when training only
    # regular-operation records, so remove it rather than passing a constant
    # column into the estimator.
    active_features = select_active_features(splits["train"])
    if not active_features:
        raise ValueError("No usable model features found in KIT observations.")

    x_train = _make_matrix(splits["train"], active_features)
    x_val = _make_matrix(splits["validation"], active_features)
    x_test = _make_matrix(splits["test"], active_features)
    y_train = splits["train"][TARGET].to_numpy(dtype=np.float64)
    y_val = splits["validation"][TARGET].to_numpy(dtype=np.float64)
    y_test = splits["test"][TARGET].to_numpy(dtype=np.float64)
    train_weights = _cell_equal_weights(splits["train"][GROUP])
    val_weights = _cell_equal_weights(splits["validation"][GROUP])
    test_weights = _cell_equal_weights(splits["test"][GROUP])

    candidate = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("model", RandomForestRegressor(
            n_estimators=n_estimators,
            max_depth=max_depth,
            min_samples_leaf=min_samples_leaf,
            max_features=0.8,
            max_samples=max_samples,
            bootstrap=True,
            random_state=random_state,
            n_jobs=n_jobs,
        )),
    ])
    baseline = DummyRegressor(strategy="mean")
    baseline.fit(np.zeros((len(y_train), 1), dtype=np.float32), y_train, sample_weight=train_weights)
    candidate.fit(x_train, y_train, model__sample_weight=train_weights)

    y_val_rf = candidate.predict(x_val)
    y_test_rf = candidate.predict(x_test)
    y_val_base = baseline.predict(np.zeros((len(y_val), 1), dtype=np.float32))
    y_test_base = baseline.predict(np.zeros((len(y_test), 1), dtype=np.float32))

    metrics = {
        "validation_random_forest_row_weighted": _metrics(y_val, y_val_rf, val_weights),
        "validation_random_forest_cell_means": _cell_mean_metrics(splits["validation"], y_val_rf),
        "validation_mean_baseline_row_weighted": _metrics(y_val, y_val_base, val_weights),
        "test_random_forest_row_weighted": _metrics(y_test, y_test_rf, test_weights),
        "test_random_forest_cell_means": _cell_mean_metrics(splits["test"], y_test_rf),
        "test_mean_baseline_row_weighted": _metrics(y_test, y_test_base, test_weights),
    }
    candidate_beats_baseline = (
        metrics["test_random_forest_row_weighted"]["mae"]
        < metrics["test_mean_baseline_row_weighted"]["mae"]
    )

    source = Path(input_path).expanduser().resolve()
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    output = Path(output_dir).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    stem = f"kit_nmc_soh_cap_rf_v{version}"
    model_path = output / f"{stem}.joblib"
    metadata_path = output / f"{stem}.metadata.json"

    split_cell_ids = {
        name: sorted(part[GROUP].astype(str).unique().tolist())
        for name, part in splits.items()
    }
    targets = frame[TARGET].to_numpy(dtype=np.float64)
    metadata: dict[str, Any] = {
        "model_name": "KIT NMC/C-SiO dataset-native capacity-based SOH estimator",
        "model_version": version,
        "model_type": "regression",
        "status": "research_candidate_not_production_approved" if candidate_beats_baseline else "candidate_did_not_beat_baseline",
        "chemistry": "NMC_C_SiO",
        "dataset_doi": DATASET_DOI,
        "dataset_url": DATASET_URL,
        "dataset_license": DATASET_LICENSE,
        "input_csv": source.name,
        "input_csv_sha256": digest,
        "target": TARGET,
        "target_definition": "KIT-native soh_cap; 100% at nominal capacity, 0% at the operation-specific minimum capacity threshold; not conventional capacity retention; do not clip without a separate scientific rule.",
        "condition_filter": condition,
        "feature_columns": active_features,
        "excluded_target_or_proxy_columns": sorted(FORBIDDEN_FEATURES),
        "row_counts": {name: int(len(part)) for name, part in splits.items()},
        "cell_counts": {name: int(len(ids)) for name, ids in split_cell_ids.items()},
        "cell_ids": split_cell_ids,
        "target_distribution": {
            "min": float(np.min(targets)),
            "p01": float(np.quantile(targets, 0.01)),
            "median": float(np.median(targets)),
            "p99": float(np.quantile(targets, 0.99)),
            "max": float(np.max(targets)),
            "negative_count": int(np.sum(targets < 0)),
            "above_100_count": int(np.sum(targets > 100)),
        },
        "metrics": metrics,
        "training_parameters": {
            "n_estimators": n_estimators,
            "max_depth": max_depth,
            "min_samples_leaf": min_samples_leaf,
            "max_features": 0.8,
            "max_samples": max_samples,
            "n_jobs": n_jobs,
            "cell_balanced_sample_weights": True,
        },
        "random_state": random_state,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "limitations": [
            "Physical cells are kept disjoint across train, validation and test.",
            "Training rows are weighted so each training cell contributes equal total weight.",
            "KIT-native soh_cap is not conventional capacity retention.",
            "Results apply to this laboratory dataset and protocol; pack-level field generalisation is unproven.",
            "Candidate is not production-approved; compare held-out metrics and review cell-level errors.",
        ],
    }
    bundle = {
        "pipeline": candidate,
        "feature_columns": active_features,
        "target": TARGET,
        "metadata": metadata,
    }
    joblib.dump(bundle, model_path, compress=3)
    metadata["model_sha256"] = hashlib.sha256(model_path.read_bytes()).hexdigest()
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print("KIT NMC/C-SiO model training completed")
    print(f"Model candidate: {model_path}")
    print(f"Metadata: {metadata_path}")
    print(f"Rows: {len(frame):,} | cells: {frame[GROUP].nunique():,}")
    print(json.dumps(metrics, indent=2))
    print(f"Test MAE beats weighted mean baseline: {candidate_beats_baseline}")
    print(f"Status: {metadata['status']}")
    return metadata


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Train a resource-bounded KIT-specific Random Forest for KIT-native soh_cap."
    )
    parser.add_argument("--input", required=True, help="CSV produced by kit_nmc_adapter.py")
    parser.add_argument("--output-dir", default="artifacts/kit_nmc", help="Local model artifact directory")
    parser.add_argument("--version", default="0.1.0")
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--condition", type=int, choices=(0, 1, 2), default=1)
    parser.add_argument("--n-estimators", type=int, default=120)
    parser.add_argument("--max-depth", type=int, default=18)
    parser.add_argument("--min-samples-leaf", type=int, default=5)
    parser.add_argument("--n-jobs", type=int, default=2)
    parser.add_argument("--max-samples", type=float, default=0.7)
    args = parser.parse_args()
    if args.n_estimators < 10 or args.n_estimators > 500:
        parser.error("--n-estimators must be between 10 and 500.")
    if args.max_depth < 4 or args.max_depth > 30:
        parser.error("--max-depth must be between 4 and 30.")
    if args.min_samples_leaf < 2:
        parser.error("--min-samples-leaf must be at least 2.")
    if args.n_jobs < 1 or args.n_jobs > 4:
        parser.error("--n-jobs must be between 1 and 4 on this development workflow.")
    if not 0.1 <= args.max_samples <= 1.0:
        parser.error("--max-samples must be between 0.1 and 1.0.")
    train(
        args.input, args.output_dir, version=args.version,
        random_state=args.random_state, condition=args.condition,
        n_estimators=args.n_estimators, max_depth=args.max_depth,
        min_samples_leaf=args.min_samples_leaf, n_jobs=args.n_jobs,
        max_samples=args.max_samples,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
