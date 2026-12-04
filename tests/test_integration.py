from __future__ import annotations
import json
from spec_tac_tool.data.repository import DatasetRepository
from spec_tac_tool.governance.plan_store import PlanStore
from spec_tac_tool.services.execution import ExecutionService
from spec_tac_tool.services.workflow import WorkflowService
from spec_tac_tool.schemas.request import AnalysisRequest, StudyContext
from spec_tac_tool.schemas.common import StudyDesign
from tests.helpers import make_plan


def test_upload_lock_run_report_end_to_end(tmp_path):
    db = tmp_path / "integration.sqlite3"
    upload_dir = tmp_path / "uploads"
    store = PlanStore(db)
    datasets = DatasetRepository(db, upload_dir)
    csv = (
        "group,score,retention\n"
        "A,10,0.60\nA,11,0.62\nA,12,0.61\nA,10,0.59\nA,13,0.64\n"
        "B,14,0.70\nB,15,0.71\nB,13,0.68\nB,16,0.73\nB,15,0.72\n"
    ).encode()
    dataset = datasets.save_upload("demo.csv", csv)
    plan = make_plan(dataset_id=dataset["dataset_id"], digest=dataset["sha256"],
                     plan_id="integration-plan", outcomes=("score", "retention"))
    store.create_draft(plan)
    locked, _ = store.lock_draft(plan.plan_id)
    service = ExecutionService(store, datasets)
    output = service.run(locked.plan_id, 1)
    run = output["run"]
    assert run["classification"] == "confirmatory"
    assert run["audit"]["passed"] is True
    assert len(run["results"]) == 2
    assert "CONFIRMATORY ANALYSIS" in output["report_markdown"]
    assert output["diagnostics"]
    stored = store.get_run(run["run_id"])
    assert stored["run_id"] == run["run_id"]
    assert store.verify_ledger() == (True, None)


def test_langgraph_workflow_or_local_fallback_drafts_three_group_family(tmp_path):
    db = tmp_path / "workflow.sqlite3"
    datasets = DatasetRepository(db, tmp_path / "uploads")
    plans = PlanStore(db)
    content = (
        "group,sales_uplift\nA,1.0\nA,1.1\nB,1.4\nB,1.5\nC,1.8\nC,1.9\n"
    ).encode()
    dataset = datasets.save_upload("multi.csv", content)
    request = AnalysisRequest(dataset_id=dataset["dataset_id"],
        research_question="Compare the three groups on sales uplift.",
        study_context=StudyContext(design=StudyDesign.INDEPENDENT,
            independent_observations_confirmed=True, unit_of_analysis="subject"))
    draft = WorkflowService(datasets, plans).draft(request)
    assert draft["workflow_status"] == "awaiting_user_review"
    assert len(draft["plan"]["hypotheses"]) == 3
    assert draft["plan"]["correction_families"][0]["method"] == "holm"
