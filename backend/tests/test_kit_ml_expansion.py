import unittest

import numpy as np
import pandas as pd

from app.ml.inference.kit_nmc_inference import validate_feature_values
from app.ml.training.kit_nmc_adapter import MODEL_FEATURES
from app.ml.training.train_kit_secondary_models import (
    KIT_EOL_THRESHOLD,
    build_degradation_frame,
    build_rul_frame,
    _split_by_cell,
    THERMAL_FEATURES,
)


class KitInferenceContractTests(unittest.TestCase):
    def test_feature_values_follow_exact_order(self):
        features = {name: float(index) for index, name in enumerate(MODEL_FEATURES[:3])}
        self.assertEqual(validate_feature_values(features, list(features)), [0.0, 1.0, 2.0])

    def test_missing_and_extra_features_are_rejected(self):
        with self.assertRaises(ValueError):
            validate_feature_values({"a": 1.0}, ["a", "b"])
        with self.assertRaises(ValueError):
            validate_feature_values({"a": 1.0, "x": 2.0}, ["a"])

    def test_boolean_and_non_finite_values_are_rejected(self):
        with self.assertRaises(ValueError):
            validate_feature_values({"a": True}, ["a"])
        with self.assertRaises(ValueError):
            validate_feature_values({"a": float("nan")}, ["a"])


class KitSecondaryTargetTests(unittest.TestCase):
    @staticmethod
    def make_frame(cells=10, cycles=range(0, 151, 10)):
        rows = []
        for cell in range(cells):
            for cycle in cycles:
                soh = 100.0 - 0.45 * cycle - 0.05 * cell
                row = {
                    "cell_id": f"CELL_{cell:02d}",
                    "kit_soh_cap_pct": soh,
                    "num_cycles_op": float(cycle),
                    "cyc_condition": 1.0,
                    "t_start_deg_c": 24.0 + cell * 0.1,
                    "t_end_deg_c": 25.0 + cell * 0.1,
                    "age_temp": 25.0,
                    "age_soc": 50.0,
                    "age_chg_rate": 0.5,
                    "age_dischg_rate": 0.5,
                    "cyc_duration_s": 3000.0 + cycle,
                }
                for index, feature in enumerate(MODEL_FEATURES):
                    row.setdefault(feature, float(index + cycle + cell))
                row["cyc_condition"] = 1.0
                rows.append(row)
        return pd.DataFrame(rows)

    def test_future_degradation_targets_use_later_rows(self):
        frame = self.make_frame()
        result = build_degradation_frame(frame, horizon_cycles=50, anchor_step=1)
        self.assertGreater(len(result), 0)
        self.assertTrue((result["delta_kit_soh_points_next_50_cycles"] > 0).all())
        self.assertNotIn("kit_soh_cap_pct", result.columns)
        self.assertNotIn("cap_aged_est_ah", result.columns)

    def test_rul_uses_observed_80_percent_conventional_threshold(self):
        frame = self.make_frame()
        result, info = build_rul_frame(frame, anchor_step=1, min_cells=5)
        self.assertGreater(len(result), 0)
        self.assertTrue((result["remaining_operational_cycles_to_eol"] > 0).all())
        self.assertAlmostEqual(info["kit_native_threshold_pct"], KIT_EOL_THRESHOLD)
        self.assertNotIn("kit_soh_cap_pct", result.columns)

    def test_secondary_splits_keep_physical_cells_disjoint(self):
        frame = build_degradation_frame(self.make_frame(), horizon_cycles=50, anchor_step=1)
        parts = _split_by_cell(frame, random_state=7)
        cells = {name: set(part["cell_id"].astype(str)) for name, part in parts.items()}
        self.assertFalse(cells["train"] & cells["validation"])
        self.assertFalse(cells["train"] & cells["test"])
        self.assertFalse(cells["validation"] & cells["test"])

    def test_thermal_feature_set_excludes_soh_and_capacity_proxies(self):
        forbidden = {"kit_soh_cap_pct", "cap_aged_est_ah", "soh_imp"}
        self.assertFalse(forbidden & set(THERMAL_FEATURES))


if __name__ == "__main__":
    unittest.main()
