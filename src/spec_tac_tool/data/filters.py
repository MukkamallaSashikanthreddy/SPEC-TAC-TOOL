from __future__ import annotations
import pandas as pd


class FilterApplicationError(ValueError):
    pass


def apply_plan_filters(frame: pd.DataFrame, filters: list) -> tuple[pd.DataFrame, list[dict]]:
    """Apply only typed, explicitly approved filters; narrative rules are never executed."""
    working = frame.copy()
    trace = []
    for index, rule in enumerate(filters, start=1):
        column = rule.column
        if column not in working.columns:
            raise FilterApplicationError(f"Filter {index} references unknown column: {column}")
        operator = rule.operator
        value = rule.value
        series = working[column]
        if operator == "eq":
            mask = series == value
        elif operator == "ne":
            mask = series != value
        elif operator in {"gt", "gte", "lt", "lte"}:
            numeric_series = pd.to_numeric(series, errors="coerce")
            try:
                numeric_value = float(value)
            except (TypeError, ValueError) as exc:
                raise FilterApplicationError(f"Filter {index} requires a numeric value for {operator}.") from exc
            mask = {"gt": numeric_series > numeric_value, "gte": numeric_series >= numeric_value,
                    "lt": numeric_series < numeric_value, "lte": numeric_series <= numeric_value}[operator]
        elif operator == "in":
            if not isinstance(value, list):
                raise FilterApplicationError(f"Filter {index}: operator 'in' requires a list value.")
            mask = series.isin(value)
        elif operator == "not_in":
            if not isinstance(value, list):
                raise FilterApplicationError(f"Filter {index}: operator 'not_in' requires a list value.")
            mask = ~series.isin(value)
        else:
            raise FilterApplicationError(f"Unsupported filter operator: {operator}")
        mask = mask.fillna(False)
        before = len(working)
        working = working.loc[mask if rule.include else ~mask].copy()
        trace.append({"column": column, "operator": operator, "value": value,
                      "include": rule.include, "reason": rule.reason,
                      "rows_before": before, "rows_after": len(working)})
        if working.empty:
            raise FilterApplicationError(f"Filter {index} removed all rows; the analysis was not executed.")
    return working, trace
