from __future__ import annotations
import math
from scipy import stats


def hedges_g(x, y) -> float:
    """Small-sample corrected standardized mean difference (group A minus B)."""
    n1, n2 = len(x), len(y)
    if n1 < 2 or n2 < 2:
        return float("nan")
    s1, s2 = float(__import__('numpy').var(x, ddof=1)), float(__import__('numpy').var(y, ddof=1))
    dof = n1 + n2 - 2
    pooled_var = ((n1 - 1) * s1 + (n2 - 1) * s2) / dof
    if pooled_var <= 0:
        return 0.0
    correction = 1 - (3 / (4 * dof - 1))
    return correction * (float(__import__('numpy').mean(x)) - float(__import__('numpy').mean(y))) / math.sqrt(pooled_var)


def cramers_v(table) -> float:
    chi2, _, _, _ = stats.chi2_contingency(table, correction=False)
    n = table.to_numpy().sum() if hasattr(table, "to_numpy") else sum(map(sum, table))
    rows, cols = table.shape if hasattr(table, "shape") else (len(table), len(table[0]))
    denom = n * min(rows - 1, cols - 1)
    return math.sqrt(chi2 / denom) if denom > 0 else 0.0
