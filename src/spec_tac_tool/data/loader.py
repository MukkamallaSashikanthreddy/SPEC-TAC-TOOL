from __future__ import annotations
from io import BytesIO, StringIO
from pathlib import Path
import csv
import pandas as pd


class DatasetError(ValueError):
    """Raised when a tabular dataset cannot be safely loaded."""


def read_csv_bytes(data: bytes, *, max_bytes: int = 25 * 1024 * 1024) -> pd.DataFrame:
    if not data:
        raise DatasetError("The uploaded CSV is empty.")
    if len(data) > max_bytes:
        raise DatasetError(f"CSV exceeds the configured upload limit ({max_bytes // (1024 * 1024)} MB).")
    try:
        header_text = data.decode("utf-8-sig")
        raw_header = next(csv.reader(StringIO(header_text)))
        normalized_header = [str(item).strip() for item in raw_header]
        duplicates = sorted({item for item in normalized_header if normalized_header.count(item) > 1})
        if duplicates:
            raise DatasetError(f"Duplicate column names are not supported: {duplicates}")
        frame = pd.read_csv(BytesIO(data), low_memory=False)
    except DatasetError:
        raise
    except (pd.errors.ParserError, UnicodeDecodeError, ValueError, StopIteration) as exc:
        raise DatasetError(f"Could not parse CSV: {exc}") from exc
    return validate_frame(frame)


def read_csv_path(path: str | Path) -> pd.DataFrame:
    try:
        frame = pd.read_csv(path, low_memory=False)
    except (pd.errors.ParserError, UnicodeDecodeError, ValueError, OSError) as exc:
        raise DatasetError(f"Could not read CSV: {exc}") from exc
    return validate_frame(frame)


def validate_frame(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        raise DatasetError("The CSV has headers but no data rows.")
    if len(frame.columns) == 0:
        raise DatasetError("The CSV has no columns.")
    if frame.columns.duplicated().any():
        duplicates = frame.columns[frame.columns.duplicated()].tolist()
        raise DatasetError(f"Duplicate column names are not supported: {duplicates}")
    if any(not str(column).strip() for column in frame.columns):
        raise DatasetError("Column names cannot be blank.")
    if len(frame.columns) > 500:
        raise DatasetError("CSV has more than 500 columns; this MVP limit avoids accidental oversized analysis.")
    return frame
