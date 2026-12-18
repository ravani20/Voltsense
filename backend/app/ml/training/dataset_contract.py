"""Validation and deterministic cell-wise splitting for normalized battery data.

The input is one row per cell per cycle. Raw source files must be normalized by a
source-specific adapter before they are used here; this module never guesses units.
"""

from __future__ import annotations

import csv
import math
import random
from pathlib import Path
from typing import Any

ALLOWED_CHEMISTRIES = {
    "NMC", "LFP", "NCA", "LCO", "LMO", "LEAD_ACID", "SODIUM_ION"
}

REQUIRED_COLUMNS = (
    "cell_id",
    "chemistry",
    "cycle_index",
    "nominal_capacity_ah",
    "discharge_capacity_ah",
    "avg_voltage_v",
    "avg_current_a",
    "avg_temperature_c",
    "max_temperature_c",
    "internal_resistance_mohm",
)

# Capacity columns are used to derive the label and are deliberately excluded
# from FEATURES to avoid direct target leakage.
FEATURES = (
    "cycle_index",
    "avg_voltage_v",
    "avg_current_a",
    "avg_temperature_c",
    "max_temperature_c",
    "internal_resistance_mohm",
)
TARGET_NAME = "soh_percent"


def normalize_chemistry(value: str) -> str:
    normalized = value.strip().upper().replace("-", "_").replace(" ", "_")
    aliases = {
        "LEADACID": "LEAD_ACID",
        "SODIUMION": "SODIUM_ION",
    }
    normalized = aliases.get(normalized, normalized)
    if normalized not in ALLOWED_CHEMISTRIES:
        raise ValueError(
            f"Unsupported chemistry '{value}'. Allowed values: "
            + ", ".join(sorted(ALLOWED_CHEMISTRIES))
        )
    return normalized


def _number(value: str | None, field: str, line_number: int, *, optional: bool = False) -> float | None:
    if value is None or value.strip() == "":
        if optional:
            return None
        raise ValueError(f"Line {line_number}: '{field}' is required.")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Line {line_number}: '{field}' must be numeric.") from exc
    if not math.isfinite(result):
        raise ValueError(f"Line {line_number}: '{field}' must be finite.")
    return result


def load_cycle_summary_csv(
    csv_path: str | Path,
    chemistry: str | None = None,
    *,
    max_rows: int = 250_000,
) -> tuple[list[dict[str, Any]], str]:
    """Load validated one-row-per-cell-cycle CSV and derive capacity-based SOH.

    Units must already be normalized: capacity in Ah, voltage in V, current in A,
    temperature in degrees C, and internal resistance in milliohms.
    """
    path = Path(csv_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Dataset file not found: {path}")

    selected_chemistry = normalize_chemistry(chemistry) if chemistry else None
    rows: list[dict[str, Any]] = []
    seen_cycles: set[tuple[str, float]] = set()
    observed_chemistries: set[str] = set()

    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        headers = set(reader.fieldnames or [])
        missing = [column for column in REQUIRED_COLUMNS if column not in headers]
        if missing:
            raise ValueError(
                "Dataset is missing required columns: " + ", ".join(missing)
            )

        for line_number, raw in enumerate(reader, start=2):
            if len(rows) >= max_rows:
                raise ValueError(
                    f"Dataset exceeds max_rows={max_rows}. Increase the explicit limit "
                    "only after checking available RAM."
                )

            cell_id = (raw.get("cell_id") or "").strip()
            if not cell_id:
                raise ValueError(f"Line {line_number}: 'cell_id' cannot be empty.")

            row_chemistry = normalize_chemistry(raw.get("chemistry") or "")
            observed_chemistries.add(row_chemistry)
            if selected_chemistry and row_chemistry != selected_chemistry:
                continue

            cycle_index = _number(raw.get("cycle_index"), "cycle_index", line_number)
            nominal_capacity = _number(
                raw.get("nominal_capacity_ah"), "nominal_capacity_ah", line_number
            )
            discharge_capacity = _number(
                raw.get("discharge_capacity_ah"), "discharge_capacity_ah", line_number
            )
            if cycle_index is None or cycle_index <= 0:
                raise ValueError(f"Line {line_number}: cycle_index must be greater than zero.")
            if nominal_capacity is None or nominal_capacity <= 0:
                raise ValueError(f"Line {line_number}: nominal_capacity_ah must be greater than zero.")
            if discharge_capacity is None or discharge_capacity <= 0:
                raise ValueError(f"Line {line_number}: discharge_capacity_ah must be greater than zero.")
            if discharge_capacity > nominal_capacity * 1.5:
                raise ValueError(
                    f"Line {line_number}: discharge capacity is over 150% of nominal capacity. "
                    "Check capacity units and the source mapping."
                )

            cycle_key = (cell_id, cycle_index)
            if cycle_key in seen_cycles:
                raise ValueError(
                    f"Line {line_number}: duplicate cell_id/cycle_index pair {cycle_key}."
                )
            seen_cycles.add(cycle_key)

            features: dict[str, float | None] = {
                "cycle_index": cycle_index,
                "avg_voltage_v": _number(raw.get("avg_voltage_v"), "avg_voltage_v", line_number, optional=True),
                "avg_current_a": _number(raw.get("avg_current_a"), "avg_current_a", line_number, optional=True),
                "avg_temperature_c": _number(raw.get("avg_temperature_c"), "avg_temperature_c", line_number, optional=True),
                "max_temperature_c": _number(raw.get("max_temperature_c"), "max_temperature_c", line_number, optional=True),
                "internal_resistance_mohm": _number(raw.get("internal_resistance_mohm"), "internal_resistance_mohm", line_number, optional=True),
            }

            soh = (discharge_capacity / nominal_capacity) * 100.0
            if not 0 < soh <= 150:
                raise ValueError(f"Line {line_number}: derived SOH is outside the accepted 0-150% range.")

            rows.append({
                "cell_id": cell_id,
                "chemistry": row_chemistry,
                "cycle_index": cycle_index,
                "features": features,
                "target": soh,
            })

    if not rows:
        raise ValueError("No usable rows were found for the requested chemistry.")

    if selected_chemistry is None:
        if len(observed_chemistries) != 1:
            raise ValueError(
                "The CSV contains multiple chemistries. Specify --chemistry to train "
                "a separate model for one chemistry at a time."
            )
        selected_chemistry = next(iter(observed_chemistries))

    return rows, selected_chemistry


def split_rows_by_cell(
    rows: list[dict[str, Any]],
    random_state: int = 42,
) -> dict[str, list[dict[str, Any]]]:
    """Split whole cells into train/validation/test, preventing cell leakage."""
    cell_ids = sorted({row["cell_id"] for row in rows})
    if len(cell_ids) < 5:
        raise ValueError(
            "At least 5 distinct cell_id groups are required for a train/validation/test "
            "split. Do not randomly split individual cycles from the same cell."
        )

    rng = random.Random(random_state)
    rng.shuffle(cell_ids)

    test_count = max(1, round(len(cell_ids) * 0.15))
    validation_count = max(1, round(len(cell_ids) * 0.15))
    train_count = len(cell_ids) - test_count - validation_count
    if train_count < 3:
        raise ValueError("Not enough distinct cells remain for training after holdout splitting.")

    test_ids = set(cell_ids[:test_count])
    validation_ids = set(cell_ids[test_count:test_count + validation_count])
    train_ids = set(cell_ids[test_count + validation_count:])

    splits = {
        "train": [row for row in rows if row["cell_id"] in train_ids],
        "validation": [row for row in rows if row["cell_id"] in validation_ids],
        "test": [row for row in rows if row["cell_id"] in test_ids],
    }

    # Defensive assertion: no cell may leak across splits.
    groups = {name: {row["cell_id"] for row in split} for name, split in splits.items()}
    if groups["train"] & groups["validation"] or groups["train"] & groups["test"] or groups["validation"] & groups["test"]:
        raise RuntimeError("Cell leakage detected between dataset splits.")

    return splits
