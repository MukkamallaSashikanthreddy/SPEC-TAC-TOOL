from __future__ import annotations
import argparse
import json
from pathlib import Path
import pandas as pd
from spec_tac_tool.schemas.analysis_plan import AnalysisPlan, HypothesisSpec, CorrectionFamily
from spec_tac_tool.schemas.common import PlanStatus, StudyDesign, CorrectionMethod
from spec_tac_tool.statistics.tests import execute_registered_test
from spec_tac_tool.data.fingerprint import sha256_file

REQUIRED = {"task_id", "dataset_csv", "question", "method_id", "outcome_column", "expected_method"}


def run_manifest(manifest_path: Path) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, list):
        raise ValueError("P-Bench manifest must be a JSON array of mapped task objects.")
    results, excluded = [], []
    for task in manifest:
        missing = REQUIRED - set(task)
        if missing:
            excluded.append({"task_id": task.get("task_id", "unknown"), "reason": f"Missing manifest fields: {sorted(missing)}"})
            continue
        if not task.get("included", False):
            excluded.append({"task_id": task["task_id"], "reason": task.get("exclusion_reason", "Not marked included in supported subset manifest.")})
            continue
        method = task["method_id"]
        try:
            path = (manifest_path.parent / task["dataset_csv"]).resolve()
            frame = pd.read_csv(path)
            digest = sha256_file(path)
            hypothesis = HypothesisSpec(
                hypothesis_id="H1", null_hypothesis=task.get("null_hypothesis", "No effect."),
                alternative_hypothesis=task.get("alternative_hypothesis", "An effect exists."),
                outcome_column=task["outcome_column"], method_id=method,
                group_column=task.get("group_column"), group_a=task.get("group_a"), group_b=task.get("group_b"),
                pair_id_column=task.get("pair_id_column"), predictor_column=task.get("predictor_column"),
                alternative=task.get("alternative", "two-sided"), family_id="F1")
            plan = AnalysisPlan(
                plan_id=f"pbench-{task['task_id']}", dataset_id=f"pbench-{task['task_id']}", dataset_sha256=digest,
                research_question=task["question"], normalized_question=task["question"],
                study_design=StudyDesign(task.get("study_design", "independent")),
                independent_observations_confirmed=task.get("independent_observations_confirmed", True),
                hypotheses=[hypothesis], correction_families=[CorrectionFamily(family_id="F1", hypothesis_ids=["H1"],
                method=CorrectionMethod.NONE, rationale="Single-hypothesis P-Bench item; no family adjustment required.")],
                status=PlanStatus.LOCKED, model_provider="pbench-manifest", model_name="deterministic-runner")
            observed = execute_registered_test(frame, hypothesis, plan)
            expected_method = task["expected_method"]
            decision = None
            if task.get("expected_decision") is not None:
                decision = bool(observed.raw_p_value <= task.get("alpha", 0.05)) == bool(task["expected_decision"])
            p_error = abs(observed.raw_p_value - float(task["expected_p_value"])) if task.get("expected_p_value") is not None else None
            results.append({"task_id": task["task_id"], "expected_method": expected_method,
                            "observed_method": method, "method_mapping_match": method == expected_method,
                            "raw_p_value": observed.raw_p_value, "expected_p_value": task.get("expected_p_value"),
                            "absolute_p_error": p_error, "decision_match": decision,
                            "reference_method": task.get("reference_method", "not specified"),
                            "reproduction_note": task.get("reproduction_note", "")})
        except Exception as exc:
            excluded.append({"task_id": task.get("task_id"), "reason": f"Execution failed: {type(exc).__name__}: {exc}"})
    return {"evaluated_count": len(results), "excluded_count": len(excluded), "results": results,
            "excluded": excluded,
            "scope_note": "Only explicitly mapped tasks are evaluated. This is not an assertion that all 425 P-Bench tasks were reproduced."}


def main():
    parser = argparse.ArgumentParser(description="Run a SPEC-TAC TOOL supported-subset P-Bench manifest.")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, default=Path("artifacts/experiment_results/pbench_results.json"))
    args = parser.parse_args()
    result = run_manifest(args.manifest)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in {"results", "excluded"}}, indent=2))
    print(f"Saved: {args.output}")


if __name__ == "__main__":
    main()
