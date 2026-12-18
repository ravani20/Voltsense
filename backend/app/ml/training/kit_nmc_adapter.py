"""Prepare compact, auditable cycle/check-up observations from KIT's NMC/C-SiO v2 result data.

The source file has a .zip suffix but is an outer TAR archive containing nested ZIPs.
This adapter reads those archives in memory and does not extract raw files to disk.

Important target semantics:
- kit_soh_cap_pct is the source dataset's capacity-based SOH, not conventional
  capacity retention. KIT defines 100% at nominal capacity and 0% at its minimum
  capacity threshold (40% of C_nom in regular operation, 50% in CUs); it can be
  negative. Do not label this field simply "SOH" without preserving the definition.
- cap_aged_est_ah is retained for audit, but is excluded from model features.
- delta_q/delta_e and total charge/energy throughput are not exported as model
  features in this first adapter to avoid target-proxy leakage.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import tarfile
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TextIO

DATASET_DOI = "10.35097/1969"
DATASET_URL = "https://radar.kit.edu/radar/en/dataset/CoNQplSNoVeXExyV"
DATASET_LICENSE = "CC BY 4.0"
OUTER_MEMBER_EOCV = "10.35097-1969/data/dataset/cell_eocv2.zip"
OUTER_MEMBER_CONFIG = "10.35097-1969/data/dataset/cfg.zip"
OUTER_MEMBER_EIS = "10.35097-1969/data/dataset/cell_eisv2.zip"
OUTER_MEMBER_PULSE = "10.35097-1969/data/dataset/cell_plsv2.zip"

FILENAME_RE = re.compile(
    r"^cell_eocv2_P(?P<parameter_id>\d+)_(?P<parameter_number>\d+)_"
    r"S(?P<slave_id>\d+)_C(?P<channel_id>\d+)\.csv$",
    re.IGNORECASE,
)

REQUIRED_EOCV_COLUMNS = {
    "timestamp_s",
    "cyc_condition",
    "cyc_charged",
    "age_temp",
    "age_soc",
    "age_chg_rate",
    "age_dischg_rate",
    "age_profile",
    "cap_aged_est_Ah",
    "soh_cap",
    "cyc_duration_s",
    "num_cycles_op",
    "num_cycles_checkup",
    "ocv_est_start_V",
    "ocv_est_end_V",
    "t_start_degC",
    "t_end_degC",
    "v_max_target_V",
    "v_min_target_V",
    "i_chg_max_A",
    "i_dischg_min_A",
}

# These are deliberately not label-derived capacity/impedance variables.
MODEL_FEATURES = (
    "elapsed_days",
    "num_cycles_op",
    "num_cycles_checkup",
    "cyc_condition",
    "cyc_charged",
    "age_temp",
    "age_soc",
    "age_chg_rate",
    "age_dischg_rate",
    "age_profile",
    "v_max_target_v",
    "v_min_target_v",
    "i_chg_max_a",
    "i_dischg_min_a",
    "cyc_duration_s",
    "ocv_est_start_v",
    "ocv_est_end_v",
    "t_start_deg_c",
    "t_end_deg_c",
)

OUTPUT_COLUMNS = (
    "cell_id",
    "chemistry",
    "parameter_id",
    "parameter_number",
    "slave_id",
    "channel_id",
    "timestamp_s",
    "elapsed_days",
    "cyc_condition",
    "cyc_charged",
    "age_temp",
    "age_soc",
    "age_chg_rate",
    "age_dischg_rate",
    "age_profile",
    "v_max_target_v",
    "v_min_target_v",
    "i_chg_max_a",
    "i_dischg_min_a",
    "cyc_duration_s",
    "num_cycles_op",
    "num_cycles_checkup",
    "ocv_est_start_v",
    "ocv_est_end_v",
    "t_start_deg_c",
    "t_end_deg_c",
    "cap_aged_est_ah",
    "kit_soh_cap_pct",
)

CONDITION_LABELS = {0: "other", 1: "regular_operation", 2: "checkup"}


def _finite_number(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "na", "n/a", "none", "null"}:
        return None
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _get_member_bytes(outer: tarfile.TarFile, name: str) -> bytes:
    member = outer.extractfile(name)
    if member is None:
        raise FileNotFoundError(f"Required member not found in KIT archive: {name}")
    return member.read()


def _parse_identity(filename: str) -> dict[str, Any]:
    match = FILENAME_RE.match(Path(filename).name)
    if not match:
        raise ValueError(f"Unexpected KIT EOCV filename format: {filename}")
    result = {key: int(value) for key, value in match.groupdict().items()}
    result["cell_id"] = f"S{result['slave_id']:02d}_C{result['channel_id']:02d}"
    return result


def _iter_csv_rows(zf: zipfile.ZipFile, member_name: str):
    with zf.open(member_name, "r") as binary:
        text = io.TextIOWrapper(binary, encoding="utf-8-sig", newline="")
        reader = csv.DictReader(text, delimiter=";")
        headers = set(reader.fieldnames or [])
        missing = sorted(REQUIRED_EOCV_COLUMNS - headers)
        if missing:
            raise ValueError(
                f"{member_name} is missing expected EOCV columns: {', '.join(missing)}"
            )
        for row_number, row in enumerate(reader, start=2):
            yield row_number, row


def inspect_archive(archive_path: str | Path) -> dict[str, Any]:
    """Inspect EOCV file and target coverage without writing or extracting files."""
    path = Path(archive_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)

    file_count = 0
    row_count = 0
    valid_target_rows = 0
    invalid_capacity_rows = 0
    valid_by_condition: Counter[str] = Counter()
    cells: set[str] = set()
    valid_cells: set[str] = set()
    per_cell: Counter[str] = Counter()
    condition_counts: Counter[str] = Counter()
    config_member_count = 0
    nested_sizes: dict[str, int] = {}

    with tarfile.open(path, mode="r:*") as outer:
        for member_name in (OUTER_MEMBER_EOCV, OUTER_MEMBER_CONFIG, OUTER_MEMBER_EIS, OUTER_MEMBER_PULSE):
            try:
                nested_sizes[Path(member_name).name] = outer.getmember(member_name).size
            except KeyError:
                nested_sizes[Path(member_name).name] = -1

        eocv_bytes = _get_member_bytes(outer, OUTER_MEMBER_EOCV)
        config_bytes = _get_member_bytes(outer, OUTER_MEMBER_CONFIG)

    with zipfile.ZipFile(io.BytesIO(config_bytes)) as config_zip:
        config_member_count = sum(1 for n in config_zip.namelist() if n.lower().endswith(".csv"))

    with zipfile.ZipFile(io.BytesIO(eocv_bytes)) as eocv_zip:
        csv_names = [name for name in eocv_zip.namelist() if name.lower().endswith(".csv")]
        for member_name in csv_names:
            identity = _parse_identity(member_name)
            file_count += 1
            cells.add(identity["cell_id"])
            for _, row in _iter_csv_rows(eocv_zip, member_name):
                row_count += 1
                cond = _finite_number(row.get("cyc_condition"))
                cond_key = str(int(cond)) if cond is not None and cond.is_integer() else "unknown"
                condition_counts[cond_key] += 1
                cap = _finite_number(row.get("cap_aged_est_Ah"))
                soh = _finite_number(row.get("soh_cap"))
                if cap is None or cap <= 0 or soh is None:
                    if soh is not None and (cap is None or cap <= 0):
                        invalid_capacity_rows += 1
                    continue
                valid_target_rows += 1
                valid_by_condition[cond_key] += 1
                valid_cells.add(identity["cell_id"])
                per_cell[identity["cell_id"]] += 1

    return {
        "dataset": "KIT NMC/C-SiO comprehensive battery aging dataset, result data v2",
        "doi": DATASET_DOI,
        "source_url": DATASET_URL,
        "license": DATASET_LICENSE,
        "archive": path.name,
        "archive_size_bytes": path.stat().st_size,
        "archive_sha256": digest.hexdigest(),
        "eocv_csv_files": file_count,
        "config_csv_files": config_member_count,
        "eocv_rows": row_count,
        "distinct_cell_ids_from_filenames": len(cells),
        "distinct_cells_with_valid_capacity_and_soh_target": len(valid_cells),
        "valid_capacity_and_soh_rows": valid_target_rows,
        "rows_with_finite_soh_but_missing_or_nonpositive_capacity": invalid_capacity_rows,
        "rows_by_cyc_condition": dict(condition_counts),
        "valid_target_rows_by_cyc_condition": dict(valid_by_condition),
        "valid_rows_by_cell_min": min(per_cell.values()) if per_cell else 0,
        "valid_rows_by_cell_max": max(per_cell.values()) if per_cell else 0,
        "nested_archive_sizes_bytes": nested_sizes,
        "cyc_condition_labels": {str(k): v for k, v in CONDITION_LABELS.items()},
        "target_semantics": (
            "KIT soh_cap: 100% at nominal capacity and 0% at the minimum capacity threshold; "
            "minimum is 40% of nominal capacity in regular operation and 50% in check-ups. "
            "Values can be negative. It is not conventional capacity retention."
        ),
        "model_feature_policy": list(MODEL_FEATURES),
        "excluded_from_model_features": [
            "cap_aged_est_ah", "kit_soh_cap_pct", "delta_q_Ah", "delta_q_chg_Ah",
            "delta_q_dischg_Ah", "delta_e_Wh", "delta_e_chg_Wh", "delta_e_dischg_Wh",
            "total_q_*", "total_e_*", "soh_imp", "EIS-derived health fields"
        ],
        "inspected_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def export_observations(
    archive_path: str | Path,
    output_dir: str | Path,
    *,
    condition: int | None = None,
) -> tuple[Path, Path, dict[str, Any]]:
    """Export valid EOCV capacity/SOH records to a compact source-specific CSV.

    Does not extract nested ZIPs to disk. Records are kept only when both the
    source capacity estimate is positive and source soh_cap is finite. Negative
    soh_cap values are retained because KIT explicitly documents that they can
    occur under its threshold-based definition.
    """
    path = Path(archive_path).expanduser().resolve()
    out_dir = Path(output_dir).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    excluded: Counter[str] = Counter()
    file_count = 0
    total_rows = 0
    cells: set[str] = set()
    valid_cells: set[str] = set()
    first_timestamp_by_cell: dict[str, float] = {}
    pending_by_cell: dict[str, list[dict[str, Any]]] = defaultdict(list)

    with tarfile.open(path, mode="r:*") as outer:
        eocv_bytes = _get_member_bytes(outer, OUTER_MEMBER_EOCV)

    with zipfile.ZipFile(io.BytesIO(eocv_bytes)) as eocv_zip:
        csv_names = [name for name in eocv_zip.namelist() if name.lower().endswith(".csv")]
        for member_name in csv_names:
            identity = _parse_identity(member_name)
            cell_id = identity["cell_id"]
            cells.add(cell_id)
            file_count += 1
            for row_number, raw in _iter_csv_rows(eocv_zip, member_name):
                total_rows += 1
                timestamp = _finite_number(raw.get("timestamp_s"))
                if timestamp is not None:
                    current_min = first_timestamp_by_cell.get(cell_id)
                    first_timestamp_by_cell[cell_id] = timestamp if current_min is None else min(current_min, timestamp)

                cap = _finite_number(raw.get("cap_aged_est_Ah"))
                soh = _finite_number(raw.get("soh_cap"))
                if cap is None or cap <= 0:
                    excluded["missing_or_nonpositive_cap_aged_est_Ah"] += 1
                    continue
                if soh is None:
                    excluded["missing_soh_cap"] += 1
                    continue
                cyc_condition = _finite_number(raw.get("cyc_condition"))
                if condition is not None and (cyc_condition is None or int(cyc_condition) != condition):
                    excluded["filtered_by_cyc_condition"] += 1
                    continue

                valid_cells.add(cell_id)
                # Keep source SOH semantics explicit; no conversion to conventional retention.
                item: dict[str, Any] = {
                    "cell_id": cell_id,
                    "chemistry": "NMC",
                    "parameter_id": identity["parameter_id"],
                    "parameter_number": identity["parameter_number"],
                    "slave_id": identity["slave_id"],
                    "channel_id": identity["channel_id"],
                    "timestamp_s": timestamp,
                    "cyc_condition": cyc_condition,
                    "cyc_charged": _finite_number(raw.get("cyc_charged")),
                    "age_temp": _finite_number(raw.get("age_temp")),
                    "age_soc": _finite_number(raw.get("age_soc")),
                    "age_chg_rate": _finite_number(raw.get("age_chg_rate")),
                    "age_dischg_rate": _finite_number(raw.get("age_dischg_rate")),
                    "age_profile": _finite_number(raw.get("age_profile")),
                    "v_max_target_v": _finite_number(raw.get("v_max_target_V")),
                    "v_min_target_v": _finite_number(raw.get("v_min_target_V")),
                    "i_chg_max_a": _finite_number(raw.get("i_chg_max_A")),
                    "i_dischg_min_a": _finite_number(raw.get("i_dischg_min_A")),
                    "cyc_duration_s": _finite_number(raw.get("cyc_duration_s")),
                    "num_cycles_op": _finite_number(raw.get("num_cycles_op")),
                    "num_cycles_checkup": _finite_number(raw.get("num_cycles_checkup")),
                    "ocv_est_start_v": _finite_number(raw.get("ocv_est_start_V")),
                    "ocv_est_end_v": _finite_number(raw.get("ocv_est_end_V")),
                    "t_start_deg_c": _finite_number(raw.get("t_start_degC")),
                    "t_end_deg_c": _finite_number(raw.get("t_end_degC")),
                    "cap_aged_est_ah": cap,
                    "kit_soh_cap_pct": soh,
                }
                item["elapsed_days"] = None  # filled after earliest timestamp is known
                pending_by_cell[cell_id].append(item)

    for cell_id, cell_rows in pending_by_cell.items():
        first_ts = first_timestamp_by_cell.get(cell_id)
        for item in cell_rows:
            timestamp = item["timestamp_s"]
            item["elapsed_days"] = (
                (timestamp - first_ts) / 86400.0
                if timestamp is not None and first_ts is not None
                else None
            )
            rows.append(item)

    if not rows:
        raise ValueError(
            "No EOCV rows with finite soh_cap and positive cap_aged_est_Ah matched the selected condition."
        )

    rows.sort(key=lambda r: (r["cell_id"], r["timestamp_s"] or 0.0))
    csv_path = out_dir / "kit_nmc_eocv_observations.csv"
    manifest_path = out_dir / "kit_nmc_eocv_manifest.json"

    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    audit = inspect_archive(path)
    audit.update({
        "exported_csv": csv_path.name,
        "exported_rows": len(rows),
        "exported_cells": len({row["cell_id"] for row in rows}),
        "condition_filter": condition,
        "exported_rows_by_cyc_condition": dict(Counter(
            str(int(row["cyc_condition"])) if row["cyc_condition"] is not None else "unknown"
            for row in rows
        )),
        "excluded_rows_during_export": dict(excluded),
        "target_column": "kit_soh_cap_pct",
        "target_definition": (
            "Dataset-native KIT soh_cap, preserving KIT threshold convention; not conventional capacity retention."
        ),
        "feature_columns": list(MODEL_FEATURES),
        "capacity_and_target_columns_excluded_from_features": [
            "cap_aged_est_ah", "kit_soh_cap_pct"
        ],
    })
    manifest_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return csv_path, manifest_path, audit


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect and export compact EOCV observations from the KIT NMC/C-SiO result archive."
    )
    parser.add_argument("--archive", required=True, help="Path to the outer KIT result-data TAR archive (it may have a .zip suffix).")
    parser.add_argument("--output-dir", default="datasets/processed/KIT_NMC_CSiO", help="Output directory for compact CSV and JSON manifest.")
    parser.add_argument("--condition", type=int, choices=(0, 1, 2), help="Optional KIT cyc_condition filter: 0=other, 1=regular operation, 2=checkup. Default exports all valid labels.")
    parser.add_argument("--inspect-only", action="store_true", help="Print archive coverage summary and do not export CSV.")
    args = parser.parse_args()

    audit = inspect_archive(args.archive)
    if args.inspect_only:
        print(json.dumps(audit, indent=2))
        return 0

    csv_path, manifest_path, final_audit = export_observations(
        args.archive, args.output_dir, condition=args.condition
    )
    print("KIT NMC/C-SiO EOCV export completed")
    print(f"CSV: {csv_path}")
    print(f"Manifest: {manifest_path}")
    print(f"Valid exported rows: {final_audit['exported_rows']}")
    print(f"Distinct cells: {final_audit['exported_cells']}")
    print(f"Target: {final_audit['target_column']} (KIT-native definition)")
    print("No original archive was modified or extracted to disk.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
