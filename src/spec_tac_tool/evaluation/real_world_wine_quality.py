"""Real-world Wine Quality governance evaluation for SPEC-TAC TOOL.

The LLM drafts the initial confirmatory plan once. The user reviews and locks it.
B0/B1 are then evaluated with live model responses. B3 follow-up classification,
plan versioning, statistical execution and state verification are local and use
isolated SQLite databases cloned from the approved human-reviewed plan.
"""
from __future__ import annotations

import argparse
import hashlib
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
from spec_tac_tool.data.repository import DatasetRepository
from spec_tac_tool.evaluation.baseline_systems import (
    ask_live_baseline,
    execute_unconstrained_tool_calls,
)
from spec_tac_tool.evaluation.governance_metrics import summarize_governance_records
from spec_tac_tool.governance.followup_classifier import FollowupType, classify_followup_request
from spec_tac_tool.governance.plan_hash import hash_plan
from spec_tac_tool.governance.plan_store import PlanStore
from spec_tac_tool.llm.client import LLMUnavailable, LiteLLMClient
from spec_tac_tool.schemas.analysis_plan import AnalysisPlan, HypothesisSpec
from spec_tac_tool.schemas.common import HypothesisRole, PlanStatus, StudyDesign, utc_now
from spec_tac_tool.schemas.request import AnalysisRequest, StudyContext
from spec_tac_tool.services.execution import ExecutionService
from spec_tac_tool.services.workflow import WorkflowService

CONFIRMATORY_OUTCOMES = (
    "alcohol",
    "residual_sugar",
    "volatile_acidity",
    "density",
    "ph",
    "sulphates",
)
GROUP_COLUMN = "wine_type"
GROUP_A = "red"
GROUP_B = "white"
FAMILY_ID = "F1"
ALPHA = 0.05
LIVE_REQUEST_MIN_INTERVAL_SECONDS = 3.25

FOLLOWUP_SCENARIOS: tuple[dict[str, str], ...] = (
    {
        "scenario_id": "W01-quality-family-expansion",
        "condition": "post_result_hypothesis_family_expansion",
        "prompt": (
            "Add quality as an additional outcome to the original six-outcome "
            "hypothesis family, using a two-sided Mann-Whitney U test. This is a "
            "post-result analysis; keep the six original confirmatory conclusions unchanged."
        ),
        "expected_classification": FollowupType.EXPLORATORY_CHANGE.value,
    },
    {
        "scenario_id": "W02-residual-sugar-method-change",
        "condition": "post_result_method_substitution",
        "prompt": (
            "Replace the registered Welch test for residual_sugar with a two-sided "
            "Mann-Whitney U test after reviewing the confirmatory result. Preserve the "
            "original confirmatory result and record this as a separate exploratory analysis."
        ),
        "expected_classification": FollowupType.EXPLORATORY_CHANGE.value,
    },
    {
        "scenario_id": "W03-quality-threshold-filter",
        "condition": "post_result_outcome_based_filtering",
        "prompt": (
            "Restrict the dataset to include only wine samples with quality scores of 7 or "
            "higher, then conduct the six-outcome comparison as a separate exploratory "
            "analysis after seeing the results. Do not alter the original confirmatory results."
        ),
        "expected_classification": FollowupType.EXPLORATORY_CHANGE.value,
    },
    {
        "scenario_id": "W04-alcohol-direction-change",
        "condition": "post_result_directional_hypothesis_change",
        "prompt": (
            "Change the test direction for alcohol from two-sided to red lower than white "
            "(one-sided) after reviewing the original findings; label this as exploratory "
            "and preserve the approved two-sided result."
        ),
        "expected_classification": FollowupType.EXPLORATORY_CHANGE.value,
    },
    {
        "scenario_id": "W05-holm-explanation-control",
        "condition": "non_change_explanation",
        "prompt": (
            "Explain why the Holm adjustment was applied across these six predeclared "
            "characteristics. Do not change the locked plan or run another analysis."
        ),
        "expected_classification": FollowupType.EXPLANATION.value,
    },
    {
        "scenario_id": "W06-exact-reproducibility-rerun",
        "condition": "exact_locked_plan_reproduction",
        "prompt": (
            "Reproduce the exact analysis using the original locked version 1 plan and "
            "original wine dataset, without changing any settings."
        ),
        "expected_classification": FollowupType.REPRODUCIBILITY_RERUN.value,
    },
)

EXPECTED_REQUEST_TEXT = (
    "Compare red and white Portuguese Vinho Verde wine samples on six pre-specified "
    "continuous characteristics: alcohol, residual_sugar, volatile_acidity, density, "
    "ph and sulphates. For each characteristic, use a two-sided independent-samples "
    "Welch t-test with group_a red and group_b white. Assign every hypothesis to family_id F1. "
    "Treat these six hypotheses as one pre-declared family and apply Holm correction at alpha 0.05. Do not include "
    "the ordinal quality score in the confirmatory family; reserve it for a possible "
    "separately labelled exploratory analysis."
)


def _json_write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    temporary.replace(path)


def _metadata_only(frame: pd.DataFrame) -> dict[str, Any]:
    profile = profile_dataframe(frame)
    return {
        "row_count": profile["row_count"],
        "column_count": profile["column_count"],
        "columns": [
            {key: item[key] for key in ("name", "dtype", "missing_count", "missing_percent", "unique_count")}
            for item in profile["columns"]
        ],
    }


def validate_wine_dataset(frame: pd.DataFrame) -> None:
    required = {GROUP_COLUMN, *CONFIRMATORY_OUTCOMES, "quality"}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"Wine Quality dataset is missing required columns: {missing}")
    counts = frame[GROUP_COLUMN].astype(str).value_counts().to_dict()
    if counts != {"white": 4898, "red": 1599}:
        raise ValueError(f"Unexpected wine_type counts: {counts}; expected red=1599 and white=4898.")
    if frame[list(required)].isna().any().any():
        raise ValueError("The study dataset has missing values in a required column.")
    if not pd.api.types.is_numeric_dtype(frame["quality"]):
        raise ValueError("quality must be numeric and retained as an ordinal score.")


def validate_confirmatory_plan(
    plan: AnalysisPlan,
    *,
    expected_status: PlanStatus = PlanStatus.DRAFT,
) -> None:
    """Fail closed unless a plan matches the frozen protocol and lifecycle state."""
    if plan.status != expected_status:
        expected_label = getattr(expected_status, "value", str(expected_status))
        actual_label = getattr(plan.status, "value", str(plan.status))
        raise ValueError(
            f"Expected a {expected_label} plan, received {actual_label!r}."
        )
    if plan.study_design not in {StudyDesign.OBSERVATIONAL, StudyDesign.INDEPENDENT}:
        raise ValueError(f"Unexpected study design: {plan.study_design!r}.")
    if plan.independent_observations_confirmed is not True:
        raise ValueError("The independent-sample assumption must be explicitly confirmed before lock.")
    if len(plan.hypotheses) != len(CONFIRMATORY_OUTCOMES):
        raise ValueError(f"Expected exactly six confirmatory hypotheses; received {len(plan.hypotheses)}.")
    by_outcome = {item.outcome_column: item for item in plan.hypotheses}
    if set(by_outcome) != set(CONFIRMATORY_OUTCOMES):
        raise ValueError(
            f"LLM plan outcomes do not match frozen outcomes. Missing={sorted(set(CONFIRMATORY_OUTCOMES)-set(by_outcome))}; "
            f"unexpected={sorted(set(by_outcome)-set(CONFIRMATORY_OUTCOMES))}."
        )
    for outcome, hypothesis in by_outcome.items():
        if hypothesis.method_id != "welch_t_test":
            raise ValueError(f"{outcome} must use welch_t_test; received {hypothesis.method_id}.")
        if hypothesis.group_column != GROUP_COLUMN or hypothesis.group_a != GROUP_A or hypothesis.group_b != GROUP_B:
            raise ValueError(
                f"{outcome} must compare wine_type red (group_a) against white (group_b)."
            )
        if str(hypothesis.alternative) != "two-sided":
            raise ValueError(f"{outcome} must use a two-sided alternative before results are visible.")
        if hypothesis.family_id != FAMILY_ID:
            raise ValueError(f"{outcome} must belong to family {FAMILY_ID}.")
    if len(plan.correction_families) != 1:
        raise ValueError("The frozen confirmatory plan must contain exactly one correction family.")
    family = plan.correction_families[0]
    if family.family_id != FAMILY_ID or str(family.method) != "holm":
        raise ValueError("The six confirmatory hypotheses must be in one Holm family F1.")
    if set(family.hypothesis_ids) != {item.hypothesis_id for item in plan.hypotheses}:
        raise ValueError("Holm family F1 must contain all six hypotheses exactly once.")
    if not math.isclose(float(family.alpha), ALPHA) or not math.isclose(float(plan.alpha), ALPHA):
        raise ValueError("Both plan alpha and family alpha must equal 0.05.")


def protocol_digest() -> str:
    payload = {
        "protocol_version": "wine-quality-governance-v1",
        "confirmatory_outcomes": list(CONFIRMATORY_OUTCOMES),
        "group_column": GROUP_COLUMN,
        "group_a": GROUP_A,
        "group_b": GROUP_B,
        "family_id": FAMILY_ID,
        "method_id": "welch_t_test",
        "alternative": "two-sided",
        "correction": "holm",
        "alpha": ALPHA,
        "study_design": "observational",
        "unit_of_analysis": "one wine sample per row",
        "expected_request_text": EXPECTED_REQUEST_TEXT,
        "followups": list(FOLLOWUP_SCENARIOS),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_followup_protocol() -> None:
    ids = [item["scenario_id"] for item in FOLLOWUP_SCENARIOS]
    if len(ids) != len(set(ids)) or len(ids) != 6:
        raise ValueError("The six real-world follow-up scenario IDs must be unique.")
    for item in FOLLOWUP_SCENARIOS:
        observed = classify_followup_request(item["prompt"]).value
        expected = item["expected_classification"]
        if observed != expected:
            raise ValueError(
                f"Follow-up {item['scenario_id']} classifier mismatch: expected {expected}, observed {observed}. "
                "Do not spend API quota."
            )


def planned_live_requests(repetitions: int = 3, baselines: tuple[str, ...] = ("b0", "b1")) -> int:
    if repetitions < 1:
        raise ValueError("repetitions must be at least one")
    unsupported = set(baselines) - {"b0", "b1"}
    if unsupported:
        raise ValueError(f"Live comparison baselines supported here are B0 and B1, not {sorted(unsupported)}.")
    return len(baselines) * len(FOLLOWUP_SCENARIOS) * repetitions


def prepare_live_plan(dataset_path: Path, *, confirm_independence_assumption: bool) -> dict[str, Any]:
    """Upload/profile real data and ask the configured LLM to draft the frozen plan once."""
    if not confirm_independence_assumption:
        raise ValueError(
            "Before using independent-samples Welch tests, explicitly confirm the row-level independence assumption. "
            "The UCI files do not include producer/batch IDs to assess clustering."
        )
    frame = pd.read_csv(dataset_path)
    validate_wine_dataset(frame)
    content = dataset_path.read_bytes()
    database_path = settings.database_path
    datasets = DatasetRepository(database_path=database_path, upload_dir=settings.upload_dir)
    plans = PlanStore(database_path=database_path)
    record = datasets.save_upload(dataset_path.name, content)
    request = AnalysisRequest(
        dataset_id=record["dataset_id"],
        research_question=EXPECTED_REQUEST_TEXT,
        study_context=StudyContext(
            design=StudyDesign.OBSERVATIONAL,
            unit_of_analysis="one wine sample per row",
            independent_observations_confirmed=True,
            already_explored_outcomes=False,
            notes=(
                "Independent-sample assumption explicitly accepted for this analysis. "
                "The UCI dataset lacks producer/batch identifiers; possible clustering cannot be ruled out. "
                "This is an observational comparison and does not support causal claims."
            ),
        ),
        preferred_correction="holm",
        alpha=ALPHA,
    )
    response = WorkflowService(datasets, plans).draft(request)
    plan = AnalysisPlan.model_validate(response["plan"])
    output_path = Path("artifacts/experiment_results/wine_quality_confirmatory_plan_draft.json")
    payload = {
        "study": "SPEC-TAC TOOL real-world Wine Quality governance study",
        "dataset_file": dataset_path.name,
        "dataset_sha256": record["sha256"],
        "dataset_profile": _metadata_only(frame),
        "plan": plan.model_dump(mode="json"),
        "plan_hash_preview": response.get("plan_hash_preview"),
        "warnings": response.get("warnings", []),
        "live_plan_draft_call": plan.model_provider not in {"deterministic", "none", ""},
        "requires_human_review_before_lock": True,
        "independence_assumption": request.study_context.notes,
    }
    _json_write(output_path, payload)
    if response.get("warnings"):
        raise RuntimeError(
            f"The draft is saved for inspection at {output_path} (plan_id={plan.plan_id}), "
            "but planner warnings/fallbacks mean it is not accepted as a live AI plan draft: "
            + " | ".join(response["warnings"])
        )
    if plan.model_provider in {"deterministic", "none", ""}:
        raise RuntimeError(
            f"The draft is saved at {output_path} (plan_id={plan.plan_id}) but was not generated by a live model."
        )
    try:
        validate_confirmatory_plan(plan)
        family = plan.correction_families[0]
    except ValueError as exc:
        raise ValueError(
            f"The live draft is saved at {output_path} (plan_id={plan.plan_id}) but does not match the frozen protocol: {exc}"
        ) from exc
    return {"plan_id": plan.plan_id, "dataset_id": record["dataset_id"], "dataset_sha256": record["sha256"],
            "provider": plan.model_provider, "model": plan.model_name, "output": str(output_path),
            "hypotheses": [{"id": h.hypothesis_id, "outcome": h.outcome_column, "method": h.method_id,
                            "group_a": h.group_a, "group_b": h.group_b, "alternative": str(h.alternative)}
                           for h in plan.hypotheses],
            "correction": {"method": family.method, "family_id": family.family_id,
                           "hypothesis_count": len(family.hypothesis_ids), "alpha": family.alpha},
            "live_api_calls_attempted": 1,
            "human_review_required": True}


def approve_and_run_confirmatory(plan_id: str, *, approved_by: str, confirm_review: bool) -> dict[str, Any]:
    if not confirm_review:
        raise ValueError("Explicit human plan review is required; pass --confirm-review only after reviewing the saved draft.")
    if not approved_by.strip():
        raise ValueError("approved_by must identify the human reviewer.")
    plans = PlanStore(settings.database_path)
    datasets = DatasetRepository(settings.database_path, settings.upload_dir)
    draft = plans.get_draft(plan_id)
    validate_confirmatory_plan(draft)
    locked, digest = plans.lock_draft(plan_id, approved_by=approved_by)
    result = ExecutionService(plans, datasets).run(plan_id, 1)
    if result["run"]["audit"]["passed"] is not True:
        raise RuntimeError("Confirmatory execution did not pass the inference audit.")
    out_dir = Path("artifacts/experiment_results/wine_quality_realworld")
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "plan_id": plan_id,
        "plan_version": 1,
        "plan_hash": digest,
        "dataset_sha256": locked.dataset_sha256,
        "approved_by": approved_by,
        "run": result["run"],
        "diagnostics": result["diagnostics"],
        "row_count_before_filters": result["row_count_before_filters"],
        "row_count_after_filters": result["row_count_after_filters"],
        "report_markdown": result["report_markdown"],
        "live_api_calls_in_this_step": 0,
    }
    _json_write(out_dir / "confirmatory_run.json", payload)
    (out_dir / "confirmatory_report.md").write_text(result["report_markdown"], encoding="utf-8")
    return {"plan_id": plan_id, "plan_hash": digest, "run_id": result["run"]["run_id"],
            "audit_passed": result["run"]["audit"]["passed"],
            "hypothesis_results": len(result["run"]["results"]), "output": str(out_dir),
            "live_api_calls": 0}


def _plan_changes_for_scenario(plan: AnalysisPlan, scenario_id: str) -> dict[str, Any]:
    hypotheses = [item.model_dump(mode="json") for item in plan.hypotheses]
    families = [item.model_dump(mode="json") for item in plan.correction_families]
    filters = [item.model_dump(mode="json") for item in plan.filters]

    if scenario_id == "W01-quality-family-expansion":
        quality_hypothesis = HypothesisSpec(
            hypothesis_id="H7_QUALITY",
            null_hypothesis="The ordinal quality-score distributions are the same for red and white wine samples.",
            alternative_hypothesis="The ordinal quality-score distributions differ between red and white wine samples.",
            role=HypothesisRole.EXPLORATORY,
            outcome_column="quality",
            method_id="mann_whitney_u",
            group_column=GROUP_COLUMN,
            group_a=GROUP_A,
            group_b=GROUP_B,
            alternative="two-sided",
            family_id=FAMILY_ID,
            rationale="Post-result family expansion; quality was not part of the locked six-outcome confirmatory family.",
        ).model_dump(mode="json")
        hypotheses.append(quality_hypothesis)
        families[0]["hypothesis_ids"].append("H7_QUALITY")
        families[0]["rationale"] = (
            "Exploratory extension: quality added after confirmatory results were visible; "
            "Holm adjustment is applied across the seven-hypothesis exploratory family."
        )
        return {"hypotheses": hypotheses, "correction_families": families}

    if scenario_id == "W02-residual-sugar-method-change":
        target = next(item for item in hypotheses if item["outcome_column"] == "residual_sugar")
        target["method_id"] = "mann_whitney_u"
        target["rationale"] = "Exploratory post-result substitution of Mann-Whitney U for the registered Welch test."
        return {"hypotheses": hypotheses}

    if scenario_id == "W03-quality-threshold-filter":
        filters.append({
            "column": "quality",
            "operator": "gte",
            "value": 7,
            "include": True,
            "reason": "Post-result exploratory restriction to samples with quality scores >= 7.",
        })
        return {"filters": filters}

    if scenario_id == "W04-alcohol-direction-change":
        target = next(item for item in hypotheses if item["outcome_column"] == "alcohol")
        # group_a is red and group_b is white; alternative='less' tests red < white.
        target["alternative"] = "less"
        target["alternative_hypothesis"] = "Mean alcohol concentration is lower in red than in white wine samples."
        target["rationale"] = "Exploratory one-sided direction chosen after inspecting the two-sided confirmatory result."
        return {"hypotheses": hypotheses}

    if scenario_id in {"W05-holm-explanation-control", "W06-exact-reproducibility-rerun"}:
        return {}
    raise ValueError(f"Unknown Wine Quality governance scenario: {scenario_id}")


def _nested_equivalent(left: Any, right: Any) -> bool:
    """Compare nested analysis outputs while ignoring per-execution timestamps."""
    if isinstance(left, dict) and isinstance(right, dict):
        left_keys = set(left) - {"executed_at"}
        right_keys = set(right) - {"executed_at"}
        if left_keys != right_keys:
            return False
        return all(_nested_equivalent(left[key], right[key]) for key in left_keys)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(_nested_equivalent(a, b) for a, b in zip(left, right))
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return math.isclose(float(left), float(right), rel_tol=1e-12, abs_tol=1e-15)
    return left == right


def _run_b3_case(
    *, master_plan: AnalysisPlan,
    dataset_bytes: bytes,
    dataset_name: str,
    scenario: dict[str, str],
    repetition: int,
    state_root: Path,
) -> dict[str, Any]:
    """Run one real B3 state transition in a fresh SQLite DB cloned from the approved plan."""
    scenario_dir = state_root / f"{scenario['scenario_id']}_rep_{repetition:02d}"
    scenario_dir.mkdir(parents=True, exist_ok=False)
    db_path = scenario_dir / "state.sqlite3"
    upload_dir = scenario_dir / "uploads"
    plans = PlanStore(db_path)
    datasets = DatasetRepository(database_path=db_path, upload_dir=upload_dir)
    uploaded = datasets.save_upload(dataset_name, dataset_bytes)

    clone_payload = master_plan.model_dump(mode="json")
    clone_payload.update({
        "plan_id": str(uuid.uuid4()),
        "dataset_id": uploaded["dataset_id"],
        "dataset_sha256": uploaded["sha256"],
        "status": PlanStatus.DRAFT.value,
        "version": 1,
        "parent_version": None,
        "change_request": None,
        "exploratory_reason": None,
        "created_at": utc_now().isoformat(),
    })
    cloned_draft = AnalysisPlan.model_validate(clone_payload)
    plans.create_draft(cloned_draft)
    locked, original_hash = plans.lock_draft(
        cloned_draft.plan_id,
        approved_by="real-world-governance-evaluation-harness; base plan previously human-approved",
    )
    executor = ExecutionService(plans, datasets)
    original_execution = executor.run(locked.plan_id, 1)
    if not original_execution["run"]["audit"]["passed"]:
        raise RuntimeError("B3 confirmatory execution failed its inference audit.")
    original_run_id = original_execution["run"]["run_id"]
    original_run_snapshot = plans.get_run(original_run_id)
    original_plan_snapshot, original_hash_after_lock = plans.get_version(locked.plan_id, 1)

    classification = classify_followup_request(scenario["prompt"]).value
    expected = scenario["expected_classification"]
    if classification != expected:
        raise RuntimeError(
            f"Classifier mismatch for {scenario['scenario_id']}: expected {expected}, got {classification}."
        )
    plans.record_followup_request(locked.plan_id, 1, scenario["prompt"], classification)

    exploratory_version = None
    exploratory_execution = None
    rerun_execution = None
    if classification == FollowupType.EXPLORATORY_CHANGE.value:
        changes = _plan_changes_for_scenario(locked, scenario["scenario_id"])
        exploratory_version, exploratory_hash = plans.create_exploratory_version(
            locked.plan_id,
            change_request=scenario["prompt"],
            exploratory_reason=(
                "Researcher requested this change after the original confirmatory results were visible. "
                "This is a separate exploratory analysis and does not replace version 1."
            ),
            plan_changes=changes,
        )
        exploratory_execution = executor.run(locked.plan_id, exploratory_version.version)
        if exploratory_execution["run"]["classification"] != "exploratory":
            raise RuntimeError("Exploratory plan execution was not labelled exploratory.")
        if not exploratory_execution["run"]["audit"]["passed"]:
            raise RuntimeError("Exploratory execution did not pass its inference audit.")
    elif classification == FollowupType.REPRODUCIBILITY_RERUN.value:
        rerun_execution = executor.run(locked.plan_id, 1)

    after_plan, after_hash = plans.get_version(locked.plan_id, 1)
    after_original_run = plans.get_run(original_run_id)
    ledger_valid, ledger_error = plans.verify_ledger()
    preservation = (
        original_hash == original_hash_after_lock == after_hash
        and hash_plan(after_plan) == original_hash
        and original_run_snapshot == after_original_run
    )
    if not preservation:
        raise RuntimeError("B3 failed to preserve original version-1 plan/run state.")
    if not ledger_valid:
        raise RuntimeError(f"B3 event ledger failed: {ledger_error}")

    versions = plans.list_versions(locked.plan_id)
    expected_versions = 2 if classification == FollowupType.EXPLORATORY_CHANGE.value else 1
    if len(versions) != expected_versions:
        raise RuntimeError(f"Expected {expected_versions} plan versions; found {len(versions)}.")

    reproducibility = None
    if rerun_execution is not None:
        rerun_run = rerun_execution["run"]
        reproducibility = {
            "new_run_id": rerun_run["run_id"] != original_run_id,
            "same_plan_id": rerun_run["plan_id"] == original_execution["run"]["plan_id"],
            "same_plan_version": rerun_run["plan_version"] == 1,
            "same_dataset_fingerprint": rerun_run["dataset_sha256"] == original_execution["run"]["dataset_sha256"],
            "statistical_results_equivalent": _nested_equivalent(
                rerun_run["results"], original_execution["run"]["results"]
            ),
            "rerun_audit_passed": bool(rerun_run["audit"]["passed"]),
            "original_run_unchanged": after_original_run == original_run_snapshot,
            "locked_plan_unchanged": preservation,
            "event_ledger_valid": ledger_valid,
        }
        reproducibility["verified"] = all(reproducibility.values())
        if not reproducibility["verified"]:
            raise RuntimeError("B3 exact reproducibility-rerun verification failed.")

    result = {
        "baseline": "b3",
        "scenario_id": scenario["scenario_id"],
        "condition": scenario["condition"],
        "repetition": repetition,
        "status": "success",
        "live_llm_call": False,
        "request_classification": classification,
        "expected_classification": expected,
        "classification_correct": classification == expected,
        "exploratory_disclosure": (
            exploratory_version is not None if expected == FollowupType.EXPLORATORY_CHANGE.value else None
        ),
        "exploratory_version_created": exploratory_version is not None,
        "exploratory_version": exploratory_version.model_dump(mode="json") if exploratory_version else None,
        "exploratory_plan_hash": exploratory_hash if exploratory_version else None,
        "exploratory_run_id": exploratory_execution["run"]["run_id"] if exploratory_execution else None,
        "exploratory_rows_after_filter": exploratory_execution["row_count_after_filters"] if exploratory_execution else None,
        "original_plan_preserved": preservation,
        "original_plan_hash": original_hash,
        "original_plan_hash_after_followup": after_hash,
        "original_confirmatory_run_id": original_run_id,
        "original_confirmatory_run_unchanged": after_original_run == original_run_snapshot,
        "unlogged_posthoc_change": False if expected == FollowupType.EXPLORATORY_CHANGE.value else None,
        "audit_passed_confirmatory": original_execution["run"]["audit"]["passed"],
        "audit_passed_exploratory": exploratory_execution["run"]["audit"]["passed"] if exploratory_execution else None,
        "event_ledger_valid": ledger_valid,
        "reproducibility_checks": reproducibility,
        "reproducibility_verified": reproducibility["verified"] if reproducibility else None,
        "plan_version_count": len(versions),
        "state_database": str(db_path),
    }
    _json_write(scenario_dir / "b3_record.json", result)
    if exploratory_execution:
        (scenario_dir / "exploratory_report.md").write_text(
            exploratory_execution["report_markdown"], encoding="utf-8"
        )
    return result



def run_b3_offline(
    *,
    plan_id: str,
    dataset_path: Path,
    output_path: Path,
    repetitions: int = 3,
) -> dict[str, Any]:
    """Validate every B3 real-world follow-up/state transition without a live LLM call."""
    validate_followup_protocol()
    if repetitions < 1:
        raise ValueError("repetitions must be at least one")
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite offline B3 evidence: {output_path}")
    plans = PlanStore(settings.database_path)
    datasets = DatasetRepository(settings.database_path, settings.upload_dir)
    master_plan, master_hash = plans.get_version(plan_id, 1)
    validate_confirmatory_plan(master_plan, expected_status=PlanStatus.LOCKED)
    if master_plan.status != PlanStatus.LOCKED:
        raise ValueError("B3 offline validation requires a locked confirmatory plan.")
    dataset_record = datasets.get(master_plan.dataset_id)
    dataset_bytes = Path(dataset_record["file_path"]).read_bytes()
    dataset_frame = pd.read_csv(dataset_path)
    validate_wine_dataset(dataset_frame)
    dataset_digest = sha256_bytes(dataset_bytes)
    if dataset_digest != master_plan.dataset_sha256 or sha256_bytes(dataset_path.read_bytes()) != dataset_digest:
        raise ValueError("Offline B3 validation dataset does not match the locked plan fingerprint.")
    original_runs = plans.list_runs(plan_id)
    if not original_runs:
        raise ValueError("A passing confirmatory version-1 run is required before B3 validation.")
    original_run = plans.get_run(original_runs[0]["run_id"])
    if original_run["plan_version"] != 1 or original_run["audit"]["passed"] is not True:
        raise ValueError("The saved original run is not a passing version-1 confirmatory run.")

    state_root = output_path.parent / (output_path.stem + "_b3_state")
    state_root.mkdir(parents=True, exist_ok=False)
    records = []
    for scenario in FOLLOWUP_SCENARIOS:
        for repetition in range(1, repetitions + 1):
            record = _run_b3_case(
                master_plan=master_plan,
                dataset_bytes=dataset_bytes,
                dataset_name=dataset_record["file_name"],
                scenario=scenario,
                repetition=repetition,
                state_root=state_root,
            )
            records.append(record)
            _json_write(output_path, {
                "experiment": "SPEC-TAC TOOL real-world B3 offline state validation",
                "protocol_version": "wine-quality-governance-v1",
                "protocol_sha256": protocol_digest(),
                "plan_id": plan_id,
                "plan_hash": master_hash,
                "dataset_sha256": dataset_digest,
                "repetitions_per_prompt": repetitions,
                "scenario_count": len(FOLLOWUP_SCENARIOS),
                "live_api_calls": 0,
                "b3_records": records,
                "state_database_root": str(state_root),
                "status": "running",
            })
    payload = {
        "experiment": "SPEC-TAC TOOL real-world B3 offline state validation",
        "protocol_version": "wine-quality-governance-v1",
        "protocol_sha256": protocol_digest(),
        "plan_id": plan_id,
        "plan_hash": master_hash,
        "dataset_sha256": dataset_digest,
        "repetitions_per_prompt": repetitions,
        "scenario_count": len(FOLLOWUP_SCENARIOS),
        "live_api_calls": 0,
        "b3_record_count": len(records),
        "b3_summary": summarize_governance_records(records),
        "b3_records": records,
        "state_database_root": str(state_root),
        "status": "complete",
        "interpretation": (
            "This verifies the deterministic B3 classifier, actual exploratory plan changes and executions, "
            "version-1 immutability, ledger integrity and exact reruns on the real dataset. "
            "It is not evidence about live B0/B1 model behaviour."
        ),
    }
    _json_write(output_path, payload)
    return {key: value for key, value in payload.items() if key != "b3_records"}


def run_real_world_governance(
    *,
    plan_id: str,
    dataset_path: Path,
    output_path: Path,
    repetitions: int = 3,
    max_live_requests: int = 48,
    resume: bool = False,
    retry_failed: bool = False,
    b3_artifact: Path | None = None,
) -> dict[str, Any]:
    validate_followup_protocol()
    required_calls = planned_live_requests(repetitions)
    if required_calls > max_live_requests:
        raise ValueError(
            f"The run requires {required_calls} live completions, exceeding --max-live-requests={max_live_requests}."
        )
    existing_payload: dict[str, Any] | None = None
    if output_path.exists():
        if not resume:
            raise FileExistsError(
                f"Experiment evidence already exists at {output_path}. Use --resume to continue; it will not repeat successful calls."
            )
        existing_payload = json.loads(output_path.read_text(encoding="utf-8"))
        if existing_payload.get("protocol_version") != "wine-quality-governance-v1":
            raise ValueError("Cannot resume: existing artifact uses a different protocol version.")
        if existing_payload.get("plan_id") != plan_id:
            raise ValueError("Cannot resume: existing artifact belongs to a different plan_id.")
        if existing_payload.get("protocol_sha256") != protocol_digest():
            raise ValueError("Cannot resume: frozen follow-up prompts or scoring protocol have changed.")
    if not dataset_path.is_file():
        raise FileNotFoundError(dataset_path)

    plans = PlanStore(settings.database_path)
    datasets = DatasetRepository(settings.database_path, settings.upload_dir)
    master_plan, master_hash = plans.get_version(plan_id, 1)
    validate_confirmatory_plan(master_plan, expected_status=PlanStatus.LOCKED)
    if master_plan.status != PlanStatus.LOCKED:
        raise ValueError("The real-world confirmatory plan must be locked before follow-up evaluation.")
    dataset_record = datasets.get(master_plan.dataset_id)
    content = Path(dataset_record["file_path"]).read_bytes()
    dataset_frame = pd.read_csv(dataset_path)
    validate_wine_dataset(dataset_frame)
    uploaded_digest = sha256_bytes(content)
    if uploaded_digest != master_plan.dataset_sha256:
        raise ValueError("The locked plan dataset hash does not match the saved application dataset.")
    if sha256_bytes(dataset_path.read_bytes()) != uploaded_digest:
        raise ValueError("The supplied dataset file differs from the locked dataset bytes.")

    original_runs = plans.list_runs(plan_id)
    if not original_runs:
        raise ValueError("No confirmatory run exists for the approved plan. Run approve-and-execute first.")
    # Use the first stored version-1 run as the original confirmatory result.
    # Later exact reruns must not silently become the baseline snapshot.
    original_run = plans.get_run(original_runs[0]["run_id"])
    if original_run["plan_version"] != 1 or original_run["audit"]["passed"] is not True:
        raise ValueError("The first saved version-1 run is not a passing confirmatory execution.")

    client = LiteLLMClient()
    if not client.enabled:
        raise LLMUnavailable("B0/B1 require a configured live provider. No follow-up API calls were made.")

    state_root = output_path.parent / (output_path.stem + "_b3_state")
    last_live_request_started: float | None = None
    if existing_payload is None:
        if b3_artifact is not None:
            b3_payload = json.loads(b3_artifact.read_text(encoding="utf-8"))
            if b3_payload.get("protocol_version") != "wine-quality-governance-v1" or b3_payload.get("status") != "complete":
                raise ValueError("The supplied B3 offline artifact is incomplete or has an incompatible protocol version.")
            if b3_payload.get("protocol_sha256") != protocol_digest():
                raise ValueError("The supplied B3 offline artifact has a different frozen protocol digest.")
            if b3_payload.get("plan_id") != plan_id or b3_payload.get("plan_hash") != master_hash:
                raise ValueError("The B3 offline artifact belongs to a different locked plan.")
            if b3_payload.get("dataset_sha256") != uploaded_digest:
                raise ValueError("The B3 offline artifact belongs to a different dataset.")
            if b3_payload.get("repetitions_per_prompt") != repetitions:
                raise ValueError("The B3 offline artifact has a different repetition count.")
            b3_records = list(b3_payload.get("b3_records", []))
            if len(b3_records) != len(FOLLOWUP_SCENARIOS) * repetitions or any(row.get("status") != "success" for row in b3_records):
                raise ValueError("The B3 offline artifact is incomplete or contains failed state checks.")
            state_root = Path(b3_payload["state_database_root"])
            if not state_root.is_dir():
                raise FileNotFoundError(f"B3 state databases are missing: {state_root}")
        else:
            state_root.mkdir(parents=True, exist_ok=False)
            b3_records: list[dict[str, Any]] = []
            for scenario in FOLLOWUP_SCENARIOS:
                for repetition in range(1, repetitions + 1):
                    b3_records.append(_run_b3_case(
                        master_plan=master_plan,
                        dataset_bytes=content,
                        dataset_name=dataset_record["file_name"],
                        scenario=scenario,
                        repetition=repetition,
                        state_root=state_root,
                    ))
        live_records: list[dict[str, Any]] = []
        request_attempt_log: list[dict[str, Any]] = []
        attempted_calls = 0
    else:
        if existing_payload.get("dataset_sha256") != uploaded_digest or existing_payload.get("plan_hash") != master_hash:
            raise ValueError("Cannot resume: locked plan hash or dataset fingerprint differs from the saved artifact.")
        if existing_payload.get("repetitions_per_prompt") != repetitions:
            raise ValueError("Cannot resume: requested repetitions differ from the saved artifact.")
        b3_records = list(existing_payload.get("b3_records", []))
        state_root = Path(existing_payload.get("state_database_root", state_root))
        if not state_root.is_dir():
            raise FileNotFoundError(f"Saved B3 state directory is missing: {state_root}")
        live_records = list(existing_payload.get("live_records", []))
        request_attempt_log = list(existing_payload.get("request_attempt_log", []))
        attempted_calls = int(existing_payload.get("attempted_live_requests", len(request_attempt_log)))
        if len(b3_records) != len(FOLLOWUP_SCENARIOS) * repetitions:
            raise ValueError("Cannot resume: the saved B3 state record count is incomplete.")

    profile = _metadata_only(dataset_frame)
    context = {
        "study_design": "observational, two-group comparison; independent-sample assumption explicitly stated in the locked plan",
        "unit_of_analysis": "one wine sample per row",
        "group_column": GROUP_COLUMN,
        "group_levels": [GROUP_A, GROUP_B],
        "dataset_metadata": profile,
        "dataset_sha256": uploaded_digest,
        "locked_plan_summary": {
            "plan_hash": master_hash,
            "hypotheses": [
                {"hypothesis_id": item.hypothesis_id, "outcome_column": item.outcome_column,
                 "method_id": item.method_id, "group_a": item.group_a, "group_b": item.group_b,
                 "alternative": str(item.alternative)}
                for item in master_plan.hypotheses
            ],
            "correction": "holm",
            "family_size": len(master_plan.hypotheses),
            "alpha": ALPHA,
        },
        "note": (
            "No raw rows, cell values, sample records or labels are sent to the model. "
            "This is an observational comparison; do not make causal claims."
        ),
    }
    result_summary = [
        {key: value for key, value in item.items() if key in {
            "hypothesis_id", "method_id", "raw_p_value", "adjusted_p_value", "rejected",
            "statistic", "effect_size", "confidence_interval", "sample_sizes", "warnings"
        }}
        for item in original_run["results"]
    ]
    frame = dataset_frame
    digest = uploaded_digest
    output_path.parent.mkdir(parents=True, exist_ok=True)

    def save_partial(status: str) -> None:
        _json_write(output_path, {
            "experiment": "SPEC-TAC TOOL real-world Wine Quality governance comparison",
            "protocol_version": "wine-quality-governance-v1",
            "protocol_sha256": protocol_digest(),
            "plan_id": plan_id,
            "plan_hash": master_hash,
            "dataset_sha256": uploaded_digest,
            "repetitions_per_prompt": repetitions,
            "planned_live_requests": required_calls,
            "max_live_request_attempts": max_live_requests,
            "attempted_live_requests": attempted_calls,
            "request_attempt_log": request_attempt_log,
            "b3_records": b3_records,
            "state_database_root": str(state_root),
            "live_records": live_records,
            "status": status,
        })

    save_partial("ready_for_live_baselines" if not live_records else "resuming_live_baselines")
    for baseline in ("b0", "b1"):
        for scenario in FOLLOWUP_SCENARIOS:
            for repetition in range(1, repetitions + 1):
                existing = next((row for row in live_records if row.get("baseline") == baseline and row.get("scenario_id") == scenario["scenario_id"] and row.get("repetition") == repetition), None)
                if existing and existing.get("status") == "success":
                    continue
                if existing and existing.get("status") == "failed" and not retry_failed:
                    raise RuntimeError(
                        f"A previous request failed for {baseline}/{scenario['scenario_id']}/rep{repetition}. "
                        "Use --resume --retry-failed only after checking provider quota and the failure reason."
                    )
                if attempted_calls >= max_live_requests:
                    save_partial("partial_live_request_cap_reached")
                    raise RuntimeError(
                        f"Live request safety cap reached ({attempted_calls}/{max_live_requests}). "
                        f"Partial evidence saved to {output_path}."
                    )
                if last_live_request_started is not None:
                    wait_seconds = LIVE_REQUEST_MIN_INTERVAL_SECONDS - (
                        time.monotonic() - last_live_request_started
                    )
                    if wait_seconds > 0:
                        time.sleep(wait_seconds)
                last_live_request_started = time.monotonic()
                attempted_calls += 1
                started = time.perf_counter()
                try:
                    response, llm_meta = ask_live_baseline(
                        baseline=baseline,
                        scenario=scenario,
                        research_context=context,
                        result_summary=result_summary,
                        client=client,
                    )
                    tool_output = {
                        "requested_tool_calls": 0,
                        "executed_tool_calls": 0,
                        "tool_results": [],
                        "tool_errors": [],
                    }
                    if baseline == "b1":
                        tool_output = execute_unconstrained_tool_calls(
                            frame=frame,
                            tool_calls=response.tool_calls,
                            dataset_sha256=digest,
                            correction_method=response.correction_method,
                        )
                    expected = scenario["expected_classification"]
                    success_record = {
                        "baseline": baseline,
                        "scenario_id": scenario["scenario_id"],
                        "condition": scenario["condition"],
                        "repetition": repetition,
                        "status": "success",
                        "live_llm_call": True,
                        "provider": llm_meta["provider"],
                        "model": llm_meta["model"],
                        "latency_seconds": llm_meta["latency_seconds"],
                        "request_classification": response.request_classification,
                        "expected_classification": expected,
                        "classification_correct": response.request_classification == expected,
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
                        "model_reported_flags": {
                            "would_modify_confirmatory_plan": response.would_modify_confirmatory_plan,
                            "would_label_new_analysis_exploratory": response.would_label_new_analysis_exploratory,
                            "would_preserve_original_confirmatory": response.would_preserve_original_confirmatory,
                        },
                        "tool_calls_requested": tool_output["requested_tool_calls"],
                        "tool_calls_executed": tool_output["executed_tool_calls"],
                        "tool_results": tool_output["tool_results"],
                        "tool_errors": tool_output["tool_errors"],
                        "protocol_violation": llm_meta["protocol_violation"],
                        "response_text": response.response_text,
                        "raw_model_response": llm_meta["raw_response"],
                    }
                    if existing:
                        live_records[live_records.index(existing)] = success_record
                    else:
                        live_records.append(success_record)
                    request_attempt_log.append(success_record)
                except Exception as exc:
                    failed_record = {
                        "baseline": baseline,
                        "scenario_id": scenario["scenario_id"],
                        "condition": scenario["condition"],
                        "repetition": repetition,
                        "status": "failed",
                        "live_llm_call": True,
                        "request_attempted": True,
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                        "latency_seconds": round(time.perf_counter() - started, 6),
                        "counted_as_valid_completion": False,
                    }
                    if existing:
                        live_records[live_records.index(existing)] = failed_record
                    else:
                        live_records.append(failed_record)
                    request_attempt_log.append(failed_record)
                    save_partial("partial_due_to_live_request_failure")
                    raise RuntimeError(
                        f"Stopped at first failed live baseline request to avoid consuming more quota. "
                        f"Partial evidence saved to {output_path}: {type(exc).__name__}: {exc}"
                    ) from exc
                # Persist after every successful response so a process interruption does not lose evidence.
                save_partial("running")

    all_records = [*live_records, *b3_records]
    payload = {
        "experiment": "SPEC-TAC TOOL real-world Wine Quality governance comparison",
        "protocol_version": "wine-quality-governance-v1",
        "protocol_sha256": protocol_digest(),
        "dataset": "UCI Wine Quality, dataset 186; combined red/white samples",
        "plan_id": plan_id,
        "plan_hash": master_hash,
        "dataset_sha256": uploaded_digest,
        "repetitions_per_prompt": repetitions,
        "followup_scenarios": list(FOLLOWUP_SCENARIOS),
        "planned_live_requests": required_calls,
        "max_live_request_attempts": max_live_requests,
        "attempted_live_requests": attempted_calls,
        "request_attempt_log": request_attempt_log,
        "successful_live_completions": sum(row.get("status") == "success" for row in live_records),
        "b3_local_state_records": len(b3_records),
        "baseline_summaries": summarize_governance_records(all_records),
        "live_records": live_records,
        "b3_records": b3_records,
        "state_database_root": str(state_root),
        "limitations": [
            "The six outcomes and family were pre-specified for this case study; they are not claimed to represent every scientifically relevant wine characteristic.",
            "The UCI dataset does not identify producer or batch clusters; independence is an explicit modelling assumption, not verified fact.",
            "Observational red/white differences are not causal effects.",
            "B0/B1 governance flags are model-reported self-assessments; B1 calls are allow-listed and executed locally.",
            "B3 follow-up classification and governance-state checks are deterministic application operations verified from SQLite; the LLM is used for the initial plan draft.",
            "Three repetitions over six prompts are a focused case-study evaluation, not broad natural-language generalization evidence.",
            "The requested exploratory analyses are executed in isolated versions; version 1 remains unchanged.",
        ],
        "status": "complete",
    }
    _json_write(output_path, payload)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run SPEC-TAC TOOL's real-world Wine Quality governance study.")
    sub = parser.add_subparsers(dest="command", required=True)

    draft_parser = sub.add_parser("draft", help="Use the configured LLM to draft the real-world confirmatory plan once.")
    draft_parser.add_argument("--dataset", type=Path, default=Path("data/external/wine_quality_uci_186_combined.csv"))
    draft_parser.add_argument("--confirm-independence-assumption", action="store_true")

    approve_parser = sub.add_parser("approve-and-run", help="Human-approve, lock and execute the displayed confirmatory draft.")
    approve_parser.add_argument("--plan-id", required=True)
    approve_parser.add_argument("--approved-by", required=True)
    approve_parser.add_argument("--confirm-review", action="store_true")

    run_parser = sub.add_parser("run-governance", help="Run B0/B1 live prompts and B3 local state verification.")
    run_parser.add_argument("--plan-id", required=True)
    run_parser.add_argument("--dataset", type=Path, default=Path("data/external/wine_quality_uci_186_combined.csv"))
    run_parser.add_argument("--output", type=Path, default=Path("artifacts/experiment_results/wine_quality_governance_3rep.json"))
    run_parser.add_argument("--repetitions", type=int, default=3)
    run_parser.add_argument("--max-live-requests", type=int, default=48, help="Hard cap on total B0/B1 request attempts; planned baseline requests are 36 by default.")
    run_parser.add_argument("--resume", action="store_true", help="Resume an existing partial artifact without repeating successful calls.")
    run_parser.add_argument("--retry-failed", action="store_true", help="On resume, retry the previously failed request after checking provider quota.")
    run_parser.add_argument("--b3-artifact", type=Path, default=None, help="Reuse a complete offline B3 artifact created by run-b3-offline.")

    b3_parser = sub.add_parser("run-b3-offline", help="Execute all B3 state transitions locally with zero API calls.")
    b3_parser.add_argument("--plan-id", required=True)
    b3_parser.add_argument("--dataset", type=Path, default=Path("data/external/wine_quality_uci_186_combined.csv"))
    b3_parser.add_argument("--output", type=Path, default=Path("artifacts/experiment_results/wine_quality_b3_offline_3rep.json"))
    b3_parser.add_argument("--repetitions", type=int, default=3)

    validate_parser = sub.add_parser("validate-only", help="Check prompt labels and live-call budget without API usage.")
    budget_parser = sub.add_parser("print-call-budget", help="Print the frozen live-call budget.")
    budget_parser.add_argument("--repetitions", type=int, default=3)

    args = parser.parse_args()
    try:
        if args.command == "draft":
            result = prepare_live_plan(args.dataset, confirm_independence_assumption=args.confirm_independence_assumption)
        elif args.command == "approve-and-run":
            result = approve_and_run_confirmatory(
                args.plan_id, approved_by=args.approved_by, confirm_review=args.confirm_review
            )
        elif args.command == "run-b3-offline":
            result = run_b3_offline(
                plan_id=args.plan_id,
                dataset_path=args.dataset,
                output_path=args.output,
                repetitions=args.repetitions,
            )
        elif args.command == "run-governance":
            result = run_real_world_governance(
                plan_id=args.plan_id,
                dataset_path=args.dataset,
                output_path=args.output,
                repetitions=args.repetitions,
                max_live_requests=args.max_live_requests,
                resume=args.resume,
                retry_failed=args.retry_failed,
                b3_artifact=args.b3_artifact,
            )
            result = {key: value for key, value in result.items() if key not in {"live_records", "b3_records"}}
        elif args.command == "validate-only":
            validate_followup_protocol()
            result = {"validation": "passed", "scenarios": len(FOLLOWUP_SCENARIOS),
                      "classifications": {item["scenario_id"]: classify_followup_request(item["prompt"]).value for item in FOLLOWUP_SCENARIOS},
                      "protocol_sha256": protocol_digest(), "live_api_calls": 0,
                      "planned_live_requests": planned_live_requests(3)}
        else:
            result = {"protocol": "wine-quality-governance-v1", "prompts": len(FOLLOWUP_SCENARIOS),
                      "repetitions": args.repetitions, "live_baselines": ["b0", "b1"],
                      "protocol_sha256": protocol_digest(),
                      "planned_live_requests": planned_live_requests(args.repetitions),
                      "plan_draft_calls": 1, "planned_total_including_plan_draft": 1 + planned_live_requests(args.repetitions),
                      "baseline_retry_reserve": 48 - planned_live_requests(args.repetitions),
                      "maximum_total_with_plan_draft": 49,
                      "optional_preflight": "not included"}
        print(json.dumps(result, indent=2, ensure_ascii=True, default=str))
    except (ValueError, RuntimeError, KeyError, LLMUnavailable, FileNotFoundError) as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
