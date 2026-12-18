"""Run the remaining KIT NMC ML Batch 4 tasks from one CLI command.

Registers the existing SOH model as inactive, trains secondary research
candidates, inspects EIS/pulse coverage, and writes one combined report.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.ml.registry.register_kit_nmc_candidate import register_candidate
from app.ml.training.inspect_kit_auxiliary_coverage import inspect_archive
from app.ml.training.train_kit_secondary_models import run_all


def execute(input_csv: str, archive: str, output_dir: str, *, version: str = "0.1.0",
            condition: int = 1, horizon_cycles: int = 50, anchor_step: int = 10,
            skip_registry: bool = False, skip_auxiliary_coverage: bool = False) -> dict[str, Any]:
    output = Path(output_dir).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {
        "batch": "VoltSense KIT ML Bulk Batch 4",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "registry": None,
        "secondary_training": None,
        "auxiliary_coverage": None,
    }

    if skip_registry:
        report["registry"] = {"status": "skipped_by_request"}
    else:
        try:
            report["registry"] = {"status": "completed", "message": register_candidate(version)}
        except Exception as exc:  # keep the other independent analysis tasks running
            report["registry"] = {"status": "failed", "reason": f"{type(exc).__name__}: {exc}"}

    try:
        report["secondary_training"] = run_all(
            input_csv,
            output,
            condition=condition,
            horizon_cycles=horizon_cycles,
            anchor_step=anchor_step,
        )
    except Exception as exc:
        report["secondary_training"] = {"status": "failed", "reason": f"{type(exc).__name__}: {exc}"}

    if skip_auxiliary_coverage:
        report["auxiliary_coverage"] = {"status": "skipped_by_request"}
    else:
        try:
            report["auxiliary_coverage"] = inspect_archive(archive)
            report["auxiliary_coverage"]["status"] = "completed"
        except Exception as exc:
            report["auxiliary_coverage"] = {"status": "failed", "reason": f"{type(exc).__name__}: {exc}"}

    report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    report_path = output / "kit_ml_batch4_combined_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["combined_report_path"] = str(report_path)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run KIT NMC model registration, secondary training and auxiliary coverage in bulk.")
    parser.add_argument("--input", required=True, help="Processed KIT EOCV observations CSV")
    parser.add_argument("--archive", required=True, help="Original KIT result-data TAR archive (may have .zip suffix)")
    parser.add_argument("--output-dir", default="artifacts/kit_nmc")
    parser.add_argument("--version", default="0.1.0")
    parser.add_argument("--condition", type=int, choices=(1,), default=1)
    parser.add_argument("--horizon-cycles", type=int, default=50)
    parser.add_argument("--anchor-step", type=int, default=10)
    parser.add_argument("--skip-registry", action="store_true")
    parser.add_argument("--skip-auxiliary-coverage", action="store_true")
    args = parser.parse_args()
    result = execute(
        args.input, args.archive, args.output_dir,
        version=args.version,
        condition=args.condition,
        horizon_cycles=args.horizon_cycles,
        anchor_step=args.anchor_step,
        skip_registry=args.skip_registry,
        skip_auxiliary_coverage=args.skip_auxiliary_coverage,
    )
    print(json.dumps(result, indent=2))
    print("Batch 4 combined report written.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
