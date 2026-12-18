import csv
import io
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

from app.ml.training.kit_nmc_adapter import (
    MODEL_FEATURES,
    export_observations,
    inspect_archive,
)
from app.ml.training.train_kit_soh_model import split_by_cell


EOC_HEADERS = [
    "timestamp_s", "cyc_condition", "cyc_charged", "age_temp", "age_soc",
    "age_chg_rate", "age_dischg_rate", "age_profile", "cap_aged_est_Ah",
    "soh_cap", "cyc_duration_s", "num_cycles_op", "num_cycles_checkup",
    "ocv_est_start_V", "ocv_est_end_V", "t_start_degC", "t_end_degC",
    "v_max_target_V", "v_min_target_V", "i_chg_max_A", "i_dischg_min_A",
]


def make_outer_archive(path: Path, cell_count: int = 6) -> None:
    eoc_buffer = io.BytesIO()
    with zipfile.ZipFile(eoc_buffer, "w", compression=zipfile.ZIP_DEFLATED) as nested:
        for cell in range(1, cell_count + 1):
            name = f"cell_eocv2_P001_1_S01_C{cell:02d}.csv"
            rows = []
            for index in range(3):
                values = {header: "1" for header in EOC_HEADERS}
                values.update({
                    "timestamp_s": str(1_700_000_000 + cell * 1000 + index * 86400),
                    "cyc_condition": "2" if index else "0",
                    "cyc_charged": "1",
                    "age_temp": "25",
                    "age_soc": "10",
                    "age_chg_rate": "0.5",
                    "age_dischg_rate": "0.5",
                    "age_profile": "0",
                    "cap_aged_est_Ah": "2.8" if index else "nan",
                    "soh_cap": str(90 - cell - index) if index else "nan",
                    "cyc_duration_s": "3600",
                    "num_cycles_op": str(index * 10),
                    "num_cycles_checkup": str(index),
                    "ocv_est_start_V": "3.7",
                    "ocv_est_end_V": "4.1",
                    "t_start_degC": "24",
                    "t_end_degC": "27",
                    "v_max_target_V": "4.2",
                    "v_min_target_V": "2.5",
                    "i_chg_max_A": "1.0",
                    "i_dischg_min_A": "-1.0",
                })
                rows.append(values)
            text = io.StringIO()
            writer = csv.DictWriter(text, fieldnames=EOC_HEADERS, delimiter=";")
            writer.writeheader()
            writer.writerows(rows)
            nested.writestr(name, text.getvalue())

    config_buffer = io.BytesIO()
    with zipfile.ZipFile(config_buffer, "w", compression=zipfile.ZIP_DEFLATED) as config:
        config.writestr("config_placeholder.csv", "slave_id;cell_id\n1;1\n")

    with tarfile.open(path, "w") as outer:
        for name, payload in [
            ("10.35097-1969/data/dataset/cell_eocv2.zip", eoc_buffer.getvalue()),
            ("10.35097-1969/data/dataset/cfg.zip", config_buffer.getvalue()),
        ]:
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            outer.addfile(info, io.BytesIO(payload))


class KitAdapterTests(unittest.TestCase):
    def test_inspection_and_export_preserve_kit_target_semantics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "sample.tar"
            make_outer_archive(archive)
            audit = inspect_archive(archive)
            self.assertEqual(audit["distinct_cells_with_valid_capacity_and_soh_target"], 6)
            self.assertEqual(audit["valid_target_rows_by_cyc_condition"], {"2": 12})

            output, manifest, final_audit = export_observations(archive, root / "processed")
            self.assertTrue(output.is_file())
            self.assertTrue(manifest.is_file())
            self.assertEqual(final_audit["exported_rows"], 12)
            with output.open("r", newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 12)
            self.assertIn("kit_soh_cap_pct", rows[0])
            self.assertIn("cap_aged_est_ah", rows[0])
            self.assertTrue(all(row["chemistry"] == "NMC" for row in rows))

    def test_filter_by_checkup_condition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "sample.tar"
            make_outer_archive(archive)
            output, _, audit = export_observations(archive, root / "out", condition=2)
            self.assertEqual(audit["exported_rows"], 12)
            self.assertTrue(output.exists())

    def test_target_and_capacity_are_not_model_features(self):
        self.assertNotIn("kit_soh_cap_pct", MODEL_FEATURES)
        self.assertNotIn("cap_aged_est_ah", MODEL_FEATURES)
        self.assertNotIn("soh_imp", MODEL_FEATURES)

    def test_train_validation_test_cells_do_not_overlap(self):
        rows = [
            {"cell_id": f"cell-{cell}", "target": 90.0, "features": {}}
            for cell in range(10)
            for _ in range(2)
        ]
        splits = split_by_cell(rows, random_state=42)
        groups = {key: {row["cell_id"] for row in value} for key, value in splits.items()}
        self.assertFalse(groups["train"] & groups["validation"])
        self.assertFalse(groups["train"] & groups["test"])
        self.assertFalse(groups["validation"] & groups["test"])


if __name__ == "__main__":
    unittest.main()
