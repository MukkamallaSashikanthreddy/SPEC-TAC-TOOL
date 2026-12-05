from __future__ import annotations

from typing import Any

from spec_tac_tool.reporting.report_builder import build_markdown_report
from spec_tac_tool.schemas.results import AnalysisRun


def _restore_execution(plan_store: Any, plan_id: str, version: int) -> dict[str, Any] | None:
    """Rebuild the UI execution payload from an immutable stored run.

    Numeric results are loaded from SQLite. No statistical function is called.
    Reports are rendered again from the stored plan, run, and diagnostic events.
    """
    matching_runs = [
        item for item in plan_store.list_runs(plan_id)
        if int(item["plan_version"]) == int(version)
    ]
    if not matching_runs:
        return None

    run_record = max(matching_runs, key=lambda item: item["created_at"])
    run_model = AnalysisRun.model_validate(plan_store.get_run(run_record["run_id"]))
    plan, plan_hash = plan_store.get_version(plan_id, version)

    events = plan_store.list_events(plan_id)
    run_events = [event for event in events if event.get("entity_id") == run_model.run_id]
    diagnostics = [
        event["payload"] for event in run_events
        if event.get("event_type") == "DIAGNOSTIC_EXECUTED"
    ]
    applied_filters = [
        event["payload"] for event in run_events
        if event.get("event_type") == "FILTER_APPLIED"
    ]

    # Execution errors are not stored as a separate field in analysis_runs.
    # A successfully stored run is restored without inventing error details.
    execution_errors: list[dict[str, Any]] = []
    report_markdown = build_markdown_report(
        plan,
        run_model,
        plan_hash=plan_hash,
        diagnostics=diagnostics,
        execution_errors=execution_errors,
    )
    return {
        "run": run_model.model_dump(mode="json"),
        "diagnostics": diagnostics,
        "execution_errors": execution_errors,
        "applied_filters": applied_filters,
        "report_markdown": report_markdown,
    }


def restore_latest_project_context(plan_store: Any) -> dict[str, Any]:
    """Restore the most recently locked project and its latest saved runs.

    The event ledger identifies the latest locked plan. Version 1 is the
    confirmatory plan; the latest stored version is restored as the currently
    displayed exploratory plan when it is exploratory. This function is
    read-only and does not rerun any analysis or call an LLM.
    """
    locked_events = [
        event for event in plan_store.list_events()
        if event.get("event_type") == "PLAN_LOCKED" and event.get("plan_id")
    ]
    if not locked_events:
        return {}

    latest_lock = max(locked_events, key=lambda event: int(event.get("sequence", 0)))
    plan_id = str(latest_lock["plan_id"])
    locked_version = int(latest_lock.get("plan_version") or 1)
    locked_plan, _ = plan_store.get_version(plan_id, locked_version)

    latest_plan, _ = plan_store.latest_version(plan_id)
    latest_status = getattr(latest_plan.status, "value", latest_plan.status)
    exploratory_plan = None
    exploratory_execution = None
    if latest_status == "EXPLORATORY":
        exploratory_plan = latest_plan.model_dump(mode="json")
        exploratory_execution = _restore_execution(plan_store, plan_id, latest_plan.version)

    return {
        "dataset_id": locked_plan.dataset_id,
        "locked_plan_id": plan_id,
        "locked_plan_version": locked_version,
        "last_execution": _restore_execution(plan_store, plan_id, locked_version),
        "exploratory_plan": exploratory_plan,
        "exploratory_execution": exploratory_execution,
    }
