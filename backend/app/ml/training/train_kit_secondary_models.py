"""Train optional KIT NMC degradation, RUL and operating-anomaly candidates.

All regression labels are derived from future observations within the same cell;
physical cells remain disjoint across train/validation/test. RUL is only trained
when enough cells are observed crossing the explicitly defined 80% conventional
capacity-retention threshold. The anomaly model is not a safety classifier.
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
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

from app.ml.training.kit_nmc_adapter import MODEL_FEATURES
from app.ml.training.train_kit_soh_model import _cell_equal_weights, select_active_features

GROUP = "cell_id"
SOH_TARGET = "kit_soh_cap_pct"
CYCLE = "num_cycles_op"
# KIT regular-operation convention: 0% at 40% nominal capacity, 100% at nominal.
# Therefore 80% conventional retention maps to KIT-native SOH = (80-40)/(100-40)*100.
CONVENTIONAL_EOL_RETENTION_PCT = 80.0
KIT_REGULAR_MIN_RETENTION_PCT = 40.0
KIT_EOL_THRESHOLD = (
    (CONVENTIONAL_EOL_RETENTION_PCT - KIT_REGULAR_MIN_RETENTION_PCT)
    / (100.0 - KIT_REGULAR_MIN_RETENTION_PCT)
    * 100.0
)
THERMAL_FEATURES = [
    "t_start_deg_c", "t_end_deg_c", "age_temp", "age_soc",
    "age_chg_rate", "age_dischg_rate", "cyc_duration_s",
]


def _read_frame(input_path: str | Path, condition: int = 1) -> pd.DataFrame:
    required = [GROUP, SOH_TARGET, CYCLE, "cyc_condition", *MODEL_FEATURES, *THERMAL_FEATURES]
    path = Path(input_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    frame = pd.read_csv(path, usecols=lambda c: c in set(required), dtype={GROUP: "category"}, low_memory=False)
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise ValueError("Dataset is missing required columns: " + ", ".join(missing))
    for col in set(required) - {GROUP}:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame = frame.replace([np.inf, -np.inf], np.nan)
    frame = frame.dropna(subset=[GROUP, SOH_TARGET, CYCLE])
    frame = frame.loc[frame["cyc_condition"].round().eq(condition)].copy()
    if frame[GROUP].nunique() < 5:
        raise ValueError("At least five physical cells are required.")
    return frame.reset_index(drop=True)


def _cycle_summary(frame: pd.DataFrame) -> pd.DataFrame:
    cols = list(dict.fromkeys([GROUP, CYCLE, SOH_TARGET, *MODEL_FEATURES]))
    data = frame[cols].copy()
    # GROUP and CYCLE are grouping keys, not aggregated columns. CYCLE is also
    # present in MODEL_FEATURES; aggregating it and then reset_index() would
    # create a duplicate num_cycles_op column.
    aggregate_cols = [c for c in cols if c not in {GROUP, CYCLE}]
    summary = (
        data.groupby([GROUP, CYCLE], observed=True, sort=True)[aggregate_cols]
        .median()
        .reset_index()
    )
    return summary.sort_values([GROUP, CYCLE], kind="mergesort").reset_index(drop=True)


def build_degradation_frame(
    frame: pd.DataFrame,
    horizon_cycles: int = 50,
    anchor_step: int = 10,
) -> pd.DataFrame:
    if horizon_cycles <= 0 or anchor_step <= 0:
        raise ValueError("horizon_cycles and anchor_step must be positive.")
    summary = _cycle_summary(frame)
    records: list[pd.DataFrame] = []
    for cell_id, group in summary.groupby(GROUP, observed=True, sort=False):
        group = group.reset_index(drop=True)
        cycles = group[CYCLE].to_numpy(dtype=np.float64)
        targets = group[SOH_TARGET].to_numpy(dtype=np.float64)
        anchors = np.arange(0, len(group), anchor_step, dtype=np.int64)
        future = np.searchsorted(cycles, cycles[anchors] + horizon_cycles, side="left")
        valid = (future < len(cycles)) & (future > anchors)
        if not valid.any():
            continue
        anchor_idx = anchors[valid]
        future_idx = future[valid]
        sample = group.iloc[anchor_idx][[GROUP, *MODEL_FEATURES]].copy()
        target_name = f"delta_kit_soh_points_next_{horizon_cycles}_cycles"
        sample[target_name] = targets[anchor_idx] - targets[future_idx]
        sample["label_horizon_cycles"] = cycles[future_idx] - cycles[anchor_idx]
        records.append(sample)
    if not records:
        raise ValueError("No future-degradation labels could be constructed; check cycle coverage.")
    result = pd.concat(records, ignore_index=True)
    if result[GROUP].nunique() < 5:
        raise ValueError(f"Degradation target available for only {result[GROUP].nunique()} cells; at least five required.")
    return result


def build_rul_frame(
    frame: pd.DataFrame,
    anchor_step: int = 10,
    min_cells: int = 5,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    if anchor_step <= 0:
        raise ValueError("anchor_step must be positive.")
    summary = _cycle_summary(frame)
    records: list[pd.DataFrame] = []
    crossing_cells: list[str] = []
    for cell_id, group in summary.groupby(GROUP, observed=True, sort=False):
        group = group.reset_index(drop=True)
        cycles = group[CYCLE].to_numpy(dtype=np.float64)
        targets = group[SOH_TARGET].to_numpy(dtype=np.float64)
        crossings = np.flatnonzero(targets <= KIT_EOL_THRESHOLD)
        if not len(crossings):
            continue
        eol_idx = int(crossings[0])
        if eol_idx == 0 or not np.any(targets[:eol_idx] > KIT_EOL_THRESHOLD):
            continue
        anchors = np.arange(0, eol_idx, anchor_step, dtype=np.int64)
        anchors = anchors[targets[anchors] > KIT_EOL_THRESHOLD]
        if not len(anchors):
            continue
        sample = group.iloc[anchors][[GROUP, *MODEL_FEATURES]].copy()
        sample["remaining_operational_cycles_to_eol"] = cycles[eol_idx] - cycles[anchors]
        records.append(sample)
        crossing_cells.append(str(cell_id))
    result = pd.concat(records, ignore_index=True) if records else pd.DataFrame()
    if not records or result[GROUP].nunique() < min_cells:
        count = int(result[GROUP].nunique()) if not result.empty else 0
        raise ValueError(
            f"RUL training skipped: only {count} cells have an observed crossing of the "
            f"80% conventional-retention threshold (KIT SOH {KIT_EOL_THRESHOLD:.4f}); "
            f"at least {min_cells} are required. Do not extrapolate unsupported RUL labels."
        )
    return result, {
        "eol_definition": "80% conventional capacity retention",
        "kit_native_threshold_pct": KIT_EOL_THRESHOLD,
        "kit_regular_operation_minimum_retention_pct": KIT_REGULAR_MIN_RETENTION_PCT,
        "crossing_cell_count": len(crossing_cells),
        "crossing_cell_ids": sorted(crossing_cells),
        "censoring_policy": "Cells with no observed threshold crossing are excluded from supervised RUL training.",
    }


def _split_by_cell(frame: pd.DataFrame, random_state: int = 42) -> dict[str, pd.DataFrame]:
    cells = frame[GROUP].astype(str).unique().tolist()
    if len(cells) < 5:
        raise ValueError("At least five cells are required for grouped evaluation.")
    rng = random.Random(random_state)
    rng.shuffle(cells)
    n_test = max(1, round(len(cells) * 0.15))
    n_val = max(1, round(len(cells) * 0.15))
    test, validation = set(cells[:n_test]), set(cells[n_test:n_test+n_val])
    train = set(cells[n_test+n_val:])
    parts = {
        "train": frame.loc[frame[GROUP].astype(str).isin(train)].copy(),
        "validation": frame.loc[frame[GROUP].astype(str).isin(validation)].copy(),
        "test": frame.loc[frame[GROUP].astype(str).isin(test)].copy(),
    }
    sets = {k: set(v[GROUP].astype(str).unique()) for k, v in parts.items()}
    if sets["train"] & sets["validation"] or sets["train"] & sets["test"] or sets["validation"] & sets["test"]:
        raise RuntimeError("Cell leakage detected across secondary-model splits.")
    return parts


def _score(y: np.ndarray, pred: np.ndarray, weights: np.ndarray) -> dict[str, Any]:
    return {
        "mae": float(mean_absolute_error(y, pred, sample_weight=weights)),
        "rmse": float(math.sqrt(mean_squared_error(y, pred, sample_weight=weights))),
        "r2": float(r2_score(y, pred, sample_weight=weights)) if len(y) > 1 and np.var(y) > 0 else None,
        "n_rows": int(len(y)),
    }


def _train_future_regressor(
    frame: pd.DataFrame,
    *,
    target: str,
    output_dir: Path,
    artifact_stem: str,
    dataset_sha256: str,
    extra_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    parts = _split_by_cell(frame)
    features = select_active_features(parts["train"])
    if not features:
        raise ValueError(f"No non-constant model features available for {target}.")
    x_train = parts["train"][features].to_numpy(dtype=np.float32, copy=True)
    x_val = parts["validation"][features].to_numpy(dtype=np.float32, copy=True)
    x_test = parts["test"][features].to_numpy(dtype=np.float32, copy=True)
    y_train = parts["train"][target].to_numpy(dtype=np.float64)
    y_val = parts["validation"][target].to_numpy(dtype=np.float64)
    y_test = parts["test"][target].to_numpy(dtype=np.float64)
    w_train = _cell_equal_weights(parts["train"][GROUP])
    w_val = _cell_equal_weights(parts["validation"][GROUP])
    w_test = _cell_equal_weights(parts["test"][GROUP])

    model = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("model", RandomForestRegressor(
            n_estimators=100, max_depth=16, min_samples_leaf=8,
            max_features=0.8, max_samples=0.7, bootstrap=True,
            random_state=42, n_jobs=2,
        )),
    ])
    baseline = DummyRegressor(strategy="mean")
    baseline.fit(np.zeros((len(y_train), 1), dtype=np.float32), y_train, sample_weight=w_train)
    model.fit(x_train, y_train, model__sample_weight=w_train)
    val_pred, test_pred = model.predict(x_val), model.predict(x_test)
    val_base = baseline.predict(np.zeros((len(y_val), 1), dtype=np.float32))
    test_base = baseline.predict(np.zeros((len(y_test), 1), dtype=np.float32))
    metrics = {
        "validation_model": _score(y_val, val_pred, w_val),
        "validation_mean_baseline": _score(y_val, val_base, w_val),
        "test_model": _score(y_test, test_pred, w_test),
        "test_mean_baseline": _score(y_test, test_base, w_test),
    }
    beats = metrics["test_model"]["mae"] < metrics["test_mean_baseline"]["mae"]
    output_dir.mkdir(parents=True, exist_ok=True)
    model_path = output_dir / f"{artifact_stem}.joblib"
    metadata_path = output_dir / f"{artifact_stem}.metadata.json"
    bundle = {"pipeline": model, "feature_columns": features, "target": target}
    joblib.dump(bundle, model_path, compress=3)
    metadata = {
        "model_name": artifact_stem,
        "model_version": "0.1.0",
        "model_type": "future_regression_research_candidate",
        "target": target,
        "feature_columns": features,
        "dataset_doi": "10.35097/1969",
        "dataset_license": "CC BY 4.0",
        "dataset_csv_sha256": dataset_sha256,
        "row_counts": {k: int(len(v)) for k, v in parts.items()},
        "cell_counts": {k: int(v[GROUP].nunique()) for k, v in parts.items()},
        "metrics": metrics,
        "test_mae_beats_mean_baseline": bool(beats),
        "status": "research_candidate_not_production_approved" if beats else "candidate_did_not_beat_baseline",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "limitations": [
            "Evaluation splits hold out complete physical cells.",
            "Laboratory KIT NMC/C-SiO protocol only; pack-level field generalisation is unproven.",
            "Research candidate only; not production-approved.",
        ],
    }
    if extra_metadata:
        metadata.update(extra_metadata)
    metadata["model_sha256"] = hashlib.sha256(model_path.read_bytes()).hexdigest()
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def train_thermal_anomaly(frame: pd.DataFrame, output_dir: Path, dataset_sha256: str) -> dict[str, Any]:
    usable = frame[THERMAL_FEATURES].replace([np.inf, -np.inf], np.nan).dropna()
    if len(usable) < 100:
        raise ValueError("At least 100 complete operating/temperature rows are required for anomaly exploration.")
    if len(usable) > 100_000:
        usable = usable.sample(n=100_000, random_state=42)
    model = IsolationForest(
        n_estimators=100, contamination=0.01, max_samples=min(10_000, len(usable)),
        random_state=42, n_jobs=2,
    )
    model.fit(usable.to_numpy(dtype=np.float32, copy=True))
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = "kit_nmc_operating_anomaly_iforest_v0.1.0"
    model_path = output_dir / f"{stem}.joblib"
    metadata_path = output_dir / f"{stem}.metadata.json"
    joblib.dump({"pipeline": model, "feature_columns": THERMAL_FEATURES}, model_path, compress=3)
    metadata = {
        "model_name": stem,
        "model_version": "0.1.0",
        "model_type": "unsupervised_operating_anomaly_research_candidate",
        "feature_columns": THERMAL_FEATURES,
        "dataset_doi": "10.35097/1969",
        "dataset_license": "CC BY 4.0",
        "dataset_csv_sha256": dataset_sha256,
        "fit_rows": int(len(usable)),
        "contamination_parameter": 0.01,
        "status": "exploratory_anomaly_detector_not_thermal_safety_model",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "limitations": [
            "Unsupervised outlier scoring only; no labelled thermal-failure events were supplied.",
            "Must not be interpreted as a thermal safety classifier, alarm threshold, or protection system.",
            "Laboratory dataset distribution only; field thresholds require separate validated evidence.",
        ],
        "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def run_all(input_path: str | Path, output_dir: str | Path, condition: int = 1,
            horizon_cycles: int = 50, anchor_step: int = 10) -> dict[str, Any]:
    source = Path(input_path).expanduser().resolve()
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    frame = _read_frame(source, condition=condition)
    out = Path(output_dir).expanduser().resolve()
    results: dict[str, Any] = {"dataset_rows": int(len(frame)), "dataset_cells": int(frame[GROUP].nunique()), "dataset_sha256": digest}

    try:
        degradation = build_degradation_frame(frame, horizon_cycles=horizon_cycles, anchor_step=anchor_step)
        results["degradation"] = _train_future_regressor(
            degradation,
            target=f"delta_kit_soh_points_next_{horizon_cycles}_cycles",
            output_dir=out,
            artifact_stem=f"kit_nmc_degradation_{horizon_cycles}cycles_rf_v0.1.0",
            dataset_sha256=digest,
            extra_metadata={"forecast_horizon_operational_cycles": horizon_cycles},
        )
    except ValueError as exc:
        results["degradation"] = {"status": "skipped", "reason": str(exc)}

    try:
        rul_frame, rul_info = build_rul_frame(frame, anchor_step=anchor_step)
        results["rul"] = _train_future_regressor(
            rul_frame,
            target="remaining_operational_cycles_to_eol",
            output_dir=out,
            artifact_stem="kit_nmc_rul_to_80retention_rf_v0.1.0",
            dataset_sha256=digest,
            extra_metadata=rul_info,
        )
    except ValueError as exc:
        results["rul"] = {"status": "skipped", "reason": str(exc)}

    try:
        results["operating_anomaly"] = train_thermal_anomaly(frame, out, digest)
    except ValueError as exc:
        results["operating_anomaly"] = {"status": "skipped", "reason": str(exc)}

    report_path = out / "kit_nmc_secondary_training_report.json"
    out.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Train KIT NMC future-degradation, RUL and exploratory anomaly candidates.")
    parser.add_argument("--input", required=True, help="Normalized KIT EOCV observations CSV")
    parser.add_argument("--output-dir", default="artifacts/kit_nmc")
    parser.add_argument("--condition", type=int, choices=(1,), default=1)
    parser.add_argument("--horizon-cycles", type=int, default=50)
    parser.add_argument("--anchor-step", type=int, default=10)
    args = parser.parse_args()
    result = run_all(args.input, args.output_dir, args.condition, args.horizon_cycles, args.anchor_step)
    print(json.dumps(result, indent=2))
    skipped = [name for name in ("degradation", "rul", "operating_anomaly") if result.get(name, {}).get("status") == "skipped"]
    print(f"Secondary training complete. Skipped models: {skipped or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
