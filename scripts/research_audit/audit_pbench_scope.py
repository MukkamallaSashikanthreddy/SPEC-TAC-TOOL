#!/usr/bin/env python3
"""Read-only audit of SPEC-TAC P-Bench candidate manifest(s) and aggregate summaries.

The script deliberately does NOT open answer_key.json files or evaluator-only
per-task score detail CSVs. It prints counts and aggregate-only diagnostics.
Run from the repository root:
    python audit_pbench_scope.py
Optional:
    python audit_pbench_scope.py --manifest path/to/candidate_manifest.json
"""
from __future__ import annotations
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

REQUIRED = {"task_id", "dataset_csv", "question", "method_id", "outcome_column", "expected_method"}
SKIP_PARTS = {".git", ".venv", "site-packages", "__pycache__"}


def safe_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def discover_manifests(root: Path) -> list[Path]:
    candidates: set[Path] = set()
    roots = [root / "data" / "external" / "pbench_candidate_datasets",
             root / "artifacts" / "experiment_results",
             root / "src" / "spec_tac_tool" / "evaluation"]
    for base in roots:
        if not base.exists():
            continue
        for path in base.rglob("*.json"):
            if any(part in SKIP_PARTS for part in path.parts):
                continue
            # Candidate manifests are typically named as such; also inspect JSON
            # files under the dedicated candidate data folder for schema match.
            if "manifest" not in path.name.lower() and "candidate" not in path.name.lower() and "pbench" not in path.name.lower():
                continue
            data = safe_json(path)
            if isinstance(data, list) and data and isinstance(data[0], dict) and (REQUIRED & set(data[0])):
                candidates.add(path)
    return sorted(candidates)


def count_binary_outcomes(manifest_path: Path, tasks: list[dict[str, Any]]) -> tuple[int, int, int]:
    """Return (checked Welch outcomes, binary Welch outcomes, unreadable/missing)."""
    try:
        import pandas as pd
    except Exception:
        return 0, 0, 0
    checked = binary = failed = 0
    for task in tasks:
        if not task.get("included", False) or task.get("method_id") != "welch_t_test":
            continue
        dataset = (manifest_path.parent / str(task.get("dataset_csv", ""))).resolve()
        column = task.get("outcome_column")
        if not dataset.is_file() or not column:
            failed += 1
            continue
        try:
            uniq: set[str] = set()
            for chunk in pd.read_csv(dataset, usecols=[column], chunksize=100_000):
                vals = chunk[column].dropna().astype(str).unique().tolist()
                uniq.update(vals)
                if len(uniq) > 2:
                    break
            checked += 1
            if len(uniq) <= 2:
                binary += 1
        except Exception:
            failed += 1
    return checked, binary, failed


def audit_manifest(path: Path) -> None:
    payload = safe_json(path)
    if not isinstance(payload, list):
        print(f"MANIFEST INVALID: {path}")
        return
    tasks = [x for x in payload if isinstance(x, dict)]
    ids = [str(x.get("task_id", "")) for x in tasks if x.get("task_id") is not None]
    dup_ids = len(ids) - len(set(ids))
    missing_required = sum(bool(REQUIRED - set(x)) for x in tasks)
    included = [x for x in tasks if x.get("included", False)]
    methods = Counter(str(x.get("method_id", "<missing>")) for x in included)
    expected = Counter(str(x.get("expected_method", "<missing>")) for x in included)
    alternatives = Counter(str(x.get("alternative", "<missing/default two-sided>")) for x in included)
    missing_independence = sum("independent_observations_confirmed" not in x for x in included)
    false_independence = sum(x.get("independent_observations_confirmed") is False for x in included)
    missing_design = sum(not x.get("study_design") for x in included)
    method_mismatch = sum(x.get("method_id") != x.get("expected_method") for x in included)
    missing_reference_procedure = sum(not x.get("reference_method") for x in included)
    missing_reproduction_note = sum(not x.get("reproduction_note") for x in included)
    survival_keyword = sum(bool(re.search(r"surviv|censor|hazard|time.to.event", " ".join(str(x.get(k, "")) for k in ("question", "outcome_column", "null_hypothesis", "alternative_hypothesis")), re.I)) for x in included)
    checked, binary_welch, failed_binary_scan = count_binary_outcomes(path, included)
    unique_dataset_paths = len({str(x.get("dataset_csv", "")) for x in included})

    print("\n" + "=" * 78)
    print(f"MANIFEST: {path}")
    print(f"sha256: {__import__('hashlib').sha256(path.read_bytes()).hexdigest()}")
    print(f"rows={len(tasks)} | included={len(included)} | excluded={len(tasks)-len(included)} | duplicate_task_ids={dup_ids}")
    print(f"rows_missing_required_fields={missing_required} | included_unique_dataset_paths={unique_dataset_paths}")
    print(f"included_methods={dict(methods)}")
    print(f"included_expected_methods={dict(expected)}")
    print(f"included_alternatives={dict(alternatives)}")
    print(f"method_id_vs_expected_method_mismatches={method_mismatch}")
    print(f"missing_explicit_independence_flag={missing_independence} | explicitly_false_independence={false_independence}")
    print(f"missing_study_design={missing_design}")
    print(f"missing_reference_method_description={missing_reference_procedure} | missing_reproduction_note={missing_reproduction_note}")
    print(f"potential_survival_or_censoring_keyword_matches={survival_keyword}")
    print(f"Welch outcomes inspected={checked} | Welch outcomes with <=2 observed values={binary_welch} | unreadable/missing outcome scans={failed_binary_scan}")
    print("NOTE: binary-outcome and survival-keyword counts are screening flags, not automatic exclusion decisions.")


def flatten_aggregate(obj: Any, prefix: str = "") -> list[tuple[str, Any]]:
    rows: list[tuple[str, Any]] = []
    if isinstance(obj, dict):
        for key, val in obj.items():
            # Skip per-task or detailed payload collections entirely.
            if str(key).lower() in {"results", "tasks", "details", "per_task", "task_results", "records", "items"}:
                continue
            name = f"{prefix}.{key}" if prefix else str(key)
            if isinstance(val, (dict, list)):
                rows.extend(flatten_aggregate(val, name))
            elif isinstance(val, (int, float, bool)) or val is None:
                rows.append((name, val))
            elif isinstance(val, str) and len(val) < 160:
                rows.append((name, val))
    elif isinstance(obj, list) and len(obj) <= 20:
        for i, val in enumerate(obj):
            rows.extend(flatten_aggregate(val, f"{prefix}[{i}]"))
    return rows


def audit_aggregate_summaries(root: Path) -> None:
    base = root / "artifacts" / "experiment_results"
    if not base.exists():
        return
    files = sorted(p for p in base.glob("*pbench*summary*.json")
                   if "evaluator_only" not in p.name.lower() and "details" not in p.name.lower())
    print("\n" + "=" * 78)
    print("AGGREGATE-ONLY P-BENCH SCORE SUMMARIES")
    if not files:
        print("No aggregate summary JSON matched artifacts/experiment_results/*pbench*summary*.json")
        return
    for path in files:
        data = safe_json(path)
        print(f"\nFILE: {path.name} | bytes={path.stat().st_size} | sha256={__import__('hashlib').sha256(path.read_bytes()).hexdigest()}")
        rows = flatten_aggregate(data)
        for key, val in rows[:100]:
            print(f"  {key} = {val}")
        if len(rows) > 100:
            print(f"  ... {len(rows)-100} additional aggregate fields omitted")


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only P-Bench scope and aggregate-summary audit")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--manifest", type=Path, help="Optional exact candidate manifest path")
    args = parser.parse_args()
    root = args.root.resolve()
    manifests = [args.manifest.resolve()] if args.manifest else discover_manifests(root)
    print("========== SPEC-TAC P-BENCH SCOPE AUDIT ==========")
    print(f"Repository root: {root}")
    print("Safety: does not open answer_key.json or evaluator-only per-task score CSVs.")
    if not manifests:
        print("No candidate manifest discovered in expected directories.")
        print("Locate it with: Get-ChildItem data,artifacts -Recurse -File | Where-Object { $_.Name -match 'pbench|manifest' } | Select-Object -ExpandProperty FullName")
        audit_aggregate_summaries(root)
        return 2
    for path in manifests:
        if path.is_file():
            audit_manifest(path)
        else:
            print(f"MANIFEST NOT FOUND: {path}")
    audit_aggregate_summaries(root)
    print("\n========== END AUDIT ==========")
    print("Read-only: no files changed; no API calls made; evaluator-only files were not opened.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())