#!/usr/bin/env python3
"""Read-only inspection of included Welch tasks in a SPEC-TAC P-Bench manifest.

This script never opens answer_key.json or evaluator-only score files. It prints
only task/manifest metadata and basic dataset structure for methodological review.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
import pandas as pd


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("artifacts/experiment_results/pbench_candidate_manifest_scoring_v2_20261206.json"),
    )
    args = parser.parse_args()
    manifest_path = args.manifest.resolve()
    if not manifest_path.is_file():
        print(f"ERROR: manifest not found: {manifest_path}", file=sys.stderr)
        return 2
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, list):
        print("ERROR: manifest root must be a JSON list", file=sys.stderr)
        return 2

    tasks = [t for t in manifest if t.get("included") and t.get("method_id") == "welch_t_test"]
    print("========== SPEC-TAC P-BENCH WELCH TASK REVIEW ==========")
    print(f"Manifest: {manifest_path}")
    print(f"Included Welch tasks: {len(tasks)}")
    print("Safety: answer_key.json and evaluator-only score files are not opened.\n")

    for i, task in enumerate(tasks, 1):
        print("-" * 88)
        print(f"TASK {i}: {task.get('task_id')}")
        for key in (
            "question", "dataset_csv", "outcome_column", "group_column", "group_a", "group_b",
            "alternative", "study_design", "independent_observations_confirmed", "expected_method",
            "reference_method", "reproduction_note", "null_hypothesis", "alternative_hypothesis",
        ):
            print(f"{key}: {task.get(key)!r}")

        dataset_path = (manifest_path.parent / str(task.get("dataset_csv", ""))).resolve()
        if not dataset_path.is_file():
            print(f"DATASET: MISSING ({dataset_path})")
            continue
        try:
            frame = pd.read_csv(dataset_path)
            print(f"DATASET: rows={len(frame)}, columns={len(frame.columns)}, path={dataset_path}")
            outcome = task.get("outcome_column")
            group = task.get("group_column")
            if outcome not in frame.columns:
                print(f"OUTCOME: column missing; available={list(frame.columns)}")
                continue
            y = pd.to_numeric(frame[outcome], errors="coerce")
            observed = y.dropna()
            print(f"OUTCOME numeric nonmissing={len(observed)}, missing_or_non_numeric={int(y.isna().sum())}, unique={observed.nunique()}")
            if observed.nunique() <= 12:
                counts = observed.value_counts(dropna=False).sort_index().to_dict()
                print(f"OUTCOME value_counts={counts}")
            if group and group in frame.columns:
                print(f"GROUP value_counts={frame[group].astype(str).value_counts(dropna=False).to_dict()}")
                for label in (task.get("group_a"), task.get("group_b")):
                    mask = frame[group].astype(str) == str(label)
                    vals = y.loc[mask].dropna()
                    print(f"GROUP {label!r}: n={len(vals)}, mean={float(vals.mean()) if len(vals) else None}, sd={float(vals.std(ddof=1)) if len(vals)>1 else None}, unique={vals.nunique()}")
            else:
                print(f"GROUP: missing column; available={list(frame.columns)}")
            possible_ids = [c for c in frame.columns if any(token in c.lower() for token in ("id", "patient", "subject", "person", "participant", "cluster"))]
            if possible_ids:
                print(f"POSSIBLE_IDENTIFIER_COLUMNS={possible_ids}")
                for col in possible_ids[:5]:
                    nonnull = frame[col].dropna()
                    print(f"IDENTIFIER {col!r}: nonmissing={len(nonnull)}, unique={nonnull.nunique()}, duplicated_nonmissing={int(nonnull.duplicated().sum())}")
            else:
                print("POSSIBLE_IDENTIFIER_COLUMNS=[]")
        except Exception as exc:
            print(f"DATASET ERROR: {type(exc).__name__}: {exc}")

    print("\n========== END REVIEW ==========")
    print("Read-only: no files modified; no network/API calls; no evaluator answer keys opened.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())