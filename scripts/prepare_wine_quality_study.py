from __future__ import annotations

import argparse
import hashlib
import io
import json
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd

UCI_DATASET_ID = 186
UCI_ZIP_URL = "https://archive.ics.uci.edu/static/public/186/wine+quality.zip"
UCI_DOI = "https://doi.org/10.24432/C56S3T"
EXPECTED_ROWS = {"red": 1599, "white": 4898}
EXPECTED_COLUMNS = [
    "fixed_acidity",
    "volatile_acidity",
    "citric_acid",
    "residual_sugar",
    "chlorides",
    "free_sulfur_dioxide",
    "total_sulfur_dioxide",
    "density",
    "ph",
    "sulphates",
    "alcohol",
    "quality",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_member(archive: zipfile.ZipFile, expected_name: str) -> pd.DataFrame:
    matches = [name for name in archive.namelist() if Path(name).name.lower() == expected_name.lower()]
    if len(matches) != 1:
        raise ValueError(
            f"Expected exactly one {expected_name!r} in the UCI archive; found {len(matches)}."
        )
    with archive.open(matches[0]) as stream:
        frame = pd.read_csv(stream, sep=";", quotechar='"')
    frame.columns = [
        str(column).strip().strip('"').lower().replace(" ", "_").replace("-", "_")
        for column in frame.columns
    ]
    if frame.columns.tolist() != EXPECTED_COLUMNS:
        raise ValueError(
            f"Unexpected columns in {expected_name}: {frame.columns.tolist()}. "
            f"Expected {EXPECTED_COLUMNS}."
        )
    for column in EXPECTED_COLUMNS:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    if frame[EXPECTED_COLUMNS].isna().any().any():
        missing = frame[EXPECTED_COLUMNS].isna().sum()
        detail = {key: int(value) for key, value in missing.items() if value}
        raise ValueError(f"The UCI source contains missing or non-numeric values: {detail}")
    return frame


def prepare_archive_bytes(
    archive_bytes: bytes,
    *,
    expected_rows: dict[str, int] | None = EXPECTED_ROWS,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Validate UCI's two source files and combine them without dropping rows."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
    except zipfile.BadZipFile as exc:
        raise ValueError("The downloaded UCI file is not a valid ZIP archive.") from exc

    with archive:
        red = _read_member(archive, "winequality-red.csv")
        white = _read_member(archive, "winequality-white.csv")

    observed_rows = {"red": len(red), "white": len(white)}
    if expected_rows is not None and observed_rows != expected_rows:
        raise ValueError(
            f"UCI row-count verification failed: observed {observed_rows}; expected {expected_rows}. "
            "Do not silently accept a changed or incomplete source archive."
        )

    red = red.assign(wine_type="red")
    white = white.assign(wine_type="white")
    combined = pd.concat([red, white], ignore_index=True)
    ordered_columns = [*EXPECTED_COLUMNS, "wine_type"]
    combined = combined[ordered_columns]

    if combined.isna().any().any():
        raise ValueError("Combined dataset contains missing values after source validation.")
    if set(combined["wine_type"].unique()) != {"red", "white"}:
        raise ValueError("The generated wine_type column does not contain exactly red and white.")

    # Exact duplicate measurement rows are retained because the published source
    # contains repeated profiles. They are counted, not silently deduplicated.
    duplicate_count = int(combined.duplicated(subset=EXPECTED_COLUMNS + ["wine_type"]).sum())
    csv_bytes = combined.to_csv(index=False, lineterminator="\n", float_format="%.10g").encode("utf-8")
    manifest = {
        "dataset": "Wine Quality",
        "uci_dataset_id": UCI_DATASET_ID,
        "source_url": UCI_ZIP_URL,
        "citation": "Cortez, P., Cerdeira, A., Almeida, F., Matos, T., & Reis, J. (2009). Wine Quality. UCI Machine Learning Repository.",
        "doi": UCI_DOI,
        "license": "CC BY 4.0",
        "source_files": {
            "winequality-red.csv": observed_rows["red"],
            "winequality-white.csv": observed_rows["white"],
        },
        "row_counts_by_wine_type": observed_rows,
        "total_rows": len(combined),
        "columns": ordered_columns,
        "missing_values_total": int(combined.isna().sum().sum()),
        "exact_duplicate_measurement_rows_retained_and_counted": duplicate_count,
        "archive_sha256": sha256_bytes(archive_bytes),
        "combined_csv_sha256": sha256_bytes(csv_bytes),
        "output_format": "UTF-8 CSV, comma-separated; wine_type appended from source-file identity",
        "preprocessing": "No rows dropped; source files parsed as semicolon-separated CSV; feature names normalised to snake_case.",
    }
    return combined, manifest


def download_uci_archive(timeout_seconds: int = 60) -> bytes:
    request = urllib.request.Request(
        UCI_ZIP_URL,
        headers={"User-Agent": "SPEC-TAC-TOOL-research-preparation/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            content = response.read()
    except Exception as exc:
        raise RuntimeError(
            "Could not download the UCI archive. Check internet access and retry; "
            "no API key is involved."
        ) from exc
    if not content:
        raise RuntimeError("UCI returned an empty archive.")
    return content


def prepare_to_disk(output_path: Path, manifest_path: Path | None = None) -> dict[str, Any]:
    archive_bytes = download_uci_archive()
    frame, manifest = prepare_archive_bytes(archive_bytes)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        frame.to_csv(index=False, lineterminator="\n", float_format="%.10g"),
        encoding="utf-8",
        newline="",
    )
    manifest_path = manifest_path or output_path.with_suffix(".manifest.json")
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["output_path"] = str(output_path)
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download, validate and combine the official UCI Wine Quality data files."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/external/wine_quality_uci_186_combined.csv"),
    )
    parser.add_argument("--manifest", type=Path, default=None)
    args = parser.parse_args()
    result = prepare_to_disk(args.output, args.manifest)
    print(json.dumps(result, indent=2))
    print("Dataset preparation complete. No LLM/API calls were made.")


if __name__ == "__main__":
    main()
