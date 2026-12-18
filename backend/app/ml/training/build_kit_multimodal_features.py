"""Build past-only EIS/pulse features aligned to KIT EOCV observations.

Reads nested CSVs directly from the KIT outer TAR; never extracts raw archives.
Only measured impedance/resistance and pulse-response fields are used. The
KIT soh_imp field is deliberately excluded because it is itself a health label.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import tarfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.ml.training.kit_nmc_adapter import MODEL_FEATURES

EIS_MEMBER = "10.35097-1969/data/dataset/cell_eisv2.zip"
PULSE_MEMBER = "10.35097-1969/data/dataset/cell_plsv2.zip"
EIS_FEATURES = [
    "eis_z_ref_init_mohm",
    "eis_z_ref_now_mohm",
    "eis_temp_c",
    "eis_soc_nom",
    "eis_z_amp_high_freq_mohm",
    "eis_z_amp_low_freq_mohm",
    "eis_z_re_comp_mean_mohm",
    "eis_z_im_comp_mean_mohm",
]
PULSE_FEATURES = [
    "pulse_r_ref_10ms_mohm",
    "pulse_r_ref_1s_mohm",
    "pulse_temp_c",
    "pulse_voltage_span_v",
    "pulse_current_span_a",
    "pulse_mean_voltage_v",
    "pulse_mean_current_a",
]
FORBIDDEN = {
    "cap_aged_est_ah", "kit_soh_cap_pct", "soh_cap", "soh_imp",
    "delta_q_ah", "delta_q_chg_ah", "delta_q_dischg_ah",
    "delta_e_wh", "delta_e_chg_wh", "delta_e_dischg_wh",
}


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _cell_id_from_filename(name: str) -> str | None:
    match = re.search(r"_(S\d+_C\d+)\.csv$", name, flags=re.IGNORECASE)
    return match.group(1).upper() if match else None


def _read_nested_csvs(outer: tarfile.TarFile, member_name: str, prefix: str) -> list[tuple[str, pd.DataFrame]]:
    member = outer.extractfile(member_name)
    if member is None:
        raise ValueError(f"Missing nested archive member: {member_name}")
    raw = member.read()
    result: list[tuple[str, pd.DataFrame]] = []
    with zipfile.ZipFile(io.BytesIO(raw)) as nested:
        for info in nested.infolist():
            if info.is_dir() or not info.filename.lower().endswith(".csv"):
                continue
            cell_id = _cell_id_from_filename(Path(info.filename).name)
            if not cell_id:
                continue
            with nested.open(info) as handle:
                frame = pd.read_csv(handle, sep=";", low_memory=False)
            if not frame.empty:
                result.append((cell_id, frame))
    return result


def aggregate_eis(frame: pd.DataFrame, cell_id: str) -> pd.DataFrame:
    required = {
        "timestamp_s", "sd_block_id", "valid", "z_ref_init_mOhm",
        "z_ref_now_mOhm", "t_avg_degC", "soc_nom", "freq_Hz",
        "z_amp_mOhm", "z_re_comp_mOhm", "z_im_comp_mOhm",
    }
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError("EIS file missing columns: " + ", ".join(missing))
    data = frame.copy()
    for col in required:
        data[col] = pd.to_numeric(data[col], errors="coerce")
    data = data.loc[data["valid"].eq(1) & data["timestamp_s"].notna()].copy()
    if data.empty:
        return pd.DataFrame(columns=["cell_id", "eis_timestamp_s", *EIS_FEATURES])
    keys = ["timestamp_s", "sd_block_id"]
    base = data.groupby(keys, observed=True).agg(
        eis_z_ref_init_mohm=("z_ref_init_mOhm", "median"),
        eis_z_ref_now_mohm=("z_ref_now_mOhm", "median"),
        eis_temp_c=("t_avg_degC", "median"),
        eis_soc_nom=("soc_nom", "median"),
        eis_z_re_comp_mean_mohm=("z_re_comp_mOhm", "mean"),
        eis_z_im_comp_mean_mohm=("z_im_comp_mOhm", "mean"),
    ).reset_index()
    high = (data.loc[data["freq_Hz"].ge(1000)]
            .groupby(keys, observed=True)["z_amp_mOhm"].median()
            .rename("eis_z_amp_high_freq_mohm").reset_index())
    low = (data.loc[data["freq_Hz"].le(10)]
           .groupby(keys, observed=True)["z_amp_mOhm"].median()
           .rename("eis_z_amp_low_freq_mohm").reset_index())
    base = base.merge(high, on=keys, how="left").merge(low, on=keys, how="left")
    base = base.rename(columns={"timestamp_s": "eis_timestamp_s"})
    base["cell_id"] = cell_id
    return base[["cell_id", "eis_timestamp_s", *EIS_FEATURES]]


def aggregate_pulse(frame: pd.DataFrame, cell_id: str) -> pd.DataFrame:
    required = {
        "timestamp_s", "sd_block_id", "t_avg_degC", "r_ref_10ms_mOhm",
        "r_ref_1s_mOhm", "v_raw_V", "i_raw_A",
    }
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError("Pulse file missing columns: " + ", ".join(missing))
    data = frame.copy()
    for col in required:
        data[col] = pd.to_numeric(data[col], errors="coerce")
    data = data.loc[data["timestamp_s"].notna()].copy()
    if data.empty:
        return pd.DataFrame(columns=["cell_id", "pulse_timestamp_s", *PULSE_FEATURES])
    # Pulse samples within one SD block have slightly different timestamps;
    # aggregate by the block identifier, retaining the first timestamp.
    keys = ["sd_block_id"]
    result = data.groupby(keys, observed=True).agg(
        timestamp_s=("timestamp_s", "min"),
        pulse_r_ref_10ms_mohm=("r_ref_10ms_mOhm", "median"),
        pulse_r_ref_1s_mohm=("r_ref_1s_mOhm", "median"),
        pulse_temp_c=("t_avg_degC", "median"),
        pulse_voltage_min_v=("v_raw_V", "min"),
        pulse_voltage_max_v=("v_raw_V", "max"),
        pulse_current_min_a=("i_raw_A", "min"),
        pulse_current_max_a=("i_raw_A", "max"),
        pulse_mean_voltage_v=("v_raw_V", "mean"),
        pulse_mean_current_a=("i_raw_A", "mean"),
    ).reset_index()
    result["pulse_voltage_span_v"] = result["pulse_voltage_max_v"] - result["pulse_voltage_min_v"]
    result["pulse_current_span_a"] = result["pulse_current_max_a"] - result["pulse_current_min_a"]
    result = result.rename(columns={"timestamp_s": "pulse_timestamp_s"})
    result["cell_id"] = cell_id
    return result[["cell_id", "pulse_timestamp_s", *PULSE_FEATURES]]


def _attach_past_features(base: pd.DataFrame, modality: pd.DataFrame, *, timestamp_col: str,
                          features: list[str], prefix: str, max_age_days: float) -> pd.DataFrame:
    timestamp = f"{prefix}_timestamp_s"
    age_col = f"{prefix}_age_days"
    if modality.empty:
        result = base.copy()
        for col in features:
            result[col] = np.nan
        result[age_col] = np.nan
        return result
    right = modality[["cell_id", timestamp, *features]].copy()
    right["cell_id"] = right["cell_id"].astype(str)
    right[timestamp] = pd.to_numeric(right[timestamp], errors="coerce")
    left = base.copy()
    left["cell_id"] = left["cell_id"].astype(str)
    left[timestamp_col] = pd.to_numeric(left[timestamp_col], errors="coerce").astype("float64")
    right[timestamp] = pd.to_numeric(right[timestamp], errors="coerce").astype("float64")
    left = left.sort_values(timestamp_col, kind="mergesort")
    right = right.dropna(subset=[timestamp]).sort_values(timestamp, kind="mergesort")
    merged = pd.merge_asof(
        left, right,
        left_on=timestamp_col, right_on=timestamp,
        by="cell_id", direction="backward",
        tolerance=max_age_days * 86400.0,
        allow_exact_matches=True,
    )
    merged[age_col] = (merged[timestamp_col] - merged[timestamp]) / 86400.0
    return merged.drop(columns=[timestamp])


def build_multimodal_dataset(archive_path: str | Path, input_csv: str | Path,
                             output_csv: str | Path, *, max_age_days: float = 30.0) -> dict[str, Any]:
    archive = Path(archive_path).expanduser().resolve()
    source_csv = Path(input_csv).expanduser().resolve()
    target_csv = Path(output_csv).expanduser().resolve()
    if max_age_days <= 0:
        raise ValueError("max_age_days must be positive.")
    if not archive.is_file() or not source_csv.is_file():
        raise FileNotFoundError("Both the KIT archive and processed EOCV CSV must exist.")
    base = pd.read_csv(source_csv, low_memory=False)
    required = {"cell_id", "timestamp_s", "kit_soh_cap_pct", *MODEL_FEATURES}
    missing = sorted(required - set(base.columns))
    if missing:
        raise ValueError("Processed EOCV CSV missing required columns: " + ", ".join(missing))
    if FORBIDDEN.intersection(MODEL_FEATURES):
        raise RuntimeError("The EOCV model feature list contains a forbidden target proxy.")

    eis_parts: list[pd.DataFrame] = []
    pulse_parts: list[pd.DataFrame] = []
    with tarfile.open(archive, "r:*") as outer:
        for cell_id, frame in _read_nested_csvs(outer, EIS_MEMBER, "eis"):
            part = aggregate_eis(frame, cell_id)
            if not part.empty:
                eis_parts.append(part)
        for cell_id, frame in _read_nested_csvs(outer, PULSE_MEMBER, "pulse"):
            part = aggregate_pulse(frame, cell_id)
            if not part.empty:
                pulse_parts.append(part)

    eis = pd.concat(eis_parts, ignore_index=True) if eis_parts else pd.DataFrame(columns=["cell_id", "eis_timestamp_s", *EIS_FEATURES])
    pulse = pd.concat(pulse_parts, ignore_index=True) if pulse_parts else pd.DataFrame(columns=["cell_id", "pulse_timestamp_s", *PULSE_FEATURES])
    base["cell_id"] = base["cell_id"].astype(str)
    base["timestamp_s"] = pd.to_numeric(base["timestamp_s"], errors="coerce")
    merged = _attach_past_features(base, eis, timestamp_col="timestamp_s", features=EIS_FEATURES,
                                   prefix="eis", max_age_days=max_age_days)
    merged = _attach_past_features(merged, pulse, timestamp_col="timestamp_s", features=PULSE_FEATURES,
                                   prefix="pulse", max_age_days=max_age_days)
    eis_present = merged[EIS_FEATURES].notna().any(axis=1)
    pulse_present = merged[PULSE_FEATURES].notna().any(axis=1)
    merged = merged.loc[eis_present | pulse_present].copy()
    if merged["cell_id"].nunique() < 5 or len(merged) < 100:
        raise ValueError("Insufficient EOCV rows with past-only EIS/pulse matches for multimodal training.")

    # Store a compact numeric dataset. EOCV target proxies stay in the CSV for
    # labels/audit but the trainer uses an explicit allow-list that excludes them.
    target_csv.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(target_csv, index=False, float_format="%.8g")
    archive_sha = _sha256_file(archive)
    source_sha = _sha256_file(source_csv)
    modality_coverage = {
        "eis_matched_rows": int(eis_present.sum()),
        "pulse_matched_rows": int(pulse_present.sum()),
        "rows_with_any_modality": int(len(merged)),
        "cells_with_any_modality": int(merged["cell_id"].nunique()),
        "eis_feature_columns": EIS_FEATURES,
        "pulse_feature_columns": PULSE_FEATURES,
        "max_feature_age_days": max_age_days,
        "alignment_policy": "past-only as-of join by physical cell; future EIS/pulse records are never joined",
    }
    manifest = {
        "dataset": "KIT NMC/C-SiO comprehensive battery aging dataset, result data v2",
        "doi": "10.35097/1969",
        "license": "CC BY 4.0",
        "archive_sha256": archive_sha,
        "source_eocv_csv_sha256": source_sha,
        "output_csv": str(target_csv),
        "output_rows": int(len(merged)),
        "output_cells": int(merged["cell_id"].nunique()),
        "target_column": "kit_soh_cap_pct",
        "target_semantics": "KIT-native capacity SOH; not conventional capacity retention",
        "excluded_health_proxy_fields": sorted(FORBIDDEN),
        "modality_coverage": modality_coverage,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    manifest_path = target_csv.with_suffix(".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Build past-only KIT EOCV+EIS+pulse features without extracting the raw TAR.")
    parser.add_argument("--archive", required=True)
    parser.add_argument("--input", required=True, help="Processed regular-operation EOCV observations CSV")
    parser.add_argument("--output", default="datasets/processed/KIT_NMC_CSiO/multimodal/kit_nmc_multimodal_observations.csv")
    parser.add_argument("--max-age-days", type=float, default=30.0)
    args = parser.parse_args()
    result = build_multimodal_dataset(args.archive, args.input, args.output, max_age_days=args.max_age_days)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
