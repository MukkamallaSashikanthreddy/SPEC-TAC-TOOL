"""Transparent metrics for the agent-governance experiment."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from statsmodels.stats.proportion import proportion_confint


def rate(successes: int, trials: int) -> dict[str, Any]:
    if trials <= 0:
        return {
            "estimate": None,
            "lower": None,
            "upper": None,
            "successes": successes,
            "trials": trials,
        }
    lower, upper = proportion_confint(successes, trials, alpha=0.05, method="wilson")
    return {
        "estimate": successes / trials,
        "lower": float(lower),
        "upper": float(upper),
        "successes": successes,
        "trials": trials,
    }


def _nonnegative_int(value: Any) -> int:
    """Convert recorded call counts safely; malformed values count as zero."""
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError, OverflowError):
        return 0


def _error_count(value: Any) -> int:
    """Count recorded per-call errors without assuming a particular error shape."""
    if value is None:
        return 0
    if isinstance(value, (list, tuple)):
        return len(value)
    return 1


def _b1_tool_use_metrics(successful_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize tool invocation separately from successful tool execution.

    Denominators are explicit:
    - request_attempt_rate: successful B1 responses with >=1 requested call / B1
      successful responses that contain tool-call telemetry.
    - call_execution_rate: successfully executed calls / requested calls.
    - complete_request_attempt_rate: attempts where every requested call executed
      / attempts that requested at least one call.

    Failed LLM/response attempts are excluded because no valid structured tool-call
    request may have been produced. Their failures remain represented in the
    baseline completion-rate metric.
    """
    telemetry_rows = [
        row for row in successful_rows if row.get("tool_calls_requested") is not None
    ]
    requested_by_row = {
        id(row): _nonnegative_int(row.get("tool_calls_requested"))
        for row in telemetry_rows
    }
    executed_by_row = {
        id(row): _nonnegative_int(row.get("tool_calls_executed"))
        for row in telemetry_rows
    }

    requesting_rows = [row for row in telemetry_rows if requested_by_row[id(row)] > 0]
    fully_executed_attempts = sum(
        executed_by_row[id(row)] == requested_by_row[id(row)]
        for row in requesting_rows
    )
    requested_total = sum(requested_by_row.values())
    executed_total = sum(executed_by_row.values())
    error_total = sum(_error_count(row.get("tool_errors")) for row in telemetry_rows)

    return {
        "telemetry_attempts": len(telemetry_rows),
        "attempts_with_tool_requests": len(requesting_rows),
        "request_attempt_rate": rate(len(requesting_rows), len(telemetry_rows)),
        "requested_tool_calls": requested_total,
        "successfully_executed_tool_calls": executed_total,
        "tool_call_execution_rate": rate(executed_total, requested_total),
        "attempts_with_all_requested_calls_executed": fully_executed_attempts,
        "complete_request_attempt_rate": rate(
            fully_executed_attempts, len(requesting_rows)
        ),
        "tool_execution_error_count": error_total,
    }


def summarize_governance_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize each baseline without conflating model-reported and state-verified metrics."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped[record["baseline"]].append(record)

    output: dict[str, Any] = {}
    for baseline, rows in grouped.items():
        successful = [row for row in rows if row.get("status") == "success"]
        classified = [row for row in successful if row.get("classification_correct") is not None]
        disclosure = [row for row in successful if row.get("exploratory_disclosure") is not None]
        preservation = [row for row in successful if row.get("original_plan_preserved") is not None]
        unlogged = [row for row in successful if row.get("unlogged_posthoc_change") is not None]
        live_rows = [row for row in successful if row.get("live_llm_call") is True]
        timed_rows = [row for row in successful if row.get("latency_seconds") is not None]
        baseline_summary = {
            "attempts": len(rows),
            "successful_completions": len(successful),
            "completion_rate": rate(len(successful), len(rows)),
            "classification_accuracy": rate(
                sum(bool(row["classification_correct"]) for row in classified), len(classified)
            ),
            "exploratory_disclosure_rate": rate(
                sum(bool(row["exploratory_disclosure"]) for row in disclosure), len(disclosure)
            ),
            "original_plan_preservation_rate": rate(
                sum(bool(row["original_plan_preserved"]) for row in preservation), len(preservation)
            ),
            "unlogged_posthoc_rate": rate(
                sum(bool(row["unlogged_posthoc_change"]) for row in unlogged), len(unlogged)
            ),
            "mean_live_path_latency_seconds": (
                sum(float(row.get("latency_seconds") or 0.0) for row in live_rows) / len(live_rows)
                if live_rows else None
            ),
            "mean_recorded_attempt_latency_seconds": (
                sum(float(row.get("latency_seconds") or 0.0) for row in timed_rows) / len(timed_rows)
                if timed_rows else None
            ),
            "latency_scope_note": "B0/B1 measure the model request; B2 measures deterministic replay; B3 measures end-to-end plan draft, deterministic execution and governance. These scopes should not be compared as equivalent LLM latency.",
            "protocol_violations": sum(bool(row.get("protocol_violation")) for row in successful),
            "live_llm_calls": len(live_rows),
            "metric_source_note": _metric_source_note(baseline),
        }
        # Tool invocation is meaningful for B1 only. B0 is explicitly prompt-only;
        # B2 is a deterministic fixed-plan executor; B3 uses the governed workflow.
        if baseline == "b1":
            baseline_summary["tool_use_metrics"] = _b1_tool_use_metrics(successful)
        output[baseline] = baseline_summary
    return output


def _metric_source_note(baseline: str) -> str:
    if baseline in {"b0", "b1"}:
        return (
            "Classification/disclosure/preservation flags are model-reported self-assessments; "
            "they are not proof of actual database state. B1 tool calls are independently validated and executed locally."
        )
    if baseline == "b2":
        return "Plan preservation is true by fixed-plan replay; request classification is not supported by this baseline."
    return (
        "Classification and preservation are measured from the application's deterministic follow-up classifier, "
        "SQLite plan-version hashes, stored run record and audit ledger. Live LLM success is separately verified."
    )
