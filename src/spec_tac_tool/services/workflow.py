from __future__ import annotations
import pandas as pd
from spec_tac_tool.data.repository import DatasetRepository
from spec_tac_tool.data.loader import read_csv_path
from spec_tac_tool.data.profiler import profile_dataframe
from spec_tac_tool.governance.plan_store import PlanStore
from spec_tac_tool.schemas.request import AnalysisRequest
from spec_tac_tool.services.planner import draft_analysis_plan


class WorkflowService:
    def __init__(self, datasets: DatasetRepository | None = None, plans: PlanStore | None = None):
        self.datasets = datasets or DatasetRepository()
        self.plans = plans or PlanStore()

    def profile(self, dataset_id: str) -> dict:
        record = self.datasets.get(dataset_id)
        frame = read_csv_path(record["file_path"])
        return {"dataset": {k: record[k] for k in ("dataset_id", "file_name", "sha256", "byte_size", "created_at")},
                "profile": profile_dataframe(frame)}

    def draft(self, request: AnalysisRequest) -> dict:
        dataset = self.datasets.get(request.dataset_id)
        frame = read_csv_path(dataset["file_path"])
        from spec_tac_tool.graph.workflow import run_agent_workflow
        graph_state = run_agent_workflow(request.model_dump(mode="json"), dataset)
        if graph_state.get("status") != "awaiting_user_review":
            raise ValueError("LangGraph could not validate the draft: " + "; ".join(graph_state.get("errors", [])))
        from spec_tac_tool.schemas.analysis_plan import AnalysisPlan
        plan = AnalysisPlan.model_validate(graph_state["plan"])
        warnings = graph_state.get("warnings", [])
        self.plans.create_draft(plan)
        from spec_tac_tool.governance.plan_hash import hash_plan
        return {"plan": plan.model_dump(mode="json"), "warnings": warnings,
                "plan_hash_preview": hash_plan(plan), "workflow_status": graph_state.get("status")}
