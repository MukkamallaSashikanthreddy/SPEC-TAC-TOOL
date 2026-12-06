#!/usr/bin/env python3
"""Read-only focused inspection of the consolidated SPEC-TAC governance summary.

Only aggregate summary fields and selected artifact metadata are printed.
Raw prompts, model responses, evaluator keys and task-level P-Bench details
are intentionally excluded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

DEFAULT = Path("artifacts/experiment_results/master_evidence_20261206/governance_master_summary.json")
AGGREGATE_KEYS = [
    "generated_at_utc", "project", "experiment", "purpose", "dataset_sha256",
    "selected_primary_artifact_count", "record_count", "successful_records",
    "failed_records", "scenario_record_counts", "baseline_record_counts",
    "validation", "summaries_by_evidence_group_and_baseline",
    "summaries_by_scenario_and_baseline",
    "descriptive_summaries_by_baseline_all_selected_scenarios",
    "b1_tool_use_summary", "b3_scenario_verification",
    "p8_stored_governance_note_verification", "interpretation_guardrails",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def print_value(value: Any, indent: int = 0, depth: int = 0) -> None:
    pad = " " * indent
    if depth >= 6:
        print(pad + f"<nested {type(value).__name__} omitted>")
    elif isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, (dict, list)):
                print(pad + f"{key}:")
                print_value(item, indent + 2, depth + 1)
            else:
                print(pad + f"{key}: {item!r}")
    elif isinstance(value, list):
        print(pad + f"items={len(value)}")
        for index, item in enumerate(value[:30]):
            if isinstance(item, (dict, list)):
                print(pad + f"- [{index}]")
                print_value(item, indent + 2, depth + 1)
            else:
                print(pad + f"- {item!r}")
        if len(value) > 30:
            print(pad + f"... {len(value) - 30} additional items omitted")
    else:
        print(pad + repr(value))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", type=Path, default=DEFAULT)
    args = parser.parse_args()
    path = args.summary.resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Governance master summary not found: {path}")

    raw = path.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected the governance master summary to be a JSON object.")

    print("========== SPEC-TAC GOVERNANCE MASTER SUMMARY REVIEW ==========")
    print(f"FILE: {path}")
    print(f"BYTES: {len(raw)}")
    print(f"SHA256: {hashlib.sha256(raw).hexdigest()}")
    print(f"TOP_LEVEL_KEYS: {list(data.keys())}")

    for key in AGGREGATE_KEYS:
        if key not in data:
            print(f"\nMISSING_FIELD: {key}")
            continue
        print(f"\n--- {key} ---")
        print_value(data[key], indent=0)

    # Cross-check the top-level record arithmetic.
    total = data.get("record_count")
    succeeded = data.get("successful_records")
    failed = data.get("failed_records")
    if all(isinstance(x, int) for x in (total, succeeded, failed)):
        print("\n--- TOP_LEVEL_COUNT_CHECK ---")
        print(f"successful + failed == total: {succeeded + failed == total}")
        print(f"successful={succeeded}; failed={failed}; total={total}")

    # Check whether baseline/scenario record-count totals reconcile, when possible.
    for key in ("scenario_record_counts", "baseline_record_counts"):
        obj = data.get(key)
        if isinstance(obj, dict):
            numeric = [v for v in obj.values() if isinstance(v, (int, float))]
            if len(numeric) == len(obj):
                print(f"{key} sum={sum(numeric)}; matches_record_count={sum(numeric) == total}")

    print("\nSafety: aggregate summary fields only; no raw prompts/responses or answer keys printed.")
    print("Read-only: no files modified; no network/API calls.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())