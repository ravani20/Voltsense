"""Train an auditable per-chemistry SOH regression candidate from cycle summaries."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

from app.ml.training.dataset_contract import FEATURES, load_cycle_summary_csv, split_rows_by_cell

BACKEND_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ARTIFACTS_DIR = BACKEND_ROOT / "artifacts"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _xy(rows: list[dict[str, Any]], *, require_observed_feature: bool = False) -> tuple[np.ndarray, np.ndarray]:
    x = np.asarray(
        [[row["features"][feature] if row["features"][feature] is not None else np.nan for feature in FEATURES] for row in rows],
        dtype=float,
    )
    y = np.asarray([row["target"] for row in rows], dtype=float)
    if x.ndim != 2 or x.shape[1] != len(FEATURES):
        raise ValueError("Training features have an invalid shape.")
    if not np.isfinite(y).all():
        raise ValueError("Target values contain non-finite values.")
    if require_observed_feature:
        all_missing = [FEATURES[index] for index in range(len(FEATURES)) if not np.isfinite(x[:, index]).any()]
        if all_missing:
            raise ValueError("These features are entirely missing in training data: " + ", ".join(all_missing))
    return x, y


def _metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float | int | None]:
    mae = float(mean_absolute_error(actual, predicted))
    rmse = float(math.sqrt(mean_squared_error(actual, predicted)))
    r2 = float(r2_score(actual, predicted)) if len(actual) >= 2 else None
    return {
        "mae_percentage_points": round(mae, 4),
        "rmse_percentage_points": round(rmse, 4),
        "r2_score": round(r2, 4) if r2 is not None else None,
        "samples": int(len(actual)),
    }


def train_candidate(
    input_path: str | Path,
    *,
    dataset_name: str,
    source_url: str,
    license_note: str,
    chemistry: str | None = None,
    version: str = "0.1.0",
    output_dir: str | Path = DEFAULT_ARTIFACTS_DIR,
    random_state: int = 42,
) -> tuple[Path, Path, dict[str, Any]]:
    source_path = Path(input_path).expanduser().resolve()
    rows, selected_chemistry = load_cycle_summary_csv(source_path, chemistry)
    splits = split_rows_by_cell(rows, random_state=random_state)

    x_train, y_train = _xy(splits["train"], require_observed_feature=True)
    x_val, y_val = _xy(splits["validation"])
    x_test, y_test = _xy(splits["test"])

    # A small CPU-only baseline to keep memory use appropriate for a 16 GB laptop.
    model = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("regressor", RandomForestRegressor(
            n_estimators=200,
            max_depth=14,
            min_samples_leaf=2,
            max_features=1.0,
            random_state=random_state,
            n_jobs=1,
        )),
    ])
    baseline = DummyRegressor(strategy="mean")

    model.fit(x_train, y_train)
    baseline.fit(x_train, y_train)

    validation_metrics = {
        "random_forest": _metrics(y_val, model.predict(x_val)),
        "mean_baseline": _metrics(y_val, baseline.predict(x_val)),
    }
    test_metrics = {
        "random_forest": _metrics(y_test, model.predict(x_test)),
        "mean_baseline": _metrics(y_test, baseline.predict(x_test)),
    }

    test_cell_count = len({row["cell_id"] for row in splits["test"]})
    beats_baseline = (
        test_metrics["random_forest"]["mae_percentage_points"]
        < test_metrics["mean_baseline"]["mae_percentage_points"]
    )
    promotion_recommended = bool(beats_baseline and test_cell_count >= 2)

    safe_chemistry = re.sub(r"[^A-Za-z0-9_-]+", "_", selected_chemistry.lower())
    safe_version = re.sub(r"[^A-Za-z0-9_.-]+", "_", version)
    output_root = Path(output_dir).expanduser().resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    artifact_path = output_root / f"soh_{safe_chemistry}_{safe_version}.joblib"
    metadata_path = output_root / f"soh_{safe_chemistry}_{safe_version}.metadata.json"
    if artifact_path.exists() or metadata_path.exists():
        raise FileExistsError(
            f"Model version already exists: {artifact_path.name}. Choose a new --version; "
            "existing artifacts are never overwritten by this trainer."
        )

    with tempfile.NamedTemporaryFile(prefix="voltsense_soh_", suffix=".joblib", dir=output_root, delete=False) as temp_handle:
        temp_artifact = Path(temp_handle.name)
    try:
        joblib.dump(model, temp_artifact, compress=3)
        os.replace(temp_artifact, artifact_path)
    finally:
        if temp_artifact.exists():
            temp_artifact.unlink()

    metadata: dict[str, Any] = {
        "model_name": f"soh_{safe_chemistry}",
        "version": version,
        "model_type": "regression",
        "task": "state_of_health_estimation",
        "chemistry": selected_chemistry,
        "features": list(FEATURES),
        "target": "soh_percent",
        "target_formula": "discharge_capacity_ah / nominal_capacity_ah * 100",
        "target_units": "percent",
        "dataset": {
            "name": dataset_name,
            "source_url": source_url,
            "license_note": license_note,
            "input_sha256": sha256_file(source_path),
            "rows": len(rows),
            "distinct_cells": len({row["cell_id"] for row in rows}),
        },
        "split_strategy": "cell_group_holdout_70_15_15_approx",
        "split_counts": {
            name: {
                "rows": len(split),
                "distinct_cells": len({row["cell_id"] for row in split}),
            }
            for name, split in splits.items()
        },
        "validation_metrics": validation_metrics,
        "test_metrics": test_metrics,
        "promotion_recommended": promotion_recommended,
        "promotion_note": (
            "Candidate beat the mean baseline on held-out cells. Human review and external validation are still required."
            if promotion_recommended else
            "Do not promote automatically. Candidate did not beat the baseline or the test set contains fewer than two cells."
        ),
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_state": random_state,
        "training_device": "CPU",
        "is_ml_model": True,
        "production_approved": False,
    }

    metadata["artifact_sha256"] = sha256_file(artifact_path)
    temp_metadata = metadata_path.with_suffix(metadata_path.suffix + ".tmp")
    temp_metadata.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    os.replace(temp_metadata, metadata_path)

    return artifact_path, metadata_path, metadata


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Normalized one-row-per-cell-cycle CSV")
    parser.add_argument("--dataset-name", required=True, help="Dataset name/version for provenance")
    parser.add_argument("--source-url", required=True, help="Original source URL")
    parser.add_argument("--license-note", required=True, help="Short note on verified usage terms and required attribution")
    parser.add_argument("--chemistry", help="Optional chemistry filter, e.g. NMC or LFP")
    parser.add_argument("--version", default="0.1.0")
    parser.add_argument("--output-dir", default=str(DEFAULT_ARTIFACTS_DIR))
    parser.add_argument("--random-state", type=int, default=42)
    args = parser.parse_args()

    artifact, metadata_path, metadata = train_candidate(
        args.input,
        dataset_name=args.dataset_name,
        source_url=args.source_url,
        license_note=args.license_note,
        chemistry=args.chemistry,
        version=args.version,
        output_dir=args.output_dir,
        random_state=args.random_state,
    )

    print("VoltSense SOH model candidate trained.")
    print(f"Artifact: {artifact}")
    print(f"Metadata: {metadata_path}")
    print(f"Chemistry: {metadata['chemistry']}")
    print(f"Dataset rows: {metadata['dataset']['rows']}")
    print(f"Distinct cells: {metadata['dataset']['distinct_cells']}")
    print("Validation metrics:")
    print(json.dumps(metadata["validation_metrics"], indent=2))
    print("Held-out test metrics:")
    print(json.dumps(metadata["test_metrics"], indent=2))
    print(f"Promotion recommended: {metadata['promotion_recommended']}")
    print("Production approved: False (manual review and independent validation required).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
