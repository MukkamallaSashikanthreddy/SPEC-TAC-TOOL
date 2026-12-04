from __future__ import annotations
import numpy as np
import pandas as pd


def generate_two_group_family(*, seed: int, n_per_group: int = 80, effects: list[float] | None = None,
                              sigma_a: float = 1.0, sigma_b: float = 1.0,
                              outcome_correlation: float = 0.0) -> tuple[pd.DataFrame, dict]:
    """Generate a known two-group, multi-outcome dataset for family-level calibration."""
    rng = np.random.default_rng(seed)
    effects = effects or [0.0, 0.0, 0.0, 0.0, 0.0]
    if not 0 <= outcome_correlation < 1:
        raise ValueError("outcome_correlation must be in [0, 1).")
    family_size = len(effects)
    shared_a = rng.normal(size=(n_per_group, 1))
    shared_b = rng.normal(size=(n_per_group, 1))
    residual_a = rng.normal(size=(n_per_group, family_size))
    residual_b = rng.normal(size=(n_per_group, family_size))
    a = sigma_a * (np.sqrt(outcome_correlation) * shared_a + np.sqrt(1 - outcome_correlation) * residual_a)
    b = np.asarray(effects)[None, :] + sigma_b * (np.sqrt(outcome_correlation) * shared_b + np.sqrt(1 - outcome_correlation) * residual_b)
    frame_a = pd.DataFrame(a, columns=[f"outcome_{i+1}" for i in range(family_size)])
    frame_b = pd.DataFrame(b, columns=[f"outcome_{i+1}" for i in range(family_size)])
    frame_a["group"] = "A"
    frame_b["group"] = "B"
    frame = pd.concat([frame_a, frame_b], ignore_index=True)
    truth = {
        "seed": seed, "n_per_group": n_per_group, "effects": effects,
        "null_hypotheses": [f"H{i+1}" for i, value in enumerate(effects) if value == 0],
        "non_null_hypotheses": [f"H{i+1}" for i, value in enumerate(effects) if value != 0],
        "sigma_a": sigma_a, "sigma_b": sigma_b, "outcome_correlation": outcome_correlation,
    }
    return frame, truth
