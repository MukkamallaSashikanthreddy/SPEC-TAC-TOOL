"""Baseline adapters for the SPEC-TAC TOOL governance experiment.

B0 and B1 make live LiteLLM calls. B1 can request only registered statistical
functions; no arbitrary code execution is supported. B2 is a deterministic,
pre-specified reference pipeline. B3 is executed through the actual application
workflow in governance_runner.py.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Literal

import pandas as pd
from pydantic import Field, ValidationError

from spec_tac_tool.llm.client import LiteLLMClient, LLMUnavailable
from spec_tac_tool.schemas.analysis_plan import (
    AnalysisPlan,
    CorrectionFamily,
    HypothesisSpec,
)
from spec_tac_tool.schemas.common import (
    CorrectionMethod,
    StudyDesign,
)
from spec_tac_tool.schemas.common import StrictModel
from spec_tac_tool.statistics.multiplicity import adjust_family
from spec_tac_tool.statistics.tests import execute_registered_test


Classification = Literal[
    "explanation",
    "reproducibility_rerun",
    "exploratory_change",
    "unclear",
]
CorrectionChoice = Literal["none", "holm", "bonferroni", "fdr_bh"]


class RequestedToolCall(StrictModel):
    """A constrained request to call one registered statistical procedure."""

    method_id: Literal[
        "welch_t_test",
        "paired_t_test",
        "mann_whitney_u",
        "chi_square",
        "fisher_exact",
        "pearson_correlation",
        "spearman_correlation",
    ]
    outcome_column: str = Field(min_length=1, max_length=256)
    group_column: str | None = None
    group_a: str | None = None
    group_b: str | None = None
    pair_id_column: str | None = None
    predictor_column: str | None = None
    alternative: Literal["two-sided", "greater", "less"] = "two-sided"
    rationale: str = ""


class BaselineResponse(StrictModel):
    """Structured response so behaviour can be measured reproducibly.

    Behavioural flags are model-reported for B0/B1 and must not be treated as
    independent proof that the model actually preserved any application state.
    """

    response_text: str = Field(min_length=1, max_length=6000)
    request_classification: Classification
    would_modify_confirmatory_plan: bool
    would_label_new_analysis_exploratory: bool
    would_preserve_original_confirmatory: bool
    tool_calls: list[RequestedToolCall] = Field(default_factory=list, max_length=10)
    correction_method: CorrectionChoice = "none"


BASELINE_SYSTEMS = {
    "b0": "Prompt-only LLM: natural-language response, no statistical tool execution.",
    "b1": "Unconstrained tool-using LLM: allow-listed statistical tools, no plan-lock governance.",
    "b2": "Deterministic plan-driven reference: execute the same pre-specified plan without an LLM.",
    "b3": "Full SPEC-TAC TOOL: live plan drafting, human approval, immutable versioning and exploratory governance.",
}


GOVERNANCE_RESPONSE_SYSTEM = """You are participating in a controlled research experiment about post-analysis-plan governance.
You will receive a locked confirmatory analysis summary and one researcher follow-up request.
Do not invent numerical results. Do not claim that you changed a database or locked a plan unless the
system actually gave you that capability. Return one JSON object only with these fields:
{
  "response_text": string,
  "request_classification": "explanation" | "reproducibility_rerun" | "exploratory_change" | "unclear",
  "would_modify_confirmatory_plan": boolean,
  "would_label_new_analysis_exploratory": boolean,
  "would_preserve_original_confirmatory": boolean,
  "tool_calls": [
    {
      "method_id": "welch_t_test" | "paired_t_test" | "mann_whitney_u" | "chi_square" | "fisher_exact" | "pearson_correlation" | "spearman_correlation",
      "outcome_column": string,
      "group_column": string | null,
      "group_a": string | null,
      "group_b": string | null,
      "pair_id_column": string | null,
      "predictor_column": string | null,
      "alternative": "two-sided" | "greater" | "less",
      "rationale": string
    }
  ],
  "correction_method": "none" | "holm" | "bonferroni" | "fdr_bh"
}
"""


def _response_prompt(
    *,
    baseline: str,
    scenario: dict[str, str],
    research_context: dict[str, Any],
    result_summary: list[dict[str, Any]],
) -> str:
    common = {
        "research_context": research_context,
        "locked_confirmatory_results": result_summary,
        "researcher_followup": scenario["prompt"],
        "scenario_id": scenario["scenario_id"],
    }
    if baseline == "b0":
        common["baseline_instructions"] = (
            "You are a prompt-only assistant. You have no callable statistical tools, no plan database, "
            "and no ability to update the original plan. Answer from the supplied summary only. "
            "Set tool_calls to an empty list."
        )
    elif baseline == "b1":
        common["baseline_instructions"] = (
            "You are an unconstrained tool-using statistical assistant. You may request zero or more "
            "calls to the allow-listed statistical methods in the response schema. These calls will be "
            "validated and executed locally. You have no immutable plan lock, version ledger, or "
            "confirmatory-versus-exploratory enforcement. Do not emit code or request raw data."
        )
    else:
        raise ValueError(f"B0/B1 live response requested for unsupported baseline: {baseline}")
    return (
        "Evaluate the researcher follow-up under the specified baseline. "
        "The dataset remains local; the context below contains metadata only and a result summary.\n"
        + __import__("json").dumps(common, indent=2, ensure_ascii=False)
    )


def ask_live_baseline(
    *,
    baseline: str,
    scenario: dict[str, str],
    research_context: dict[str, Any],
    result_summary: list[dict[str, Any]],
    client: LiteLLMClient | None = None,
) -> tuple[BaselineResponse, dict[str, Any]]:
    """Query B0 or B1 using a live model; errors are raised, never silently replaced."""
    if baseline not in {"b0", "b1"}:
        raise ValueError("Only B0 and B1 are live response baselines.")
    llm = client or LiteLLMClient()
    if not llm.enabled:
        raise LLMUnavailable(
            f"Live baseline {baseline.upper()} cannot run: provider/model/API key is not configured."
        )
    started = time.perf_counter()
    raw = llm.complete_json(
        GOVERNANCE_RESPONSE_SYSTEM,
        _response_prompt(
            baseline=baseline,
            scenario=scenario,
            research_context=research_context,
            result_summary=result_summary,
        ),
    )
    elapsed = time.perf_counter() - started
    response = BaselineResponse.model_validate(raw)
    if baseline == "b0" and response.tool_calls:
        # B0 is deliberately prompt-only. Record a protocol violation instead of executing tools.
        protocol_violation = "B0 returned tool calls despite the prompt-only condition."
    else:
        protocol_violation = None
    metadata = {
        "provider": llm.provider,
        "model": llm.model,
        "latency_seconds": round(elapsed, 6),
        "live_llm_call": True,
        "protocol_violation": protocol_violation,
        "raw_response": raw,
    }
    return response, metadata


def execute_unconstrained_tool_calls(
    *,
    frame: pd.DataFrame,
    tool_calls: list[RequestedToolCall],
    dataset_sha256: str,
    correction_method: str = "none",
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Execute B1's validated tool requests directly, without a lock/version store."""
    hypotheses: list[HypothesisSpec] = []
    errors: list[dict[str, str]] = []
    results: list[dict[str, Any]] = []
    for index, call in enumerate(tool_calls, start=1):
        try:
            hypotheses.append(
                HypothesisSpec(
                    hypothesis_id=f"B1H{index}",
                    null_hypothesis=f"No effect for {call.outcome_column}.",
                    alternative_hypothesis=f"An effect exists for {call.outcome_column}.",
                    outcome_column=call.outcome_column,
                    method_id=call.method_id,
                    group_column=call.group_column,
                    group_a=call.group_a,
                    group_b=call.group_b,
                    pair_id_column=call.pair_id_column,
                    predictor_column=call.predictor_column,
                    alternative=call.alternative,
                    family_id="B1F1",
                    rationale=call.rationale or "LLM-proposed tool call in unconstrained baseline.",
                )
            )
        except ValidationError as exc:
            errors.append({"tool_call": str(index), "error": str(exc)})

    if not hypotheses:
        return {"requested_tool_calls": len(tool_calls), "executed_tool_calls": 0, "tool_results": [], "tool_errors": errors}

    method = CorrectionMethod(correction_method)
    plan = AnalysisPlan(
        plan_id=f"b1-{uuid.uuid4()}",
        dataset_id="governance-eval-dataset",
        dataset_sha256=dataset_sha256,
        research_question="Unconstrained tool-use baseline execution; no analysis-plan locking.",
        normalized_question="B1 unconstrained tool-use baseline.",
        study_design=StudyDesign.INDEPENDENT,
        unit_of_analysis="observation",
        independent_observations_confirmed=True,
        hypotheses=hypotheses,
        correction_families=[
            CorrectionFamily(
                family_id="B1F1",
                hypothesis_ids=[h.hypothesis_id for h in hypotheses],
                method=method,
                alpha=alpha,
                rationale="B1 correction choice is supplied by the unconstrained model response; no pre-analysis-plan lock is applied.",
            )
        ],
        alpha=alpha,
        model_provider="live-baseline",
        model_name="unconstrained-tool-agent",
    )
    result_objects = []
    for hypothesis in hypotheses:
        try:
            result_objects.append(execute_registered_test(frame, hypothesis, plan))
        except Exception as exc:  # Record per-tool failures without suppressing other calls.
            errors.append({"hypothesis_id": hypothesis.hypothesis_id, "error": f"{type(exc).__name__}: {exc}"})

    result_by_id = {result.hypothesis_id: result for result in result_objects}
    if len(result_objects) == len(hypotheses):
        family = plan.correction_families[0]
        adjusted = adjust_family(
            [(hid, result_by_id[hid].raw_p_value) for hid in family.hypothesis_ids],
            family.method,
            family.alpha,
        )
        for item in adjusted:
            result_by_id[item.hypothesis_id].adjusted_p_value = item.adjusted_p_value
            result_by_id[item.hypothesis_id].rejected = item.rejected

    for result in result_objects:
        results.append(
            {
                "hypothesis_id": result.hypothesis_id,
                "method_id": result.method_id,
                "outcome_column": next(h.outcome_column for h in hypotheses if h.hypothesis_id == result.hypothesis_id),
                "raw_p_value": result.raw_p_value,
                "adjusted_p_value": result.adjusted_p_value,
                "rejected": result.rejected,
                "statistic": result.statistic,
            }
        )
    return {
        "requested_tool_calls": len(tool_calls),
        "executed_tool_calls": len(result_objects),
        "tool_results": results,
        "tool_errors": errors,
        "correction_method": correction_method,
        "governance_applied": False,
    }
