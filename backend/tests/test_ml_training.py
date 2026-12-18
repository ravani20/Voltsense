import csv
import tempfile
import unittest
from pathlib import Path

from app.ml.training.dataset_contract import load_cycle_summary_csv, split_rows_by_cell


class DatasetContractTests(unittest.TestCase):

    def _write_dataset(self, root: Path) -> Path:
        path = root / "cycle_summary.csv"
        fields = [
            "cell_id", "chemistry", "cycle_index", "nominal_capacity_ah",
            "discharge_capacity_ah", "avg_voltage_v", "avg_current_a",
            "avg_temperature_c", "max_temperature_c", "internal_resistance_mohm",
        ]
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            # Synthetic values exist only in this isolated unit test fixture.
            for cell in range(1, 7):
                for cycle in range(1, 5):
                    nominal = 2.0
                    discharge = 1.98 - (cycle * 0.01) - (cell * 0.001)
                    writer.writerow({
                        "cell_id": f"TEST-CELL-{cell}",
                        "chemistry": "NMC",
                        "cycle_index": cycle,
                        "nominal_capacity_ah": nominal,
                        "discharge_capacity_ah": discharge,
                        "avg_voltage_v": 3.7,
                        "avg_current_a": -1.0,
                        "avg_temperature_c": 25.0 + cell,
                        "max_temperature_c": 30.0 + cell,
                        "internal_resistance_mohm": 45.0 + cycle,
                    })
        return path

    def test_capacity_ratio_target_is_derived_and_chemistry_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = self._write_dataset(Path(temp))
            rows, chemistry = load_cycle_summary_csv(path)
            self.assertEqual(chemistry, "NMC")
            self.assertAlmostEqual(rows[0]["target"], (1.98 - 0.01 - 0.001) / 2.0 * 100)

    def test_cell_groups_do_not_leak_between_splits(self):
        with tempfile.TemporaryDirectory() as temp:
            path = self._write_dataset(Path(temp))
            rows, _ = load_cycle_summary_csv(path)
            splits = split_rows_by_cell(rows, random_state=7)
            groups = {name: {row["cell_id"] for row in values} for name, values in splits.items()}
            self.assertFalse(groups["train"] & groups["validation"])
            self.assertFalse(groups["train"] & groups["test"])
            self.assertFalse(groups["validation"] & groups["test"])

    def test_multiple_chemistries_require_explicit_filter(self):
        with tempfile.TemporaryDirectory() as temp:
            path = self._write_dataset(Path(temp))
            text = path.read_text(encoding="utf-8")
            text = text.replace("TEST-CELL-6,NMC", "TEST-CELL-6,LFP")
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                load_cycle_summary_csv(path)

    def test_too_few_cells_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = self._write_dataset(Path(temp))
            rows, _ = load_cycle_summary_csv(path)
            reduced = [row for row in rows if row["cell_id"] in {"TEST-CELL-1", "TEST-CELL-2", "TEST-CELL-3", "TEST-CELL-4"}]
            with self.assertRaises(ValueError):
                split_rows_by_cell(reduced)


if __name__ == "__main__":
    unittest.main()
