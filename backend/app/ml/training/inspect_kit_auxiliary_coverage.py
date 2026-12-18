"""Inspect EIS and pulse cell coverage inside the nested KIT result archives.

This tool reads nested ZIPs in memory and writes only a small JSON coverage
manifest. It does not extract source files or claim that EIS is complete.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import tarfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

OUTER_MEMBER_PREFIX = "10.35097-1969/data/dataset/"
MODALITIES = {
    "EIS": "cell_eisv2.zip",
    "PULSE": "cell_plsv2.zip",
}
CELL_RE = re.compile(r"_(S\d+_C\d+)\.csv$", re.IGNORECASE)


def inspect_archive(archive_path: str | Path) -> dict:
    archive = Path(archive_path).expanduser().resolve()
    if not archive.is_file():
        raise FileNotFoundError(archive)

    report = {
        "archive": archive.name,
        "inspected_at_utc": datetime.now(timezone.utc).isoformat(),
        "modalities": {},
        "warning": "Coverage counts describe records present in this archive only; they do not establish field suitability or predictive validity.",
    }
    with tarfile.open(archive, "r:*") as outer:
        for modality, member_name in MODALITIES.items():
            member_path = OUTER_MEMBER_PREFIX + member_name
            member = outer.extractfile(member_path)
            if member is None:
                report["modalities"][modality] = {"available": False, "reason": "Nested archive missing."}
                continue
            usable_cells: set[str] = set()
            empty_files: list[str] = []
            total_csv = 0
            rows = 0
            valid_rows = 0
            columns: list[str] = []
            raw = member.read()
            with ZipFile(io.BytesIO(raw)) as nested:
                for info in nested.infolist():
                    if info.is_dir() or not info.filename.lower().endswith(".csv"):
                        continue
                    total_csv += 1
                    match = CELL_RE.search(info.filename)
                    cell_id = match.group(1).upper() if match else None
                    if info.file_size == 0:
                        empty_files.append(info.filename)
                        continue
                    if cell_id:
                        usable_cells.add(cell_id)
                    with nested.open(info) as stream:
                        text_stream = io.TextIOWrapper(stream, encoding="utf-8-sig", errors="replace", newline="")
                        reader = csv.DictReader(text_stream, delimiter=";")
                        if not columns and reader.fieldnames:
                            columns = list(reader.fieldnames)
                        for row in reader:
                            rows += 1
                            if modality == "EIS":
                                valid = str(row.get("valid", "1")).strip().lower()
                                if valid in {"1", "true", "yes"}:
                                    valid_rows += 1
                            else:
                                valid_rows += 1
            report["modalities"][modality] = {
                "available": True,
                "nested_archive": member_name,
                "compressed_bytes": len(raw),
                "csv_file_count": total_csv,
                "nonempty_cell_file_count": len(usable_cells),
                "empty_csv_file_count": len(empty_files),
                "nonempty_cell_ids": sorted(usable_cells),
                "row_count": rows,
                "valid_row_count": valid_rows,
                "columns": columns,
                "empty_files_sample": empty_files[:20],
            }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect KIT EIS/pulse coverage without extracting nested archives.")
    parser.add_argument("--archive", required=True)
    parser.add_argument("--output", default="datasets/manifests/kit_nmc_auxiliary_coverage.json")
    args = parser.parse_args()
    report = inspect_archive(args.archive)
    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Coverage manifest: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
