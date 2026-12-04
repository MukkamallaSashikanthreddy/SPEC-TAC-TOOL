from __future__ import annotations
import pandas as pd
import pytest
from spec_tac_tool.data.filters import apply_plan_filters, FilterApplicationError
from spec_tac_tool.schemas.analysis_plan import DataFilterRule


def test_typed_filter_is_applied_and_traced():
    frame = pd.DataFrame({"age": [18, 25, 40], "group": ["A", "B", "B"]})
    rule = DataFilterRule(column="age", operator="gte", value=21, include=True, reason="Predeclared adult-only sample")
    filtered, trace = apply_plan_filters(frame, [rule])
    assert filtered["age"].tolist() == [25, 40]
    assert trace[0]["rows_before"] == 3 and trace[0]["rows_after"] == 2


def test_invalid_filter_fails_closed():
    frame = pd.DataFrame({"age": [18, 25]})
    rule = DataFilterRule(column="missing", operator="eq", value=1, reason="Invalid column")
    with pytest.raises(FilterApplicationError, match="unknown column"):
        apply_plan_filters(frame, [rule])
