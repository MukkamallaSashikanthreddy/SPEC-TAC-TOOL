#!/usr/bin/env python3
"""Read-only profile review of Spearman candidates in a SPEC-TAC P-Bench manifest.

Does not open answer_key.json or evaluator-only score files.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd

DEFAULT_MANIFEST = Path(
    "artifacts/experiment_results/pbench_candidate_manifest_scoring_v2_20261206.json"
)

SURVIVAL_TERMS = re.compile(
    r"\b(survival|survived|surviv(al|or)|time[- ]?to[- ]event|"
    r"censor(ed|ing)?|hazard|mortality|death|progression[- ]?free|"
    r"overall[- ]?survival|follow[- ]?up time)\b",
    re.IGNORECASE,
)
ID_TERMS = re.compile(r"(?:^|_)(id|patient|subject|participant|sample|case|record|person)(?:_|$)", re.I)
TIME_TERMS = re.compile(r"(time|date|duration|days?|months?|years?|follow.?up|survival|event)", re.I)


def short(value: object, limit: int = 320) -> str:
    s = str(value).replace("\r", " ").replace("\n", " ")
    return s if len(s) <= limit else s[: limit - 3] + "..."


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect Spearman candidates without opening evaluator answer keys.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    manifest_path = args.manifest.resolve()
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
    rows = json.loads(manifest_path.read_text(encoding="utf-8"))
    selected = [r for r in rows if r.get("included") and r.get("method_id") == "spearman_correlation"]

    print("========== SPEC-TAC P-BENCH SPEARMAN CANDIDATE REVIEW ==========")
    print(f"Manifest: {manifest_path}")
    print(f"Included Spearman tasks: {len(selected)}")
    print("Safety: answer_key.json and evaluator-only score files are not opened.")
    survival_flag_count = 0
    time_column_flag_count = 0
    unreadable = 0

    for i, task in enumerate(selected, 1):
        task_id = task.get("task_id", "unknown")
        question = str(task.get("question", ""))
        outcome = task.get("outcome_column")
        predictor = task.get("predictor_column")
        dataset_path = (manifest_path.parent / str(task.get("dataset_csv", ""))).resolve()
        context = " ".join([
            question,
            str(outcome or ""),
            str(predictor or ""),
            str(task.get("null_hypothesis", "")),
            str(task.get("alternative_hypothesis", "")),
            str(task.get("reproduction_note", "")),
        ])
        survival_match = bool(SURVIVAL_TERMS.search(context))
        if survival_match:
            survival_flag_count += 1

        print("\n" + "-" * 96)
        print(f"TASK {i}: {task_id}")
        print(f"question: {short(question, 650)}")
        print(f"outcome={outcome!r} | predictor={predictor!r} | alternative={task.get('alternative')!r}")
        print(f"study_design={task.get('study_design')!r} | independent_confirmed={task.get('independent_observations_confirmed')!r}")
        print(f"expected_method={task.get('expected_method')!r} | reference_method={short(task.get('reference_method', ''), 240)}")
        print(f"survival_time_event_keyword_flag={survival_match}")
        if not dataset_path.is_file():
            unreadable += 1
            print(f"DATASET MISSING: {dataset_path}")
            continue

        try:
            frame = pd.read_csv(dataset_path)
        except Exception as exc:
            unreadable += 1
            print(f"DATASET READ ERROR: {type(exc).__name__}: {exc}")
            continue

        print(f"DATASET rows={len(frame)}, columns={len(frame.columns)}")
        missing_cols = [c for c in (outcome, predictor) if c not in frame.columns]
        if missing_cols:
            print(f"REQUIRED COLUMNS MISSING: {missing_cols}")
            continue

        pair = frame[[outcome, predictor]].apply(pd.to_numeric, errors="coerce")
        finite = pair.replace([float("inf"), float("-inf")], pd.NA).dropna()
        print(f"complete_numeric_pairs={len(finite)} | dropped_or_non_numeric={len(frame) - len(finite)}")
        print(f"unique_counts: {outcome}={frame[outcome].nunique(dropna=True)}, {predictor}={frame[predictor].nunique(dropna=True)}")
        if len(finite):
            for col in (outcome, predictor):
                values = pd.to_numeric(frame[col], errors="coerce").dropna()
                print(f"  {col}: min={values.min()}, max={values.max()}, unique={values.nunique()}, sample_values={values.drop_duplicates().head(8).tolist()}")
        suspect_ids = [c for c in frame.columns if ID_TERMS.search(str(c))]
        print(f"possible_identifier_columns={suspect_ids}")
        for col in suspect_ids[:8]:
            s = frame[col].dropna()
            print(f"  identifier {col}: nonmissing={len(s)}, unique={s.nunique()}, duplicates={len(s)-s.nunique()}")
        time_cols = [c for c in frame.columns if TIME_TERMS.search(str(c))]
        if time_cols:
            time_column_flag_count += 1
        print(f"time_or_event_named_columns={time_cols}")
        if survival_match or time_cols:
            print("REVIEW FLAG: manually determine whether observations are censored/time-to-event; ordinary Spearman may be inappropriate.")
        print(f"reproduction_note={short(task.get('reproduction_note', ''), 500)}")

    print("\n========== SUMMARY ==========")
    print(f"Spearman candidates inspected: {len(selected)}")
    print(f"Tasks with survival/time/event keyword flags: {survival_flag_count}")
    print(f"Datasets with time/event-named columns: {time_column_flag_count}")
    print(f"Missing/unreadable datasets: {unreadable}")
    print("Flags are screening aids, not automatic exclusion decisions.")
    print("No source datasets or manifests were modified; no network/API calls made.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())