"""One-command KIT multimodal feature build and SOH research training."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.ml.training.build_kit_multimodal_features import build_multimodal_dataset
from app.ml.training.train_kit_multimodal_soh import train_multimodal


def execute(archive: str, input_csv: str, feature_output: str, model_output_dir: str, *, max_age_days: float = 30.0,
            version: str = "0.1.0") -> dict[str, Any]:
    output = Path(model_output_dir).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    feature_csv = Path(feature_output).expanduser().resolve()
    report: dict[str, Any] = {
        "batch": "VoltSense KIT Multimodal ML Batch 5",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "feature_build": None,
        "training": None,
        "status": "started",
    }
    manifest = build_multimodal_dataset(
        archive, input_csv, feature_csv, max_age_days=max_age_days
    )
    report["feature_build"] = manifest
    training = train_multimodal(feature_csv, output, version=version,
                                max_modality_age_days=max_age_days)
    report["training"] = training
    report["status"] = training.get("status", "completed")
    report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    report_path = output / "kit_nmc_multimodal_batch5_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["combined_report_path"] = str(report_path)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and train a past-only KIT EOCV+EIS+pulse SOH research candidate.")
    parser.add_argument("--archive", required=True, help="Original KIT result-data TAR archive, may have .zip suffix")
    parser.add_argument("--input", required=True, help="Processed KIT regular-operation EOCV observations CSV")
    parser.add_argument("--feature-output", default="datasets/processed/KIT_NMC_CSiO/multimodal/kit_nmc_multimodal_observations.csv")
    parser.add_argument("--model-output-dir", default="artifacts/kit_nmc")
    parser.add_argument("--max-age-days", type=float, default=30.0)
    parser.add_argument("--version", default="0.1.0")
    args = parser.parse_args()
    result = execute(args.archive, args.input, args.feature_output, args.model_output_dir,
                     max_age_days=args.max_age_days, version=args.version)
    print(json.dumps(result, indent=2))
    print("VoltSense Batch 5 multimodal workflow completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
