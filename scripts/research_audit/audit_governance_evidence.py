#!/usr/bin/env python3
"""Read-only inventory of SPEC-TAC governance evaluation evidence.

Prints metadata and aggregate structure only. It does not modify files, call APIs,
or print raw prompts/responses, evaluator answer keys, or task-level P-Bench scores.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

KEYWORDS = ("governance", "master", "evidence", "p0", "p1", "p2", "p3", "p4",
            "p5", "p6", "p7", "p8", "p9")
EXCLUDE = ("pbench", "answer_key", "evaluator_only", "simulation_cluster_bootstrap")
RECORD_KEYS = {"records", "results", "runs", "evaluations", "items", "observations"}
DIMENSION_KEYS = ("scenario", "scenario_id", "scenario_name", "baseline",
                  "baseline_id", "system", "system_id", "run_id", "replicate")
OUTCOME_KEYS = ("status", "success", "passed", "classification_correct",
                "disclosure_correct", "plan_preserved", "audit_valid",
                "ledger_valid", "reproducible")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def walk(node, path="$"):
    if isinstance(node, dict):
        yield path, node
        for key, value in node.items():
            yield from walk(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from walk(value, f"{path}[{i}]")


def compact_value(value):
    if isinstance(value, (str, int, float, bool)) or value is None:
        s = repr(value)
        return s[:180]
    if isinstance(value, list):
        return f"<list length={len(value)}>"
    if isinstance(value, dict):
        return f"<dict keys={list(value)[:15]}>"
    return f"<{type(value).__name__}>"


def inspect(path: Path):
    print("\n" + "=" * 100)
    print(f"FILE: {path}")
    print(f"BYTES: {path.stat().st_size}")
    print(f"SHA256: {sha256(path)}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"JSON_PARSE: FAILED ({type(exc).__name__}: {exc})")
        return

    print(f"TOP_LEVEL_TYPE: {type(data).__name__}")
    if isinstance(data, dict):
        print(f"TOP_LEVEL_KEYS: {list(data.keys())}")
        for key, value in data.items():
            if key in RECORD_KEYS and isinstance(value, list):
                print(f"ARRAY {key}: length={len(value)}")
                if value and isinstance(value[0], dict):
                    print(f"  first_record_keys={list(value[0].keys())}")
            elif isinstance(value, (str, int, float, bool)) or value is None:
                print(f"  {key}={compact_value(value)}")
    elif isinstance(data, list):
        print(f"TOP_LEVEL_ARRAY_LENGTH: {len(data)}")
        if data and isinstance(data[0], dict):
            print(f"FIRST_RECORD_KEYS: {list(data[0].keys())}")

    nodes = list(walk(data))
    for dim in DIMENSION_KEYS:
        values = []
        for _, obj in nodes:
            if dim in obj:
                value = obj[dim]
                if isinstance(value, (str, int, float, bool)):
                    values.append(str(value))
        unique = sorted(set(values))
        if unique:
            print(f"UNIQUE_{dim.upper()}: {len(unique)} => {unique[:40]}")

    # Summarize likely record arrays without dumping the records.
    for json_path, obj in nodes:
        for key, value in obj.items():
            if key in RECORD_KEYS and isinstance(value, list) and value and all(isinstance(x, dict) for x in value[:min(5, len(value))]):
                print(f"RECORD_ARRAY: {json_path}.{key} length={len(value)}")
                key_counts = Counter()
                for row in value:
                    if isinstance(row, dict):
                        key_counts.update(row.keys())
                print(f"  COMMON_FIELDS: {key_counts.most_common(25)}")
                for outcome_key in OUTCOME_KEYS:
                    vals = [row.get(outcome_key) for row in value if isinstance(row, dict) and outcome_key in row]
                    if vals:
                        counts = Counter(map(str, vals))
                        print(f"  {outcome_key} COUNTS: {dict(counts.most_common(15))}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("artifacts/experiment_results"))
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.exists():
        raise FileNotFoundError(root)

    candidates = []
    for path in root.rglob("*.json"):
        lower = path.name.lower()
        if any(term in lower for term in EXCLUDE):
            continue
        if any(term in lower for term in KEYWORDS):
            candidates.append(path)

    candidates = sorted(set(candidates))
    print("========== SPEC-TAC GOVERNANCE EVIDENCE INVENTORY ==========")
    print(f"Root: {root}")
    print(f"Candidate JSON files: {len(candidates)}")
    print("Safety: aggregate metadata/structure only; no raw prompts or answer keys.")
    for path in candidates:
        inspect(path)
    print("\n========== END INVENTORY ==========")
    print("Read-only: no source files modified; no network/API calls made.")


if __name__ == "__main__":
    main()