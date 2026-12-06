#!/usr/bin/env python3
"""Cluster-bootstrap uncertainty analysis for SPEC-TAC 5,000-replicate artifacts.

Reads existing JSON files only. It does not rerun simulations, call an API, or
modify source experiment artifacts. Bootstrap resampling is performed at the
replicate/family level so the five outcomes within one replicate stay together.

Run from the repository root:
  python simulation_cluster_bootstrap.py

Optional:
  python simulation_cluster_bootstrap.py --bootstrap 10000 --seed 20261206
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


METRIC_NAMES = (
    "fwer",
    "power",
    "fdr_mean",
    "null_test_false_rejection_rate",
    "welch_mean_difference_ci_coverage",
    "hedges_g_mean_absolute_error",
)


def _finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def _wilson_interval(successes: int, trials: int, z: float = 1.959963984540054) -> tuple[float, float] | None:
    if trials <= 0:
        return None
    p = successes / trials
    denom = 1.0 + z * z / trials
    center = (p + z * z / (2.0 * trials)) / denom
    half = z * math.sqrt((p * (1.0 - p) / trials) + z * z / (4.0 * trials * trials)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def _extract_arrays(path: Path) -> tuple[dict[str, Any], dict[str, np.ndarray], list[str]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"Could not read JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("Top-level JSON value is not an object")
    records = payload.get("raw_replicates")
    if not isinstance(records, list) or not records:
        raise ValueError("raw_replicates is missing or empty")

    required = {
        "false_rejection_count", "true_rejection_count", "null_count",
        "non_null_count", "false_discovery_proportion",
        "ci_covered_count", "ci_eligible_count", "effect_size_absolute_errors",
    }
    missing: set[str] = set()
    for i, row in enumerate(records):
        if not isinstance(row, dict):
            raise ValueError(f"raw_replicates[{i}] is not an object")
        missing.update(required.difference(row))
    if missing:
        raise ValueError("Required fields missing from raw records: " + ", ".join(sorted(missing)))

    def numeric_field(name: str, *, integer: bool = False) -> np.ndarray:
        vals = [row[name] for row in records]
        if any(not _finite_number(v) for v in vals):
            raise ValueError(f"Field {name!r} contains a non-finite/non-numeric value")
        arr = np.asarray(vals, dtype=np.int64 if integer else np.float64)
        if integer and (arr < 0).any():
            raise ValueError(f"Field {name!r} contains a negative count")
        return arr

    fr = numeric_field("false_rejection_count", integer=True)
    tr = numeric_field("true_rejection_count", integer=True)
    nulls = numeric_field("null_count", integer=True)
    nonnulls = numeric_field("non_null_count", integer=True)
    fdp = numeric_field("false_discovery_proportion")
    covered = numeric_field("ci_covered_count", integer=True)
    eligible = numeric_field("ci_eligible_count", integer=True)
    errors_per_rep: list[list[float]] = []
    for i, row in enumerate(records):
        errs = row["effect_size_absolute_errors"]
        if not isinstance(errs, list) or any(not _finite_number(v) for v in errs):
            raise ValueError(f"effect_size_absolute_errors at replicate {i} is malformed")
        if any(float(v) < 0 for v in errs):
            raise ValueError(f"Negative effect-size error at replicate {i}")
        errors_per_rep.append([float(v) for v in errs])

    error_sum = np.asarray([sum(x) for x in errors_per_rep], dtype=np.float64)
    error_count = np.asarray([len(x) for x in errors_per_rep], dtype=np.int64)
    seeds: list[int] = []
    for row in records:
        if "seed" in row:
            try:
                seeds.append(int(row["seed"]))
            except (TypeError, ValueError):
                pass
    arrays = {
        "false_rejections": fr,
        "true_rejections": tr,
        "null_tests": nulls,
        "nonnull_tests": nonnulls,
        "fdr": fdp,
        "ci_covered": covered,
        "ci_eligible": eligible,
        "effect_error_sum": error_sum,
        "effect_error_count": error_count,
    }
    return payload, arrays, [f"Replicate seeds: {len(seeds)} present; {len(set(seeds))} unique" if seeds else "No per-replicate seeds found"]


def _point_metrics(a: dict[str, np.ndarray]) -> dict[str, float | None]:
    n = len(a["false_rejections"])
    null_denom = int(a["null_tests"].sum())
    nonnull_denom = int(a["nonnull_tests"].sum())
    ci_denom = int(a["ci_eligible"].sum())
    effect_denom = int(a["effect_error_count"].sum())
    return {
        "fwer": float(np.mean(a["false_rejections"] > 0)) if n else None,
        "power": float(a["true_rejections"].sum() / nonnull_denom) if nonnull_denom else None,
        "fdr_mean": float(np.mean(a["fdr"])) if n else None,
        "null_test_false_rejection_rate": float(a["false_rejections"].sum() / null_denom) if null_denom else None,
        "welch_mean_difference_ci_coverage": float(a["ci_covered"].sum() / ci_denom) if ci_denom else None,
        "hedges_g_mean_absolute_error": float(a["effect_error_sum"].sum() / effect_denom) if effect_denom else None,
    }


def _bootstrap_metrics(a: dict[str, np.ndarray], draws: int, seed: int, batch_size: int = 100) -> dict[str, np.ndarray]:
    n = len(a["false_rejections"])
    rng = np.random.default_rng(seed)
    values = {name: [] for name in METRIC_NAMES}
    done = 0
    while done < draws:
        b = min(batch_size, draws - done)
        idx = rng.integers(0, n, size=(b, n), endpoint=False)

        false_rejections = a["false_rejections"][idx]
        true_rejections = a["true_rejections"][idx]
        null_tests = a["null_tests"][idx]
        nonnull_tests = a["nonnull_tests"][idx]
        fdr = a["fdr"][idx]
        ci_covered = a["ci_covered"][idx]
        ci_eligible = a["ci_eligible"][idx]
        effect_sum = a["effect_error_sum"][idx]
        effect_count = a["effect_error_count"][idx]

        false_sum = false_rejections.sum(axis=1)
        null_sum = null_tests.sum(axis=1)
        true_sum = true_rejections.sum(axis=1)
        nonnull_sum = nonnull_tests.sum(axis=1)
        ci_cov_sum = ci_covered.sum(axis=1)
        ci_elig_sum = ci_eligible.sum(axis=1)
        error_sum = effect_sum.sum(axis=1)
        error_count = effect_count.sum(axis=1)

        batch_values = {
            "fwer": np.mean(false_rejections > 0, axis=1),
            "power": np.divide(true_sum, nonnull_sum, out=np.full(b, np.nan), where=nonnull_sum > 0),
            "fdr_mean": np.mean(fdr, axis=1),
            "null_test_false_rejection_rate": np.divide(false_sum, null_sum, out=np.full(b, np.nan), where=null_sum > 0),
            "welch_mean_difference_ci_coverage": np.divide(ci_cov_sum, ci_elig_sum, out=np.full(b, np.nan), where=ci_elig_sum > 0),
            "hedges_g_mean_absolute_error": np.divide(error_sum, error_count, out=np.full(b, np.nan), where=error_count > 0),
        }
        for name, arr in batch_values.items():
            values[name].append(arr)
        done += b

    return {name: np.concatenate(chunks) for name, chunks in values.items()}


def _stored_metric(payload: dict[str, Any], name: str) -> float | None:
    if name == "fwer":
        value = payload.get("fwer")
        return float(value["estimate"]) if isinstance(value, dict) and _finite_number(value.get("estimate")) else None
    if name == "welch_mean_difference_ci_coverage":
        value = payload.get(name)
        return float(value["estimate"]) if isinstance(value, dict) and _finite_number(value.get("estimate")) else None
    value = payload.get(name)
    return float(value) if _finite_number(value) else None


def _analyse(path: Path, draws: int, seed: int) -> dict[str, Any]:
    payload, arrays, notes = _extract_arrays(path)
    n = len(arrays["false_rejections"])
    declared = payload.get("replicates")
    config = payload.get("configuration", {})
    if declared != n or config.get("replicates") != n:
        raise ValueError(f"Replicate count mismatch: declared={declared}, config={config.get('replicates')}, raw={n}")
    if n < 100:
        raise ValueError(f"Only {n} replicates: too few for this planned bootstrap summary")
    if not np.isfinite(arrays["fdr"]).all() or ((arrays["fdr"] < 0) | (arrays["fdr"] > 1)).any():
        raise ValueError("false_discovery_proportion values must be finite and in [0, 1]")
    for key in ("ci_covered", "ci_eligible"):
        if (arrays[key] < 0).any():
            raise ValueError(f"Negative counts in {key}")
    if (arrays["ci_covered"] > arrays["ci_eligible"]).any():
        raise ValueError("ci_covered_count exceeds ci_eligible_count")
    if (arrays["false_rejections"] > arrays["null_tests"]).any():
        raise ValueError("false_rejection_count exceeds null_count")
    if (arrays["true_rejections"] > arrays["nonnull_tests"]).any():
        raise ValueError("true_rejection_count exceeds non_null_count")

    points = _point_metrics(arrays)
    boot = _bootstrap_metrics(arrays, draws, seed)
    comparisons: dict[str, Any] = {}
    metrics: dict[str, Any] = {}
    for name in METRIC_NAMES:
        point = points[name]
        sample = boot[name]
        sample = sample[np.isfinite(sample)]
        if point is None or len(sample) == 0:
            metrics[name] = {"estimate": point, "bootstrap_95ci_percentile": None}
        else:
            low, high = np.quantile(sample, [0.025, 0.975])
            metrics[name] = {
                "estimate": point,
                "bootstrap_95ci_percentile": [float(low), float(high)],
                "valid_bootstrap_draws": int(len(sample)),
            }
        stored = _stored_metric(payload, name)
        comparisons[name] = {
            "stored": stored,
            "recomputed": point,
            "absolute_difference": abs(stored - point) if stored is not None and point is not None else None,
            "matches_within_1e-10": bool(stored is not None and point is not None and abs(stored - point) <= 1e-10),
        } if stored is not None else {"stored": None, "recomputed": point, "matches_within_1e-10": None}

    fwer_obj = payload.get("fwer", {})
    fwer_ci = None
    if isinstance(fwer_obj, dict) and isinstance(fwer_obj.get("successes"), int) and isinstance(fwer_obj.get("trials"), int):
        interval = _wilson_interval(fwer_obj["successes"], fwer_obj["trials"])
        if interval:
            fwer_ci = [float(interval[0]), float(interval[1])]

    seed_note = notes[0]
    return {
        "file": str(path),
        "sha256": __import__("hashlib").sha256(path.read_bytes()).hexdigest(),
        "claim_status": payload.get("claim_status"),
        "software_version": payload.get("software_version"),
        "generated_at": payload.get("generated_at"),
        "replicates": n,
        "bootstrap_draws": draws,
        "bootstrap_seed": seed,
        "bootstrap_method": "Nonparametric percentile bootstrap resampling whole independent replicate/family records; within-replicate outcomes remain together",
        "assumption": "Interpret intervals as conditional on independently generated replicate families and the stated simulation configuration",
        "configuration": config,
        "notes": [seed_note],
        "metrics": metrics,
        "stored_metric_consistency": comparisons,
        "stored_fwer_wilson_95ci": fwer_ci,
        "all_available_stored_metrics_match": all(v["matches_within_1e-10"] is True for v in comparisons.values() if v["stored"] is not None),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Cluster-bootstrap existing SPEC-TAC simulation artifacts without rerunning experiments.")
    parser.add_argument("--input-dir", type=Path, default=Path("artifacts/experiment_results"))
    parser.add_argument("--pattern", default="*5000*.json")
    parser.add_argument("--bootstrap", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument("--output", type=Path, default=Path("artifacts/experiment_results/simulation_cluster_bootstrap_20261206.json"))
    args = parser.parse_args()
    if args.bootstrap < 1000:
        parser.error("Use at least 1,000 bootstrap draws; default is 10,000.")
    if args.bootstrap > 100000:
        parser.error("For safety, --bootstrap cannot exceed 100,000.")
    if not args.input_dir.exists():
        print(f"ERROR: input directory does not exist: {args.input_dir}", file=sys.stderr)
        return 2
    files = sorted(p for p in args.input_dir.glob(args.pattern) if p.is_file() and p.resolve() != args.output.resolve())
    if not files:
        print(f"ERROR: no files matched {args.pattern!r} in {args.input_dir}", file=sys.stderr)
        return 2

    results = []
    failures = []
    print("========== SPEC-TAC REPLICATE-CLUSTER BOOTSTRAP ==========")
    print(f"Files matched: {len(files)} | Bootstrap draws per file: {args.bootstrap} | Bootstrap seed base: {args.seed}")
    print("Existing data only: no simulation reruns and no API calls.\n")
    for index, path in enumerate(files):
        try:
            result = _analyse(path, args.bootstrap, args.seed + index)
            results.append(result)
            print(f"FILE: {path}")
            print(f"Replicates: {result['replicates']} | All stored aggregates match: {result['all_available_stored_metrics_match']}")
            for metric, info in result["metrics"].items():
                interval = info.get("bootstrap_95ci_percentile")
                if interval is None:
                    print(f"  {metric}: {info['estimate']} | bootstrap CI: not estimable")
                else:
                    print(f"  {metric}: {info['estimate']:.6f} | replicate-cluster bootstrap 95% CI [{interval[0]:.6f}, {interval[1]:.6f}]")
            if result["stored_fwer_wilson_95ci"]:
                lo, hi = result["stored_fwer_wilson_95ci"]
                print(f"  existing FWER Wilson 95% CI: [{lo:.6f}, {hi:.6f}]")
            print()
        except Exception as exc:
            failures.append({"file": str(path), "error": str(exc)})
            print(f"ERROR: {path}: {exc}\n")

    output = {
        "title": "SPEC-TAC replicate-cluster bootstrap analysis",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input_directory": str(args.input_dir),
        "file_pattern": args.pattern,
        "bootstrap_draws": args.bootstrap,
        "bootstrap_seed_base": args.seed,
        "methodology": {
            "resampling_unit": "one complete simulation replicate/family record",
            "reason": "Preserves dependence among the multiple outcomes evaluated within a replicate",
            "interval": "two-sided 95% nonparametric percentile interval from the empirical bootstrap distribution",
            "metrics": list(METRIC_NAMES),
            "limitations": [
                "Intervals are conditional on the specified data-generating configuration; they do not cover uncertainty across alternative model assumptions.",
                "The percentile bootstrap assumes replicate families are independently generated.",
                "These intervals quantify Monte Carlo uncertainty in the simulation summaries; they do not establish validity under data-generating mechanisms that were not simulated.",
                "The global-null scenario has no power estimand because it contains no non-null hypotheses.",
            ],
        },
        "results": results,
        "failures": failures,
        "overall_status": "PASS" if results and not failures and all(r["all_available_stored_metrics_match"] for r in results) else "REVIEW_REQUIRED",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2), encoding="utf-8")
    csv_path = args.output.with_suffix(".csv")
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file", "metric", "estimate", "bootstrap_ci_lower", "bootstrap_ci_upper", "valid_bootstrap_draws", "stored_value_matches"])
        writer.writeheader()
        for result in results:
            for metric, info in result["metrics"].items():
                ci = info.get("bootstrap_95ci_percentile") or [None, None]
                check = result["stored_metric_consistency"].get(metric, {})
                writer.writerow({
                    "file": Path(result["file"]).name,
                    "metric": metric,
                    "estimate": info.get("estimate"),
                    "bootstrap_ci_lower": ci[0],
                    "bootstrap_ci_upper": ci[1],
                    "valid_bootstrap_draws": info.get("valid_bootstrap_draws"),
                    "stored_value_matches": check.get("matches_within_1e-10"),
                })
    print("========== SUMMARY ==========")
    print(f"Successful files: {len(results)} / {len(files)}")
    print(f"Failed files: {len(failures)}")
    print(f"Overall status: {output['overall_status']}")
    print(f"JSON report: {args.output}")
    print(f"CSV summary: {csv_path}")
    print("No input experiment files were modified.")
    return 0 if output["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())