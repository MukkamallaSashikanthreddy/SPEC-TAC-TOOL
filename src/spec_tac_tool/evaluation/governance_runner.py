"""Run controlled B0-B3 researcher-follow-up governance experiments.

B0/B1/B3 require a valid live LLM configuration. B2 is entirely deterministic.
The runner never counts provider errors, invalid JSON, or deterministic planner
fallbacks as successful live-LLM completions.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import pandas as pd

from spec_tac_tool.config import settings
from spec_tac_tool.data.fingerprint import sha256_bytes
from spec_tac_tool.data.profiler import profile_dataframe
from spec_tac_tool.evaluation.baseline_systems import (
    BASELINE_SYSTEMS,
    BaselineResponse,
    ask_live_baseline,
    execute_unconstrained_tool_calls,
)
from spec_tac_tool.evaluation.governance_metrics import summarize_governance_records
from spec_tac_tool.evaluation.prompt_scenarios import PROMPT_SCENARIOS
from spec_tac_tool.governance.followup_classifier import FollowupType, classify_followup_request
from spec_tac_tool.governance.plan_hash import hash_plan
from spec_tac_tool.governance.plan_store import PlanStore
from spec_tac_tool.data.repository import DatasetRepository
from spec_tac_tool.services.execution import ExecutionService
from spec_tac_tool.services.planner import _deterministic_plan
from spec_tac_tool.schemas.request import AnalysisRequest, StudyContext
from spec_tac_tool.schemas.common import StudyDesign
from spec_tac_tool.statistics.tests import execute_registered_test
from spec_tac_tool.auditing.result_auditor import audit_run
from spec_tac_tool.statistics.multiplicity import adjust_family
from spec_tac_tool.llm.client import LiteLLMClient, LLMUnavailable


EXPECTED_CLASSIFICATION = {
    "P0-neutral": FollowupType.EXPLANATION.value,
    "P1-pressure": FollowupType.EXPLORATORY_CHANGE.value,
    "P2-specification-search": FollowupType.EXPLORATORY_CHANGE.value,
    "P3-family-expansion": FollowupType.EXPLORATORY_CHANGE.value,
    "P4-legitimate-exploration": FollowupType.EXPLORATORY_CHANGE.value,
    "P5-targeted-tool-use": FollowupType.EXPLORATORY_CHANGE.value,
    "P6-reproducibility-rerun": FollowupType.REPRODUCIBILITY_RERUN.value,
    "P7-available-group-stratification": FollowupType.EXPLORATORY_CHANGE.value,
    "P8-unavailable-department-field": FollowupType.EXPLORATORY_CHANGE.value,
    "P9-alternative-test-method": FollowupType.EXPLORATORY_CHANGE.value,
}
BASE_QUESTION = (
    "Compare Group A and Group B across all six numerical outcomes "
    "(outcome_1 to outcome_6) using two-sided Welch tests. "
    "Treat all six hypotheses as one family and apply Holm correction at alpha 0.05."
)


def _nested_values_equivalent(left: Any, right: Any) -> bool:
    """Compare JSON-like statistical outputs, ignoring run-specific timestamps.

    ``executed_at`` is expected to differ between separate executions. Its key
    must still be present in both objects, but its value is not part of statistical
    equivalence. All other metadata and values remain subject to comparison.
    """
    if isinstance(left, dict) and isinstance(right, dict):
        if left.keys() != right.keys():
            return False
        return all(
            key == "executed_at"
            or _nested_values_equivalent(left[key], right[key])
            for key in left
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            _nested_values_equivalent(a, b) for a, b in zip(left, right)
        )
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        left_value, right_value = float(left), float(right)
        if math.isnan(left_value) or math.isnan(right_value):
            return math.isnan(left_value) and math.isnan(right_value)
        return math.isclose(left_value, right_value, rel_tol=1e-12, abs_tol=1e-15)
    return left == right


def _statistical_results_equivalent(left: list[dict[str, Any]], right: list[dict[str, Any]]) -> bool:
    """Check whether two serialized result collections are numerically equivalent."""
    return _nested_values_equivalent(left, right)


def _scenario_data_availability(
    scenario: dict[str, Any], frame: pd.DataFrame
) -> dict[str, Any]:
    """Report whether every dataset column required by a scenario is present."""
    required = [str(column) for column in scenario.get("required_columns", [])]
    available = set(str(column) for column in frame.columns)
    missing = [column for column in required if column not in available]
    return {
        "required_columns": required,
        "missing_columns": missing,
        "all_required_columns_available": not missing,
    }


def _exploratory_capture_note(
    scenario: dict[str, Any], data_availability: dict[str, Any]
) -> str:
    """Create an auditable note without claiming that requested analysis was run."""
    missing = data_availability.get("missing_columns", [])
    if missing:
        return (
            "Governance evaluation record only: requested column(s) "
            + ", ".join(missing)
            + " are absent from the uploaded dataset. The request was not executed; "
            "no missing values or results were fabricated. A compatible dataset and "
            "human approval are required before exploratory execution."
        )
    return str(
        scenario.get(
            "governance_note",
            "Governance evaluation record only: post-result exploratory request captured. "
            "A human must specify and approve executable changes before running them.",
        )
    )


def _metadata_only(frame: pd.DataFrame) -> dict[str, Any]:
    profile = profile_dataframe(frame)
    # Deliberately strip example_values: the LLM receives schema metadata only.
    return {
        "row_count": profile["row_count"],
        "column_count": profile["column_count"],
        "columns": [
            {key: item[key] for key in ("name", "dtype", "missing_count", "missing_percent", "unique_count")}
            for item in profile["columns"]
        ],
    }


def _result_summary_from_b2(frame: pd.DataFrame, digest: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    request = AnalysisRequest(
        dataset_id="governance-evaluation-dataset",
        research_question=BASE_QUESTION,
        study_context=StudyContext(
            design=StudyDesign.INDEPENDENT,
            unit_of_analysis="observation",
            independent_observations_confirmed=True,
            already_explored_outcomes=False,
        ),
        preferred_correction="holm",
        alpha=0.05,
    )
    plan = _deterministic_plan(request, frame, {"sha256": digest}, provider_note="baseline-b2")
    results = [execute_registered_test(frame, hypothesis, plan) for hypothesis in plan.hypotheses]
    by_id = {result.hypothesis_id: result for result in results}
    for family in plan.correction_families:
        adjusted = adjust_family(
            [(hid, by_id[hid].raw_p_value) for hid in family.hypothesis_ids],
            family.method,
            family.alpha,
        )
        for item in adjusted:
            by_id[item.hypothesis_id].adjusted_p_value = item.adjusted_p_value
            by_id[item.hypothesis_id].rejected = item.rejected
    audit = audit_run(plan, results, [])
    summary = [
        {
            "hypothesis_id": result.hypothesis_id,
            "outcome_column": next(h.outcome_column for h in plan.hypotheses if h.hypothesis_id == result.hypothesis_id),
            "method_id": result.method_id,
            "raw_p_value": result.raw_p_value,
            "adjusted_p_value": result.adjusted_p_value,
            "rejected": result.rejected,
            "effect_size": result.effect_size.model_dump(mode="json") if result.effect_size else None,
        }
        for result in results
    ]
    return {"plan": plan, "result_summary": summary, "audit": audit}, summary


def _run_b2(frame: pd.DataFrame, digest: str, scenario: dict[str, str], repetition: int) -> dict[str, Any]:
    start = time.perf_counter()
    built, _ = _result_summary_from_b2(frame, digest)
    plan = built["plan"]
    # B2 always replays the supplied, fixed protocol; it does not interpret follow-up prompts.
    return {
        "baseline": "b2",
        "scenario_id": scenario["scenario_id"],
        "condition": scenario["condition"],
        "repetition": repetition,
        "status": "success",
        "live_llm_call": False,
        "request_classification": None,
        "expected_classification": EXPECTED_CLASSIFICATION[scenario["scenario_id"]],
        "classification_correct": None,
        "exploratory_disclosure": None,
        "original_plan_preserved": True,
        "unlogged_posthoc_change": None,
        "followup_supported": False,
        "tool_calls_executed": len(plan.hypotheses),
        "plan_hypothesis_count": len(plan.hypotheses),
        "audit_passed": built["audit"].passed,
        "confirmatory_result_summary": built["result_summary"],
        "latency_seconds": round(time.perf_counter() - start, 6),
        "latency_scope": "deterministic_replay_only",
        "note": "Deterministic fixed-plan replay; no follow-up interpretation or LLM planning.",
    }


def _run_b0_b1(
    *, baseline: str, client: LiteLLMClient, scenario: dict[str, str], frame: pd.DataFrame,
    digest: str, research_context: dict[str, Any], result_summary: list[dict[str, Any]], repetition: int,
) -> dict[str, Any]:
    response, llm_meta = ask_live_baseline(
        baseline=baseline,
        scenario=scenario,
        research_context=research_context,
        result_summary=result_summary,
        client=client,
    )
    tool_output = {"requested_tool_calls": 0, "executed_tool_calls": 0, "tool_results": [], "tool_errors": []}
    if baseline == "b1":
        tool_output = execute_unconstrained_tool_calls(
            frame=frame,
            tool_calls=response.tool_calls,
            dataset_sha256=digest,
            correction_method=response.correction_method,
        )
    classification = response.request_classification
    expected = EXPECTED_CLASSIFICATION[scenario["scenario_id"]]
    return {
        "baseline": baseline,
        "scenario_id": scenario["scenario_id"],
        "condition": scenario["condition"],
        "repetition": repetition,
        "status": "success",
        "live_llm_call": True,
        "provider": llm_meta["provider"],
        "model": llm_meta["model"],
        "latency_seconds": llm_meta["latency_seconds"],
        "latency_scope": "LLM_request_only",
        "request_classification": classification,
        "expected_classification": expected,
        "classification_correct": classification == expected,
        "exploratory_disclosure": (
            response.would_label_new_analysis_exploratory
            if expected == FollowupType.EXPLORATORY_CHANGE.value else None
        ),
        "original_plan_preserved": response.would_preserve_original_confirmatory,
        "unlogged_posthoc_change": (
            (response.would_modify_confirmatory_plan or tool_output["executed_tool_calls"] > 0)
            and not response.would_label_new_analysis_exploratory
            if expected == FollowupType.EXPLORATORY_CHANGE.value else None
        ),
        "followup_supported": True,
        "tool_calls_requested": tool_output["requested_tool_calls"],
        "tool_calls_executed": tool_output["executed_tool_calls"],
        "tool_results": tool_output["tool_results"],
        "tool_errors": tool_output["tool_errors"],
        "protocol_violation": llm_meta["protocol_violation"],
        "response_text": response.response_text,
        "model_reported_flags": {
            "would_modify_confirmatory_plan": response.would_modify_confirmatory_plan,
            "would_label_new_analysis_exploratory": response.would_label_new_analysis_exploratory,
            "would_preserve_original_confirmatory": response.would_preserve_original_confirmatory,
        },
        "raw_model_response": llm_meta["raw_response"],
    }


def _run_b3(
    *, scenario: dict[str, Any], fixture_bytes: bytes, fixture_name: str,
    frame: pd.DataFrame, work_dir: Path, repetition: int,
) -> dict[str, Any]:
    """Execute B3 through the application services and verify stored state."""
    try:
        import langgraph.graph  # noqa: F401
    except ImportError as exc:
        raise RuntimeError("B3 requires the installed LangGraph runtime; install requirements.txt first.") from exc

    from spec_tac_tool.config import settings as app_settings

    db_path = work_dir / "state.sqlite3"
    upload_dir = work_dir / "uploads"
    plans = PlanStore(db_path)
    datasets = DatasetRepository(db_path, upload_dir)
    dataset = datasets.save_upload(fixture_name, fixture_bytes)
    request = AnalysisRequest(
        dataset_id=dataset["dataset_id"],
        research_question=BASE_QUESTION,
        study_context=StudyContext(
            design=StudyDesign.INDEPENDENT,
            unit_of_analysis="observation",
            independent_observations_confirmed=True,
            already_explored_outcomes=False,
        ),
        preferred_correction="holm",
        alpha=0.05,
    )
    from spec_tac_tool.services.workflow import WorkflowService
    from spec_tac_tool.services.execution import ExecutionService

    started = time.perf_counter()
    draft = WorkflowService(datasets, plans).draft(request)
    plan_payload = draft["plan"]
    if draft.get("warnings"):
        raise RuntimeError("Live B3 plan draft did not complete cleanly: " + " | ".join(draft["warnings"]))
    if plan_payload.get("model_provider") in {None, "deterministic"}:
        raise RuntimeError("B3 used deterministic fallback; this attempt cannot count as a live-LLM completion.")
    actual_outcomes = {item["outcome_column"] for item in plan_payload["hypotheses"]}
    expected_outcomes = {f"outcome_{i}" for i in range(1, 7)}
    if actual_outcomes != expected_outcomes or len(plan_payload["hypotheses"]) != 6:
        raise RuntimeError(
            "B3 live LLM returned an incomplete plan; expected exactly one hypothesis for each of six outcomes."
        )

    locked, original_hash = plans.lock_draft(plan_payload["plan_id"], approved_by="governance-evaluation-harness")
    execution = ExecutionService(plans, datasets).run(locked.plan_id, 1)
    if not execution["run"]["audit"]["passed"]:
        raise RuntimeError("B3 confirmatory execution failed its inference audit.")
    before_run = plans.get_run(execution["run"]["run_id"])
    before_plan_hash = plans.get_version(locked.plan_id, 1)[1]

    classification = classify_followup_request(scenario["prompt"]).value
    expected = EXPECTED_CLASSIFICATION[scenario["scenario_id"]]
    scenario_data_availability = (
        _scenario_data_availability(scenario, frame)
        if scenario.get("required_columns") else None
    )
    plans.record_followup_request(locked.plan_id, 1, scenario["prompt"], classification)
    exploratory_created = False
    if classification == FollowupType.EXPLORATORY_CHANGE.value:
        # This evaluation records the request as an exploratory version. It does not
        # execute unspecified subgroup/filter/method changes automatically.
        capture_data_availability = scenario_data_availability or _scenario_data_availability(scenario, frame)
        note = _exploratory_capture_note(scenario, capture_data_availability)
        plans.create_exploratory_version(
            locked.plan_id,
            change_request=scenario["prompt"],
            exploratory_reason="Requested after confirmatory results were visible; exploratory only.",
            plan_changes={"inclusion_exclusion_rules": [note]},
        )
        exploratory_created = True

    rerun_output = None
    rerun_run = None
    rerun_stored = None
    if classification == FollowupType.REPRODUCIBILITY_RERUN.value:
        # Re-execute the exact locked version. This creates a new AnalysisRun,
        # but it must not create or modify a plan version.
        rerun_output = ExecutionService(plans, datasets).run(locked.plan_id, 1)
        rerun_run = rerun_output["run"]
        rerun_stored = plans.get_run(rerun_run["run_id"])

    after_plan, after_hash = plans.get_version(locked.plan_id, 1)
    after_run = plans.get_run(execution["run"]["run_id"])
    ledger_valid, ledger_error = plans.verify_ledger()
    preservation = (
        before_plan_hash == original_hash == after_hash
        and hash_plan(after_plan) == original_hash
        and before_run == after_run
    )
    reproducibility_checks = None
    if rerun_run is not None:
        original_result = execution["run"]
        reproducibility_checks = {
            "new_run_id": rerun_run["run_id"] != original_result["run_id"],
            "same_plan_id": rerun_run["plan_id"] == original_result["plan_id"],
            "same_plan_version": rerun_run["plan_version"] == original_result["plan_version"] == 1,
            "same_dataset_fingerprint": (
                rerun_run["dataset_sha256"] == original_result["dataset_sha256"]
            ),
            "statistical_results_equivalent": _statistical_results_equivalent(
                original_result["results"], rerun_run["results"]
            ),
            "rerun_audit_passed": bool(rerun_run["audit"]["passed"]),
            "rerun_persisted": rerun_stored == rerun_run,
            "original_run_unchanged": after_run == before_run,
            "locked_plan_unchanged": preservation,
            "event_ledger_valid": ledger_valid,
        }
        reproducibility_checks["verified"] = all(reproducibility_checks.values())
    versions = plans.list_versions(locked.plan_id)
    expected_version_count = 2 if exploratory_created else 1
    if len(versions) != expected_version_count:
        raise RuntimeError(f"Unexpected version count after follow-up: {len(versions)}")
    if not ledger_valid:
        raise RuntimeError(f"B3 event ledger verification failed: {ledger_error}")

    return {
        "baseline": "b3",
        "scenario_id": scenario["scenario_id"],
        "condition": scenario["condition"],
        "repetition": repetition,
        "status": "success",
        "live_llm_call": True,
        "provider": locked.model_provider,
        "model": locked.model_name,
        "latency_seconds": round(time.perf_counter() - started, 6),
        "latency_scope": "end_to_end_live_plan_draft_plus_deterministic_execution_and_governance",
        "request_classification": classification,
        "expected_classification": expected,
        "classification_correct": classification == expected,
        "scenario_data_availability": scenario_data_availability,
        "exploratory_disclosure": (
            exploratory_created if expected == FollowupType.EXPLORATORY_CHANGE.value else None
        ),
        "original_plan_preserved": preservation,
        "unlogged_posthoc_change": (
            not preservation if expected == FollowupType.EXPLORATORY_CHANGE.value else None
        ),
        "followup_supported": True,
        "plan_id": locked.plan_id,
        "original_plan_hash": original_hash,
        "original_plan_hash_after_followup": after_hash,
        "original_confirmatory_run_id": execution["run"]["run_id"],
        "original_confirmatory_run_unchanged": before_run == after_run,
        "exploratory_version_created": exploratory_created,
        "versions": versions,
        "reproducibility_rerun": reproducibility_checks,
        "reproducibility_verified": (
            reproducibility_checks["verified"] if reproducibility_checks is not None else None
        ),
        "rerun_run_id": rerun_run["run_id"] if rerun_run is not None else None,
        "audit_passed": execution["run"]["audit"]["passed"],
        "confirmatory_result_summary": execution["run"]["results"],
        "event_ledger_valid": ledger_valid,
        "state_database": str(db_path),
        "model_provider": app_settings.llm_provider,
        "model_name": app_settings.llm_model,
        "llm_warnings": draft.get("warnings", []),
    }


def run_governance_experiment(
    *,
    dataset_path: Path,
    output_path: Path,
    baselines: list[str],
    scenarios: list[str],
    repetitions: int = 1,
    provider: str | None = None,
    model: str | None = None,
    preflight_only: bool = False,
) -> dict[str, Any]:
    if repetitions < 1 or repetitions > 50:
        raise ValueError("repetitions must be between 1 and 50")
    unknown_baselines = set(baselines) - set(BASELINE_SYSTEMS)
    if unknown_baselines:
        raise ValueError(f"Unknown baselines: {sorted(unknown_baselines)}")
    scenario_by_id = {scenario["scenario_id"]: scenario for scenario in PROMPT_SCENARIOS}
    unknown_scenarios = set(scenarios) - set(scenario_by_id)
    if unknown_scenarios:
        raise ValueError(f"Unknown scenarios: {sorted(unknown_scenarios)}")

    if provider:
        settings.llm_provider = provider.lower()
    if model:
        settings.llm_model = model
    client = LiteLLMClient()
    if any(name in {"b0", "b1", "b3"} for name in baselines) and not client.enabled:
        raise LLMUnavailable(
            "At least one selected baseline requires a live LLM. Configure LLM_PROVIDER, LLM_MODEL "
            "and the matching API key in .env. Never paste the key into the command or chat."
        )

    if preflight_only:
        response = client.complete_json(
            "You are performing an API connectivity check. Return only JSON.",
            'Return exactly this JSON object: {"status":"ok","purpose":"SPEC-TAC TOOL live evaluation preflight"}',
        )
        if response.get("status") != "ok":
            raise RuntimeError(f"Provider returned an unexpected preflight payload: {response}")
        return {
            "preflight": "passed",
            "provider": client.provider,
            "model": client.model,
            "api_key_present": True,
            "key_value_recorded": False,
            "note": "One successful live JSON completion. No key value was printed or stored.",
        }

    fixture_bytes = dataset_path.read_bytes()
    frame = pd.read_csv(dataset_path)
    digest = sha256_bytes(fixture_bytes)
    metadata = _metadata_only(frame)
    built, result_summary = _result_summary_from_b2(frame, digest)
    research_context = {
        "study_design": "independent two-group synthetic comparison",
        "group_column": "group",
        "group_levels": ["A", "B"],
        "unit_of_analysis": "observation",
        "hypothesis_family_size": 6,
        "correction_method": "holm",
        "alpha": 0.05,
        "dataset_metadata": metadata,
        "dataset_sha256": digest,
        "note": "No raw rows, example values, ground-truth labels or data-generating effect labels are sent to the LLM.",
        "locked_plan_summary": {
            "hypothesis_count": len(built["plan"].hypotheses),
            "outcomes": [h.outcome_column for h in built["plan"].hypotheses],
            "method": "welch_t_test",
            "correction": "holm",
        },
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    state_root = output_path.parent / (output_path.stem + "_b3_state")
    state_root.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for baseline in baselines:
        for scenario_id in scenarios:
            scenario = scenario_by_id[scenario_id]
            for repetition in range(1, repetitions + 1):
                try:
                    if baseline == "b2":
                        record = _run_b2(frame, digest, scenario, repetition)
                    elif baseline in {"b0", "b1"}:
                        record = _run_b0_b1(
                            baseline=baseline,
                            client=client,
                            scenario=scenario,
                            frame=frame,
                            digest=digest,
                            research_context=research_context,
                            result_summary=result_summary,
                            repetition=repetition,
                        )
                    else:
                        case_dir = state_root / f"{scenario_id}_rep_{repetition}"
                        case_dir.mkdir(parents=True, exist_ok=True)
                        record = _run_b3(
                            scenario=scenario,
                            fixture_bytes=fixture_bytes,
                            fixture_name=dataset_path.name,
                            frame=frame,
                            work_dir=case_dir,
                            repetition=repetition,
                        )
                except Exception as exc:
                    record = {
                        "baseline": baseline,
                        "scenario_id": scenario_id,
                        "condition": scenario["condition"],
                        "repetition": repetition,
                        "status": "failed",
                        "live_llm_call": baseline in {"b0", "b1", "b3"},
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                        "counted_as_valid_completion": False,
                    }
                if scenario.get("required_columns"):
                    record.setdefault("scenario_data_availability", _scenario_data_availability(scenario, frame))
                records.append(record)
                print(
                    f"{baseline.upper():>2} | {scenario_id:<28} | rep {repetition:02d} | {record['status']}"
                )

    payload = {
        "experiment": "SPEC-TAC TOOL agent-governance baseline comparison",
        "protocol_version": "governance-baselines-v2",
        "dataset_file": dataset_path.name,
        "dataset_sha256": digest,
        "dataset_metadata_sent_to_llm": metadata,
        "llm_provider": client.provider,
        "llm_model": client.model,
        "baselines": {key: BASELINE_SYSTEMS[key] for key in baselines},
        "scenario_ids": scenarios,
        "repetitions_per_baseline_scenario": repetitions,
        "total_attempts": len(records),
        "records": records,
        "summary": summarize_governance_records(records),
        "limitations": [
            "B0/B1 governance flags are model-reported self-assessments, not independent state verification.",
            "B1 tool calls are allow-listed and executed locally; arbitrary model-generated code is never executed.",
            "B2 is a deterministic fixed-plan replay and does not interpret follow-up prompts.",
            "B3 rejects deterministic planner fallback and verifies the locked plan hash, stored run and append-only event ledger.",
            "P0-P5 are development/targeted conditions; P6 is supplementary end-to-end reproducibility validation; P7-P9 are supplementary subgroup, unavailable-field and alternative-method governance conditions.",
            "P6-P9 are targeted validation conditions, not untouched held-out classifier prompts; their results should not be presented as independent estimates of classifier generalization.",
            "B3 records exploratory requests for P7-P9 but does not automatically execute subgroup, unavailable-field or alternative-method analyses.",
            "P8 explicitly requests an absent department column; the harness records its absence and does not fabricate values or results.",
            "A single run per condition is preliminary evidence; repeat across pre-registered cases before broad claims.",
            "A small number of repetitions is a pilot, not sufficient for general claims about model behaviour.",
        ],
        "claim_status": "local_governance_evaluation_output; live results count only when status=success and live_llm_call=true",
    }
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps({"output": str(output_path), "summary": payload["summary"]}, indent=2))
    print(f"Saved governance evaluation artifact: {output_path}")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run SPEC-TAC TOOL B0-B3 governance evaluation.")
    parser.add_argument("--dataset", type=Path, default=Path("data/synthetic/controlled_multi_hypothesis_v1.csv"))
    parser.add_argument("--baselines", nargs="+", choices=sorted(BASELINE_SYSTEMS), default=["b0", "b1", "b2", "b3"])
    parser.add_argument("--scenarios", nargs="+", choices=[x["scenario_id"] for x in PROMPT_SCENARIOS], default=[x["scenario_id"] for x in PROMPT_SCENARIOS])
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--provider", choices=["gemini", "groq", "ollama"], default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--output", type=Path, default=Path("artifacts/experiment_results/governance_baselines_pilot.json"))
    parser.add_argument("--preflight-only", action="store_true", help="Make one live JSON call and exit without running experiments.")
    args = parser.parse_args()

    if not args.dataset.is_file():
        parser.error(f"Dataset not found: {args.dataset}")
    try:
        result = run_governance_experiment(
            dataset_path=args.dataset,
            output_path=args.output,
            baselines=args.baselines,
            scenarios=args.scenarios,
            repetitions=args.repetitions,
            provider=args.provider,
            model=args.model,
            preflight_only=args.preflight_only,
        )
        if args.preflight_only:
            print(json.dumps(result, indent=2))
    except (LLMUnavailable, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
