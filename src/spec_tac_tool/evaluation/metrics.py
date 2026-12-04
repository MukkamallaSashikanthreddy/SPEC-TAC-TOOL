from __future__ import annotations
import math
from statsmodels.stats.proportion import proportion_confint


def rate_with_wilson(successes: int, trials: int, alpha: float = 0.05) -> dict:
    if trials <= 0:
        return {"estimate": None, "lower": None, "upper": None, "successes": successes, "trials": trials}
    lower, upper = proportion_confint(successes, trials, alpha=alpha, method="wilson")
    return {"estimate": successes / trials, "lower": float(lower), "upper": float(upper),
            "successes": successes, "trials": trials}


def summarize_calibration(records: list[dict]) -> dict:
    n_rep = len(records)
    fwer_hits = sum(bool(row["false_rejection_count"]) for row in records)
    null_tests = sum(row["null_count"] for row in records)
    false_rejections = sum(row["false_rejection_count"] for row in records)
    true_tests = sum(row["non_null_count"] for row in records)
    true_rejections = sum(row["true_rejection_count"] for row in records)
    fdr_values = [row["false_discovery_proportion"] for row in records]
    ci_covered = sum(row["ci_covered_count"] for row in records)
    ci_eligible = sum(row["ci_eligible_count"] for row in records)
    effect_errors = [value for row in records for value in row["effect_size_absolute_errors"]]
    return {
        "replicates": n_rep,
        "fwer": rate_with_wilson(fwer_hits, n_rep),
        "fdr_mean": float(sum(fdr_values) / len(fdr_values)) if fdr_values else None,
        "null_test_false_rejection_rate": false_rejections / null_tests if null_tests else None,
        "power": true_rejections / true_tests if true_tests else None,
        "welch_mean_difference_ci_coverage": rate_with_wilson(ci_covered, ci_eligible),
        "hedges_g_mean_absolute_error": sum(effect_errors) / len(effect_errors) if effect_errors else None,
    }
