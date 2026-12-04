from __future__ import annotations
import pytest
from spec_tac_tool.data.loader import read_csv_bytes, DatasetError
from spec_tac_tool.data.profiler import profile_dataframe


def test_profiler_is_metadata_only():
    frame = read_csv_bytes(b"group,score\nA,1\nA,2\nB,3\nB,4\n")
    profile = profile_dataframe(frame)
    assert profile["row_count"] == 4
    assert profile["column_count"] == 2
    assert profile["profiling_scope"] == "metadata_only_no_inferential_tests"
    assert "p_value" not in str(profile).lower()


def test_empty_and_malformed_csv_raise_useful_error():
    with pytest.raises(DatasetError):
        read_csv_bytes(b"")
    with pytest.raises(DatasetError):
        read_csv_bytes(b"a,b\n1\n2,3,4\n")


def test_duplicate_column_names_are_rejected():
    with pytest.raises(DatasetError, match="Duplicate column"):
        read_csv_bytes(b"score,score\n1,2\n3,4\n")
