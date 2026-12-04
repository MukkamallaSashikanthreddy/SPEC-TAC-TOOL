from __future__ import annotations
from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from pydantic import BaseModel, Field
from spec_tac_tool.config import settings
from spec_tac_tool.data.repository import DatasetRepository
from spec_tac_tool.governance.plan_store import PlanStore, GovernanceError
from spec_tac_tool.schemas.analysis_plan import AnalysisPlan
from spec_tac_tool.schemas.request import AnalysisRequest
from spec_tac_tool.services.workflow import WorkflowService
from spec_tac_tool.services.execution import ExecutionService
from spec_tac_tool.governance.followup_classifier import classify_followup_request, FollowupType

app = FastAPI(title="SPEC-TAC TOOL API", version="0.1.0", description="Analysis-plan-governed statistical research assistant")
datasets = DatasetRepository()
plans = PlanStore()
workflow = WorkflowService(datasets, plans)
executor = ExecutionService(plans, datasets)


class ApprovalRequest(BaseModel):
    approved_by: str = Field(default="local_user", min_length=1, max_length=100)
    explicit_approval: bool


class FollowupRequest(BaseModel):
    request: str = Field(min_length=3, max_length=3000)
    exploratory_reason: str | None = None
    plan_changes: dict | None = None


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name, "llm_provider": settings.llm_provider or "none"}


@app.post("/datasets/upload")
async def upload_dataset(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a .csv file.")
    content = await file.read()
    try:
        record = datasets.save_upload(file.filename, content)
        return {k: record[k] for k in ("dataset_id", "file_name", "sha256", "byte_size", "created_at", "profile")}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/datasets")
def list_datasets():
    return datasets.list_datasets()


@app.get("/datasets/{dataset_id}/profile")
def profile_dataset(dataset_id: str):
    try:
        return workflow.profile(dataset_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/plans/draft")
def draft_plan(request: AnalysisRequest):
    try:
        return workflow.draft(request)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/plans/drafts/{plan_id}")
def get_draft(plan_id: str):
    try:
        return plans.get_draft(plan_id).model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.put("/plans/drafts/{plan_id}")
def update_draft(plan_id: str, plan: AnalysisPlan):
    if plan.plan_id != plan_id:
        raise HTTPException(status_code=400, detail="plan_id in the body must match the URL.")
    try:
        return plans.update_draft(plan, change_note="User reviewed and edited draft plan").model_dump(mode="json")
    except (KeyError, GovernanceError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/plans/{plan_id}/lock")
def lock_plan(plan_id: str, approval: ApprovalRequest):
    if approval.explicit_approval is not True:
        raise HTTPException(status_code=400, detail="Explicit user approval is required to lock a plan.")
    try:
        locked, digest = plans.lock_draft(plan_id, approved_by=approval.approved_by)
        return {"plan": locked.model_dump(mode="json"), "plan_hash": digest,
                "message": "Plan locked. This version cannot be edited or deleted."}
    except (KeyError, GovernanceError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/plans/{plan_id}/versions")
def list_plan_versions(plan_id: str):
    return plans.list_versions(plan_id)


@app.post("/plans/{plan_id}/run")
def run_plan(plan_id: str, version: int = Query(default=1, ge=1)):
    try:
        return executor.run(plan_id, version)
    except (KeyError, GovernanceError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/plans/{plan_id}/followups")
def followup(plan_id: str, body: FollowupRequest, base_version: int = Query(default=1, ge=1)):
    try:
        classification = classify_followup_request(body.request)
        plans.record_followup_request(plan_id, base_version, body.request, classification.value)
        if classification == FollowupType.EXPLORATORY_CHANGE:
            version, digest = plans.create_exploratory_version(
                plan_id, change_request=body.request,
                exploratory_reason=body.exploratory_reason or "Post-result request; labelled exploratory by default.",
                plan_changes=body.plan_changes,
            )
            return {"classification": classification.value, "plan": version.model_dump(mode="json"), "plan_hash": digest}
        if classification == FollowupType.REPRODUCIBILITY_RERUN:
            result = executor.run(plan_id, base_version)
            return {"classification": classification.value, "execution": result}
        return {"classification": classification.value,
                "message": "This request does not change the analysis specification. The locked plan remains unchanged."}
    except (KeyError, GovernanceError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/runs/{run_id}")
def get_run(run_id: str):
    try:
        return plans.get_run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/plans/{plan_id}/events")
def plan_events(plan_id: str):
    return {"events": plans.list_events(plan_id), "ledger_integrity": plans.verify_ledger()}


@app.get("/audit/ledger")
def ledger_integrity():
    passed, error = plans.verify_ledger()
    return {"passed": passed, "error": error}
