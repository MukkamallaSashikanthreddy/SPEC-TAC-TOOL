from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from statsmodels.stats.multitest import multipletests


@dataclass(frozen=True)
class AdjustedPValue:
    hypothesis_id: str
    raw_p_value: float
    adjusted_p_value: float
    rejected: bool


def adjust_family(items: list[tuple[str, float]], method: str, alpha: float) -> list[AdjustedPValue]:
    if not items:
        raise ValueError("A correction family cannot be empty.")
    p_values = np.asarray([p for _, p in items], dtype=float)
    if not np.isfinite(p_values).all() or ((p_values < 0) | (p_values > 1)).any():
        raise ValueError("p-values must be finite and in [0, 1].")
    if not (0 < alpha < 1):
        raise ValueError("alpha must be between 0 and 1.")
    if method == "none":
        reject, adjusted = p_values <= alpha, p_values.copy()
    else:
        supported = {"holm", "bonferroni", "fdr_bh"}
        if method not in supported:
            raise ValueError(f"Unsupported correction method: {method}")
        reject, adjusted, _, _ = multipletests(p_values, alpha=alpha, method=method)
    return [AdjustedPValue(hid, float(raw), float(adj), bool(decision))
            for (hid, _), raw, adj, decision in zip(items, p_values, adjusted, reject)]
