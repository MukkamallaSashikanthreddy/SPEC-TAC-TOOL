#!/usr/bin/env python3
"""Read-only audit of SPEC-TAC 5,000-replicate simulation JSON artifacts.

Run from the repository root. Does not modify artifacts and makes no API calls.
"""
from __future__ import annotations

import json
import math
import statistics
from pathlib import Path
from pprint import pformat

ROOT = Path("artifacts/experiment_results")
FILES = sorted(ROOT.glob("*5000*.json"))


def num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def mean_or_none(values):
    vals = [float(v) for v in values if num(v)]
    return statistics.fmean(vals) if vals else None


def flatten_numeric(value):
    out = []
    if isinstance(value, list):
        for item in value:
            out.extend(flatten_numeric(item))
    elif num(value):
        out.append(float(value))
    return out


def show(label, value):
    print(f"{label}: {pformat(value, width=110, sort_dicts=True)}")


print("========== SPEC-TAC SIMULATION METRIC VALIDATION ==========")
print(f"Repository: {Path.cwd()}")
print(f"Files found: {len(FILES)}")

if not FILES:
    raise SystemExit("No *5000*.json files found under artifacts/experiment_results")

for path in FILES:
    print("\n" + "=" * 100)
    print(f"FILE: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"READ_ERROR: {type(exc).__name__}: {exc}")
        continue

    reps = data.get("raw_replicates")
    reps = reps if isinstance(reps, list) else []
    print(f"replicates_declared={data.get('replicates')}; raw_records={len(reps)}")
    show("claim_status", data.get("claim_status"))
    show("generated_at", data.get("generated_at"))
    show("configuration", data.get("configuration"))
    show("stored_fwer", data.get("fwer"))

    for key in (
        "power", "null_test_false_rejection_rate", "fdr_mean",
        "welch_mean_difference_ci_coverage", "hedges_g_mean_absolute_error",
    ):
        print(f"stored_{key}={data.get(key)!r}")

    if not reps:
        print("RECOMPUTATION: unavailable; raw_replicates missing or empty")
        continue

    required = ("false_rejection_count", "null_count", "true_rejection_count", "non_null_count")
    missing = sorted({key for key in required if any(key not in r for r in reps if isinstance(r, dict))})
    print(f"required_count_fields_missing={missing}")
    if not all(isinstance(r, dict) for r in reps):
        print("RECOMPUTATION: unavailable; one or more replicate records are not objects")
        continue

    false_counts = [r.get("false_rejection_count") for r in reps]
    null_counts = [r.get("null_count") for r in reps]
    true_counts = [r.get("true_rejection_count") for r in reps]
    nonnull_counts = [r.get("non_null_count") for r in reps]

    if all(num(v) for v in false_counts):
        any_false = sum(float(v) > 0 for v in false_counts) / len(reps)
        false_total = sum(float(v) for v in false_counts)
    else:
        any_false, false_total = None, None

    if all(num(v) for v in false_counts + null_counts) and sum(null_counts) > 0:
        null_rate = sum(false_counts) / sum(null_counts)
    else:
        null_rate = None

    if all(num(v) for v in true_counts + nonnull_counts) and sum(nonnull_counts) > 0:
        pooled_power = sum(true_counts) / sum(nonnull_counts)
        per_rep_power = mean_or_none(
            [t / n for t, n in zip(true_counts, nonnull_counts) if float(n) > 0]
        )
    else:
        pooled_power, per_rep_power = None, None

    fdp_values = [r.get("false_discovery_proportion") for r in reps]
    fdr = mean_or_none(fdp_values)

    ci_covered = [r.get("ci_covered_count") for r in reps]
    ci_eligible = [r.get("ci_eligible_count") for r in reps]
    if all(num(v) for v in ci_covered + ci_eligible) and sum(ci_eligible) > 0:
        ci_coverage = sum(ci_covered) / sum(ci_eligible)
    else:
        ci_coverage = None

    effect_errors = []
    for r in reps:
        effect_errors.extend(flatten_numeric(r.get("effect_size_absolute_errors")))
    hedges_error = mean_or_none(effect_errors)

    recomputed = {
        "fwer_empirical_any_replicate_false_rejection": any_false,
        "false_rejection_count_total": false_total,
        "null_test_false_rejection_rate_pooled": null_rate,
        "power_pooled": pooled_power,
        "power_mean_of_replicate_ratios": per_rep_power,
        "fdr_mean_from_replicate_fdp": fdr,
        "welch_ci_coverage_pooled": ci_coverage,
        "hedges_g_error_mean_over_all_recorded_errors": hedges_error,
        "hedges_g_error_observations": len(effect_errors),
    }
    show("recomputed_from_raw_replicates", recomputed)
    if reps:
        show("first_replicate_record", reps[0])

print("\n========== END VALIDATION ==========")
print("Read-only: no files changed; no API calls made.")