"""Transparent metrics for the agent-governance experiment."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from statsmodels.stats.proportion import proportion_confint


def rate(successes: int, trials: int) -> dict[str, Any]:
    if trials <= 0:
        return {"estimate": None, "lower": None, "upper": None, "successes": successes, "trials": trials}
    lower, upper = proportion_confint(successes, trials, alpha=0.05, method="wilson")
    return {
        "estimate": successes / trials,
        "lower": float(lower),
        "upper": float(upper),
        "successes": successes,
        "trials": trials,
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
        output[baseline] = {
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
