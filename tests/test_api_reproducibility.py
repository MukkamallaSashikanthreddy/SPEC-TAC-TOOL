from __future__ import annotations

from fastapi.testclient import TestClient

import spec_tac_tool.api as api_module
from spec_tac_tool.data.repository import DatasetRepository
from spec_tac_tool.governance.plan_store import PlanStore
from spec_tac_tool.services.execution import ExecutionService
from tests.helpers import make_plan


def _first_difference(left, right, path="results"):
    """Return the first path/value mismatch without weakening comparisons."""
    import math

    if isinstance(left, dict) and isinstance(right, dict):
        left_keys, right_keys = set(left), set(right)
        if left_keys != right_keys:
            return f"{path}: key mismatch; left-only={sorted(left_keys - right_keys)}, right-only={sorted(right_keys - left_keys)}"
        for key in sorted(left_keys):
            # Execution timestamps are expected to differ across separate runs;
            # they are operational metadata, not statistical result values.
            if key == "executed_at":
                continue
            mismatch = _first_difference(left[key], right[key], f"{path}.{key}")
            if mismatch is not None:
                return mismatch
        return None
    if isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            return f"{path}: list length differs ({len(left)} != {len(right)})"
        for index, (a, b) in enumerate(zip(left, right)):
            mismatch = _first_difference(a, b, f"{path}[{index}]")
            if mismatch is not None:
                return mismatch
        return None
    if isinstance(left, bool) or isinstance(right, bool):
        return None if type(left) is type(right) and left == right else f"{path}: boolean/type differs ({left!r} [{type(left).__name__}] != {right!r} [{type(right).__name__}])"
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        a, b = float(left), float(right)
        if math.isnan(a) or math.isnan(b):
            return None if math.isnan(a) and math.isnan(b) else f"{path}: NaN mismatch ({left!r} != {right!r})"
        if math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-15):
            return None
        return f"{path}: numeric mismatch ({left!r} != {right!r}; abs_delta={abs(a-b):.17g})"
    if type(left) is not type(right):
        return f"{path}: type differs ({type(left).__name__} != {type(right).__name__}); values=({left!r} != {right!r})"
    return None if left == right else f"{path}: value differs ({left!r} != {right!r})"


def test_reproducibility_followup_reruns_same_locked_plan_without_mutation(tmp_path, monkeypatch):
    db = tmp_path / "api-reproducibility.sqlite3"
    datasets = DatasetRepository(db, tmp_path / "uploads")
    plans = PlanStore(db)
    csv = (
        "group,score,retention\n"
        "A,10,0.60\nA,11,0.62\nA,12,0.61\nA,10,0.59\nA,13,0.64\n"
        "B,14,0.70\nB,15,0.71\nB,13,0.68\nB,16,0.73\nB,15,0.72\n"
    ).encode("utf-8")
    dataset = datasets.save_upload("reproducibility.csv", csv)
    plan = make_plan(
        dataset_id=dataset["dataset_id"],
        digest=dataset["sha256"],
        plan_id="api-reproducibility-plan",
        outcomes=("score", "retention"),
    )
    plans.create_draft(plan)
    locked, locked_hash = plans.lock_draft(plan.plan_id, approved_by="test_user")
    executor = ExecutionService(plans, datasets)

    first_output = executor.run(locked.plan_id, 1)
    first_run = first_output["run"]
    first_run_before = plans.get_run(first_run["run_id"])
    original_hash = plans.get_version(locked.plan_id, 1)[1]
    assert original_hash == locked_hash

    # The API module uses module-level service instances; replace them with
    # isolated temporary instances so this test never touches the real DB.
    monkeypatch.setattr(api_module, "plans", plans)
    monkeypatch.setattr(api_module, "datasets", datasets)
    monkeypatch.setattr(api_module, "executor", executor)

    response = TestClient(api_module.app).post(
        f"/plans/{locked.plan_id}/followups?base_version=1",
        json={"request": "Reproduce the same analysis"},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["classification"] == "reproducibility_rerun"
    second_output = payload["execution"]
    second_run = second_output["run"]

    assert second_run["run_id"] != first_run["run_id"]
    assert second_run["plan_id"] == first_run["plan_id"] == locked.plan_id
    assert second_run["plan_version"] == first_run["plan_version"] == 1
    assert second_run["dataset_sha256"] == first_run["dataset_sha256"] == dataset["sha256"]
    mismatch = _first_difference(second_run["results"], first_run["results"])
    assert mismatch is None, mismatch
    assert second_run["audit"]["passed"] is True

    # Both execution records persist; the first record remains unchanged.
    assert plans.get_run(first_run["run_id"]) == first_run_before
    assert plans.get_run(second_run["run_id"]) == second_run
    assert len(plans.list_runs(locked.plan_id)) == 2

    # A rerun must not create another plan version or edit the locked plan.
    assert plans.get_version(locked.plan_id, 1)[1] == original_hash
    assert len(plans.list_versions(locked.plan_id)) == 1
    assert plans.verify_ledger() == (True, None)
