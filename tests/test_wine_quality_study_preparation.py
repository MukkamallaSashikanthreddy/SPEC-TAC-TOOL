from __future__ import annotations
import io
import zipfile

import pandas as pd
import pytest

from scripts.prepare_wine_quality_study import (
    EXPECTED_COLUMNS,
    prepare_archive_bytes,
)


def _source_frame(offset: float, rows: int) -> pd.DataFrame:
    data = {
        "fixed acidity": [7.0 + offset + i for i in range(rows)],
        "volatile acidity": [0.2 + offset for _ in range(rows)],
        "citric acid": [0.3 + offset for _ in range(rows)],
        "residual sugar": [2.0 + offset + i for i in range(rows)],
        "chlorides": [0.05 + offset for _ in range(rows)],
        "free sulfur dioxide": [10.0 + i for i in range(rows)],
        "total sulfur dioxide": [30.0 + i for i in range(rows)],
        "density": [0.99 + offset for _ in range(rows)],
        "pH": [3.2 + offset for _ in range(rows)],
        "sulphates": [0.5 + offset for _ in range(rows)],
        "alcohol": [10.0 + offset + i for i in range(rows)],
        "quality": [5 + i for i in range(rows)],
    }
    return pd.DataFrame(data)


def _archive(red_rows: int = 2, white_rows: int = 3) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("winequality-red.csv", _source_frame(0.0, red_rows).to_csv(index=False, sep=";"))
        archive.writestr("winequality-white.csv", _source_frame(0.1, white_rows).to_csv(index=False, sep=";"))
    return output.getvalue()


def test_prepare_archive_combines_source_files_and_adds_group_label():
    frame, manifest = prepare_archive_bytes(_archive(), expected_rows={"red": 2, "white": 3})
    assert len(frame) == 5
    assert frame.columns.tolist() == [*EXPECTED_COLUMNS, "wine_type"]
    assert frame["wine_type"].value_counts().to_dict() == {"white": 3, "red": 2}
    assert manifest["total_rows"] == 5
    assert manifest["row_counts_by_wine_type"] == {"red": 2, "white": 3}
    assert manifest["missing_values_total"] == 0
    assert len(manifest["combined_csv_sha256"]) == 64


def test_prepare_archive_does_not_silently_drop_duplicate_measurement_rows():
    output = io.BytesIO()
    duplicate = _source_frame(0.0, 1)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("winequality-red.csv", pd.concat([duplicate, duplicate]).to_csv(index=False, sep=";"))
        archive.writestr("winequality-white.csv", _source_frame(0.2, 1).to_csv(index=False, sep=";"))
    frame, manifest = prepare_archive_bytes(output.getvalue(), expected_rows={"red": 2, "white": 1})
    assert len(frame) == 3
    assert manifest["exact_duplicate_measurement_rows_retained_and_counted"] == 1


def test_prepare_archive_rejects_unexpected_source_row_counts():
    with pytest.raises(ValueError, match="row-count verification failed"):
        prepare_archive_bytes(_archive(), expected_rows={"red": 1599, "white": 4898})


def test_prepare_archive_rejects_missing_or_non_numeric_values():
    output = io.BytesIO()
    red = _source_frame(0.0, 1)
    red.loc[0, "alcohol"] = float("nan")
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("winequality-red.csv", red.to_csv(index=False, sep=";"))
        archive.writestr("winequality-white.csv", _source_frame(0.1, 1).to_csv(index=False, sep=";"))
    with pytest.raises(ValueError, match="missing or non-numeric"):
        prepare_archive_bytes(output.getvalue(), expected_rows={"red": 1, "white": 1})
