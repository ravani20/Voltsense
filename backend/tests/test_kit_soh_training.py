import tempfile
import unittest
from pathlib import Path

import pandas as pd

from app.ml.training.kit_nmc_adapter import MODEL_FEATURES
from app.ml.training.train_kit_soh_model import (
    FORBIDDEN_FEATURES,
    load_kit_frame,
    split_cells,
    _cell_equal_weights,
)


class KitSohTrainingTests(unittest.TestCase):
    def _write_sample(self, path: Path) -> None:
        rows = []
        for cell in range(10):
            for cycle in range(8):
                row = {
                    "cell_id": f"CELL_{cell:02d}",
                    "chemistry": "NMC",
                    "cap_aged_est_ah": 2.8 - cycle * 0.01,
                    "kit_soh_cap_pct": 95.0 - cycle * 0.5,
                    "cyc_condition": 1,
                }
                for feature_index, feature in enumerate(MODEL_FEATURES):
                    row[feature] = float(cycle + feature_index + cell)
                # Condition is both a filter column and an allowlisted feature;
                # reset it after the generic loop so this fixture stays condition 1.
                row["cyc_condition"] = 1.0
                rows.append(row)
        pd.DataFrame(rows).to_csv(path, index=False)

    def test_forbidden_target_proxies_are_not_model_features(self):
        self.assertFalse(set(MODEL_FEATURES) & FORBIDDEN_FEATURES)
        self.assertNotIn("cell_id", MODEL_FEATURES)
        self.assertNotIn("cap_aged_est_ah", MODEL_FEATURES)

    def test_loader_reads_expected_columns_and_condition(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.csv"
            self._write_sample(path)
            frame = load_kit_frame(path, condition=1)
            self.assertEqual(len(frame), 80)
            self.assertEqual(frame["cell_id"].nunique(), 10)
            self.assertNotIn("cap_aged_est_ah", frame.columns)

    def test_cell_groups_do_not_overlap(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.csv"
            self._write_sample(path)
            parts = split_cells(load_kit_frame(path, condition=1), random_state=7)
            groups = {key: set(value["cell_id"].astype(str)) for key, value in parts.items()}
            self.assertFalse(groups["train"] & groups["validation"])
            self.assertFalse(groups["train"] & groups["test"])
            self.assertFalse(groups["validation"] & groups["test"])

    def test_constant_features_are_excluded_from_training(self):
        from app.ml.training.train_kit_soh_model import select_active_features

        sample = pd.DataFrame({name: [1.0, 2.0, 3.0] for name in MODEL_FEATURES})
        sample["cyc_condition"] = 1.0
        active = select_active_features(sample)
        self.assertNotIn("cyc_condition", active)
        self.assertTrue(active)

    def test_cell_equal_weights_are_writable_and_balance_cells(self):
        # Unequal row counts per cell must still give each cell equal total
        # influence. The returned array must own writable memory.
        cell_ids = pd.Series(["A", "A", "A", "B", "C", "C"])
        weights = _cell_equal_weights(cell_ids)
        self.assertTrue(weights.flags.writeable)
        weights *= 2.0  # must not raise a read-only-array error
        totals = pd.Series(weights).groupby(cell_ids).sum()
        self.assertTrue((totals.max() - totals.min()) < 1e-12)

    def test_empty_cell_weights_are_rejected(self):
        with self.assertRaises(ValueError):
            _cell_equal_weights(pd.Series([], dtype="string"))

    def test_loader_rejects_too_few_cells(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.csv"
            self._write_sample(path)
            frame = pd.read_csv(path)
            frame["cell_id"] = "ONE_CELL"
            frame.to_csv(path, index=False)
            with self.assertRaises(ValueError):
                load_kit_frame(path, condition=1)


if __name__ == "__main__":
    unittest.main()
