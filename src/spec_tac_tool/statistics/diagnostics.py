from __future__ import annotations
import pandas as pd
from scipy import stats


def run_predeclared_diagnostics(frame: pd.DataFrame, plan) -> list[dict]:
    """Diagnostics are descriptive; they do not prove independence or select an unplanned method."""
    diagnostics = []
    for hypothesis in plan.hypotheses:
        entry = {"hypothesis_id": hypothesis.hypothesis_id, "diagnostics": []}
        outcome = hypothesis.outcome_column
        if outcome not in frame.columns:
            entry["diagnostics"].append({"name": "schema", "status": "failed", "detail": f"Missing column: {outcome}"})
            diagnostics.append(entry)
            continue
        missing = int(frame[outcome].isna().sum())
        entry["diagnostics"].append({"name": "outcome_missingness", "status": "recorded", "missing_count": missing})
        if hypothesis.group_column and hypothesis.group_column in frame.columns:
            counts = frame[hypothesis.group_column].value_counts(dropna=False)
            entry["diagnostics"].append({"name": "group_counts", "status": "recorded", "counts": {str(k): int(v) for k, v in counts.items()}})
        if "variance_summary" in plan.predeclared_diagnostics and hypothesis.method_id == "welch_t_test" and hypothesis.group_column:
            a = pd.to_numeric(frame.loc[frame[hypothesis.group_column].astype(str) == str(hypothesis.group_a), outcome], errors="coerce").dropna()
            b = pd.to_numeric(frame.loc[frame[hypothesis.group_column].astype(str) == str(hypothesis.group_b), outcome], errors="coerce").dropna()
            if len(a) > 1 and len(b) > 1:
                levene = stats.levene(a, b, center="median")
                entry["diagnostics"].append({
                    "name": "levene_variance_diagnostic", "status": "recorded",
                    "statistic": float(levene.statistic), "p_value": float(levene.pvalue),
                    "note": "Descriptive diagnostic only; the locked method is not changed automatically.",
                })
        diagnostics.append(entry)
    return diagnostics
