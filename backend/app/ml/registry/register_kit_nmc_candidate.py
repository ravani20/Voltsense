from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from app.db.session import SessionLocal
from app.repositories.model_version_repository import ModelVersionRepository
from app.schemas.model_version import ModelVersionCreate

BACKEND_ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS_ROOT = BACKEND_ROOT / "artifacts"


def register_candidate(version: str = "0.1.0") -> str:
    stem = f"kit_nmc_soh_cap_rf_v{version}"
    model_path = ARTIFACTS_ROOT / "kit_nmc" / f"{stem}.joblib"
    metadata_path = ARTIFACTS_ROOT / "kit_nmc" / f"{stem}.metadata.json"
    if not model_path.is_file() or not metadata_path.is_file():
        raise FileNotFoundError("Expected KIT SOH model and metadata files are missing.")

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if metadata.get("status") != "research_candidate_not_production_approved":
        raise ValueError("Model did not qualify as a research candidate against the held-out baseline.")
    if metadata.get("model_version") != version:
        raise ValueError("Requested version does not match model metadata.")
    actual_sha = hashlib.sha256(model_path.read_bytes()).hexdigest()
    if actual_sha.lower() != str(metadata.get("model_sha256", "")).lower():
        raise ValueError("Model artifact checksum does not match its metadata.")

    metrics = metadata.get("metrics", {})
    test = metrics.get("test_random_forest_row_weighted", {})
    baseline = metrics.get("test_mean_baseline_row_weighted", {})
    mae = test.get("mae")
    rmse = test.get("rmse")
    baseline_mae = baseline.get("mae")
    if mae is None or rmse is None or baseline_mae is None or float(mae) >= float(baseline_mae):
        raise ValueError("Held-out MAE does not beat the mean baseline; refusing registration.")

    model_name = metadata.get("model_name", "KIT NMC/C-SiO SOH research candidate")
    relative_artifact = f"kit_nmc/{model_path.name}"
    description = (
        "INACTIVE RESEARCH CANDIDATE. Predicts KIT-native soh_cap, not conventional capacity retention. "
        f"Held-out MAE={float(mae):.6f}, RMSE={float(rmse):.6f}; "
        f"held-out baseline MAE={float(baseline_mae):.6f}. Not production-approved."
    )

    db = SessionLocal()
    try:
        existing = ModelVersionRepository.get_by_name_version(db, model_name, version)
        if existing is not None:
            return (
                f"Already registered: model_version_id={existing.id}, "
                f"is_active={bool(existing.is_active)}; no changes made."
            )

        data = ModelVersionCreate(
            model_name=model_name,
            version=version,
            model_type="soh_regression_research_candidate",
            dataset_name="KIT NMC/C-SiO dataset (DOI 10.35097/1969)",
            accuracy=None,
            mae=float(mae),
            rmse=float(rmse),
            is_active=False,
            artifact_path=relative_artifact,
            description=description,
        )
        record = ModelVersionRepository.create(db, data)
        return f"Registered inactive research candidate: model_version_id={record.id}, artifact={relative_artifact}"
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Register KIT NMC SOH as an inactive research candidate.")
    parser.add_argument("--version", default="0.1.0")
    args = parser.parse_args()
    print(register_candidate(args.version))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
