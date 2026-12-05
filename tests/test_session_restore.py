from __future__ import annotations

import uuid

from spec_tac_tool.governance.plan_store import PlanStore
from spec_tac_tool.schemas.common import PlanStatus
from spec_tac_tool.schemas.results import AnalysisRun, AuditReport
from spec_tac_tool.services.session_restore import restore_latest_project_context
from tests.helpers import make_plan


def _save_run(store: PlanStore, plan, classification: str) -> str:
    run_id = str(uuid.uuid4())
    run = AnalysisRun(
        run_id=run_id,
        plan_id=plan.plan_id,
        plan_version=plan.version,
        classification=classification,
        dataset_sha256=plan.dataset_sha256,
        results=[],
        audit=AuditReport(passed=True),
        reproducibility={"model_provider": "deterministic"},
    )
    store.save_run(
        run,
        diagnostics=[
            {"hypothesis_id": "H1", "diagnostics": [{"name": "outcome_missingness", "missing_count": 0}]}
        ],
    )
    return run_id


def test_restore_recovers_locked_plan_and_latest_exploratory_run(tmp_path):
    store = PlanStore(tmp_path / "restore.sqlite3")
    draft = make_plan()
    store.create_draft(draft)
    locked, _ = store.lock_draft(draft.plan_id, approved_by="test_user")
    confirmatory_run_id = _save_run(store, locked, "confirmatory")

    exploratory, _ = store.create_exploratory_version(
        draft.plan_id,
        change_request="Explore a subgroup after reviewing results.",
        exploratory_reason="Post-result exploratory request.",
        plan_changes={"inclusion_exclusion_rules": ["Exploratory subgroup review"]},
    )
    exploratory_run_id = _save_run(store, exploratory, "exploratory")

    restored = restore_latest_project_context(store)

    assert restored["dataset_id"] == draft.dataset_id
    assert restored["locked_plan_id"] == draft.plan_id
    assert restored["locked_plan_version"] == 1
    assert restored["last_execution"]["run"]["run_id"] == confirmatory_run_id
    assert restored["exploratory_plan"]["version"] == 2
    assert restored["exploratory_plan"]["status"] == PlanStatus.EXPLORATORY.value
    assert restored["exploratory_execution"]["run"]["run_id"] == exploratory_run_id
    assert "EXPLORATORY ANALYSIS" in restored["exploratory_execution"]["report_markdown"]
    assert "outcome_missingness" in restored["exploratory_execution"]["report_markdown"]
    assert store.verify_ledger() == (True, None)


def test_restore_returns_empty_context_when_no_locked_plan_exists(tmp_path):
    store = PlanStore(tmp_path / "empty.sqlite3")
    assert restore_latest_project_context(store) == {}
