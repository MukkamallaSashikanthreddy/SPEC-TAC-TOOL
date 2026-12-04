from __future__ import annotations
from typing import Any
from spec_tac_tool.graph.state import AnalysisState


def _profile_node(state: AnalysisState) -> dict:
    from spec_tac_tool.data.loader import read_csv_path
    from spec_tac_tool.data.profiler import profile_dataframe
    dataset = state["dataset"]
    frame = read_csv_path(dataset["file_path"])
    return {"dataset_profile": profile_dataframe(frame), "status": "profiled"}


def _plan_node(state: AnalysisState) -> dict:
    from spec_tac_tool.schemas.request import AnalysisRequest
    from spec_tac_tool.data.loader import read_csv_path
    from spec_tac_tool.services.planner import draft_analysis_plan
    request = AnalysisRequest.model_validate(state["request"])
    frame = read_csv_path(state["dataset"]["file_path"])
    plan, warnings = draft_analysis_plan(request, frame, state["dataset"])
    return {"plan": plan.model_dump(mode="json"), "warnings": state.get("warnings", []) + warnings, "status": "drafted"}


def _validation_node(state: AnalysisState) -> dict:
    from spec_tac_tool.schemas.analysis_plan import AnalysisPlan
    try:
        AnalysisPlan.model_validate(state["plan"])
        return {"status": "awaiting_user_review"}
    except Exception as exc:
        return {"errors": [str(exc)], "status": "invalid_plan"}


def build_workflow():
    """Build the real LangGraph workflow (one orchestrator, explicit human approval outside graph)."""
    try:
        from langgraph.graph import StateGraph, END
    except ImportError as exc:
        raise RuntimeError("LangGraph is not installed. Install requirements.txt to enable the LangGraph runtime.") from exc
    graph = StateGraph(AnalysisState)
    graph.add_node("profile_dataset", _profile_node)
    graph.add_node("draft_analysis_plan", _plan_node)
    graph.add_node("validate_plan", _validation_node)
    graph.set_entry_point("profile_dataset")
    graph.add_edge("profile_dataset", "draft_analysis_plan")
    graph.add_edge("draft_analysis_plan", "validate_plan")
    graph.add_edge("validate_plan", END)
    return graph.compile()


def run_agent_workflow(request: dict[str, Any], dataset: dict[str, Any]) -> dict:
    initial = {"request": request, "dataset": dataset, "warnings": [], "errors": []}
    try:
        return build_workflow().invoke(initial)
    except RuntimeError as exc:
        # Build/test environments without package-index access can still verify the deterministic core.
        # The normal installed application executes the LangGraph graph above.
        if "LangGraph is not installed" not in str(exc):
            raise
        state = dict(initial)
        state.update(_profile_node(state))
        state.update(_plan_node(state))
        state.update(_validation_node(state))
        state["warnings"] = state.get("warnings", []) + ["LangGraph package is unavailable in this runtime; sequential fallback executed. Install requirements.txt to run the LangGraph graph."]
        return state
