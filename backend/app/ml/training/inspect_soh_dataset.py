"""Inspect a normalized VoltSense cycle-summary CSV without training a model."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from app.ml.training.dataset_contract import FEATURES, load_cycle_summary_csv


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Path to normalized cycle-summary CSV")
    parser.add_argument("--chemistry", help="Optional chemistry filter, e.g. NMC or LFP")
    args = parser.parse_args()

    rows, chemistry = load_cycle_summary_csv(args.input, args.chemistry)
    cells = {row["cell_id"] for row in rows}
    cycles = Counter(row["cell_id"] for row in rows)

    print("VoltSense normalized dataset inspection")
    print(f"File: {Path(args.input).resolve()}")
    print(f"Chemistry: {chemistry}")
    print(f"Rows (cell-cycle samples): {len(rows)}")
    print(f"Distinct cells: {len(cells)}")
    print(f"Cycle count range per cell: {min(cycles.values())} - {max(cycles.values())}")
    print("Feature completeness:")
    for feature in FEATURES:
        present = sum(row["features"][feature] is not None for row in rows)
        print(f"  {feature}: {present}/{len(rows)} ({present / len(rows):.1%})")
    print("SOH target: discharge_capacity_ah / nominal_capacity_ah * 100")
    print("No model was trained and no source file was modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
