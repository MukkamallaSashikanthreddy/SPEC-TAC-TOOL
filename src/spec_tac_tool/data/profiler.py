from __future__ import annotations
import pandas as pd
from .loader import validate_frame


def profile_dataframe(frame: pd.DataFrame) -> dict:
    """Return metadata only. Never computes hypothesis tests or p-values."""
    frame = validate_frame(frame)
    columns = []
    for column in frame.columns:
        series = frame[column]
        non_null = series.dropna()
        sample_values = [str(value)[:80] for value in non_null.astype(str).drop_duplicates().head(8).tolist()]
        columns.append({
            "name": str(column),
            "dtype": str(series.dtype),
            "missing_count": int(series.isna().sum()),
            "missing_percent": round(float(series.isna().mean() * 100), 3),
            "unique_count": int(series.nunique(dropna=True)),
            "example_values": sample_values,
        })
    duplicate_rows = int(frame.duplicated().sum())
    return {
        "row_count": int(len(frame)),
        "column_count": int(len(frame.columns)),
        "duplicate_row_count": duplicate_rows,
        "columns": columns,
        "column_names": [str(c) for c in frame.columns],
        "profiling_scope": "metadata_only_no_inferential_tests",
    }


def group_counts(frame: pd.DataFrame, column: str, max_categories: int = 30) -> dict:
    if column not in frame.columns:
        raise ValueError(f"Unknown group column: {column}")
    counts = frame[column].astype("string").fillna("<MISSING>").value_counts(dropna=False)
    values = counts.head(max_categories).to_dict()
    return {"column": column, "counts": {str(k): int(v) for k, v in values.items()}, "truncated": len(counts) > max_categories}
