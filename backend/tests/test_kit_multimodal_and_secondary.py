import unittest
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from app.ml.inference.kit_secondary_inference import MODELS, validate_features
from app.ml.training.build_kit_multimodal_features import (
    EIS_FEATURES,
    PULSE_FEATURES,
    FORBIDDEN,
    aggregate_eis,
    aggregate_pulse,
    _attach_past_features,
)
from app.ml.training.kit_nmc_adapter import MODEL_FEATURES
from app.ml.training.train_kit_multimodal_soh import split_cells, train_multimodal


class SecondaryInferenceContractTests(unittest.TestCase):
    def test_all_secondary_artifacts_have_explicit_contracts(self):
        self.assertEqual(set(MODELS), {"degradation", "rul", "anomaly", "multimodal"})
        for stem, _expected_type in MODELS.values():
            self.assertTrue(stem.startswith("kit_nmc_"))

    def test_exact_feature_order_and_numeric_conversion(self):
        self.assertEqual(validate_features({"b": "2", "a": 1}, ["a", "b"]), [1.0, 2.0])

    def test_missing_extra_boolean_and_non_finite_rejected(self):
        invalid = (
            {"a": 1},
            {"a": 1, "b": 2, "c": 3},
            {"a": True, "b": 2},
            {"a": float("nan"), "b": 2},
            {"a": float("inf"), "b": 2},
        )
        for payload in invalid:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                validate_features(payload, ["a", "b"])


class MultimodalFeatureTests(unittest.TestCase):
    def test_eis_aggregation_extracts_frequency_bands_and_excludes_soh_proxy(self):
        frame = pd.DataFrame({
            "timestamp_s": [100, 100, 100], "sd_block_id": [1, 1, 1], "valid": [1, 1, 1],
            "z_ref_init_mOhm": [20, 20, 20], "z_ref_now_mOhm": [22, 22, 22],
            "t_avg_degC": [25, 25, 25], "soc_nom": [50, 50, 50],
            "freq_Hz": [10000, 5, 100], "z_amp_mOhm": [10, 30, 20],
            "z_re_comp_mOhm": [8, 9, 10], "z_im_comp_mOhm": [-1, -2, -3],
            "soh_imp": [99, 99, 99],
        })
        result = aggregate_eis(frame, "S01_C01")
        self.assertEqual(len(result), 1)
        self.assertAlmostEqual(result.iloc[0]["eis_z_amp_high_freq_mohm"], 10)
        self.assertAlmostEqual(result.iloc[0]["eis_z_amp_low_freq_mohm"], 30)
        self.assertNotIn("soh_imp", result.columns)

    def test_pulse_aggregation_uses_block_not_per_sample_timestamp(self):
        frame = pd.DataFrame({
            "timestamp_s": [100.0, 100.001, 100.003], "sd_block_id": [2, 2, 2],
            "t_avg_degC": [25, 25, 25], "r_ref_10ms_mOhm": [20, 20, 20],
            "r_ref_1s_mOhm": [24, 24, 24], "v_raw_V": [3.2, 3.5, 3.4],
            "i_raw_A": [0.1, 1.1, 0.8],
        })
        result = aggregate_pulse(frame, "S02_C02")
        self.assertEqual(len(result), 1)
        self.assertAlmostEqual(result.iloc[0]["pulse_voltage_span_v"], 0.3)
        self.assertAlmostEqual(result.iloc[0]["pulse_current_span_a"], 1.0)

    def test_asof_alignment_never_uses_future_measurement(self):
        base = pd.DataFrame({"cell_id": ["S01_C01", "S01_C01"], "timestamp_s": [1000, 2000]})
        modality = pd.DataFrame({
            "cell_id": ["S01_C01", "S01_C01"],
            "eis_timestamp_s": [1500, 900],
            "eis_z_ref_now_mohm": [99.0, 22.0],
        })
        result = _attach_past_features(base, modality, timestamp_col="timestamp_s",
                                       features=["eis_z_ref_now_mohm"], prefix="eis", max_age_days=1)
        first = result.loc[result["timestamp_s"].eq(1000), "eis_z_ref_now_mohm"].iloc[0]
        second = result.loc[result["timestamp_s"].eq(2000), "eis_z_ref_now_mohm"].iloc[0]
        self.assertEqual(first, 22.0)
        self.assertEqual(second, 99.0)

    def test_multimodal_allowlist_excludes_target_and_capacity_proxies(self):
        proposed = set(MODEL_FEATURES) | set(EIS_FEATURES)
        self.assertFalse(proposed & FORBIDDEN)


    def test_multimodal_training_writes_candidate_and_metadata(self):
        rows = []
        for cell in range(20):
            for step in range(6):
                row = {
                    "cell_id": f"S{cell + 1:02d}_C00",
                    "kit_soh_cap_pct": 95.0 - step * 0.8 - cell * 0.05,
                }
                for index, feature in enumerate(MODEL_FEATURES):
                    row[feature] = float((step + 1) * (index + 1) + cell * 0.1)
                row["cyc_condition"] = 1.0
                for index, feature in enumerate(EIS_FEATURES + PULSE_FEATURES):
                    row[feature] = float(10 + cell * 0.3 + step * 0.2 + index)
                row["eis_age_days"] = float(step % 3)
                row["pulse_age_days"] = float(step % 4)
                rows.append(row)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            csv_path = root / "multimodal.csv"
            pd.DataFrame(rows).to_csv(csv_path, index=False)
            metadata = train_multimodal(csv_path, root / "artifacts", version="test")
            model_path = root / "artifacts" / "kit_nmc_multimodal_soh_rf_vtest.joblib"
            meta_path = root / "artifacts" / "kit_nmc_multimodal_soh_rf_vtest.metadata.json"
            self.assertTrue(model_path.is_file())
            self.assertTrue(meta_path.is_file())
            self.assertTrue(metadata["test_mae_beats_baseline"] in (True, False))
            self.assertFalse(set(metadata["feature_columns"]) & FORBIDDEN)

    def test_grouped_split_keeps_cells_disjoint(self):
        frame = pd.DataFrame({"cell_id": [f"C{i}" for i in range(12) for _ in range(3)], "y": np.arange(36)})
        parts = split_cells(frame, random_state=7)
        sets = {key: set(value.cell_id) for key, value in parts.items()}
        self.assertFalse(sets["train"] & sets["validation"])
        self.assertFalse(sets["train"] & sets["test"])
        self.assertFalse(sets["validation"] & sets["test"])


if __name__ == "__main__":
    unittest.main()
