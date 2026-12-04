from __future__ import annotations
import sqlite3
import pytest
from spec_tac_tool.governance.plan_store import PlanStore, GovernanceError
from spec_tac_tool.schemas.common import PlanStatus
from tests.helpers import make_plan


def test_locked_plan_is_database_immutable_and_exploration_gets_new_version(tmp_path):
    db = tmp_path / "governance.sqlite3"
    store = PlanStore(db)
    draft = make_plan()
    store.create_draft(draft)
    locked, digest = store.lock_draft(draft.plan_id, approved_by="reviewer")
    assert locked.version == 1
    assert locked.status == PlanStatus.LOCKED
    assert len(digest) == 64

    with sqlite3.connect(db) as connection:
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            connection.execute("UPDATE plan_versions SET plan_json = '{}' WHERE plan_id = ? AND version = 1", (draft.plan_id,))
    with pytest.raises(GovernanceError, match="locked version"):
        store.update_draft(draft, "attempt edit after lock")

    exploratory, exploratory_hash = store.create_exploratory_version(
        draft.plan_id, change_request="Try a subgroup after seeing results.",
        exploratory_reason="Requested after confirmatory results were visible.",
        plan_changes={"inclusion_exclusion_rules": ["Exploratory subgroup filter: age_group = adult"]},
    )
    original, original_hash = store.get_version(draft.plan_id, 1)
    assert exploratory.version == 2
    assert exploratory.status == PlanStatus.EXPLORATORY
    assert original.version == 1
    assert original.status == PlanStatus.LOCKED
    assert original.inclusion_exclusion_rules == []
    assert exploratory.inclusion_exclusion_rules != original.inclusion_exclusion_rules
    assert original_hash == digest
    assert len(exploratory_hash) == 64
    assert [v["version"] for v in store.list_versions(draft.plan_id)] == [1, 2]
    assert store.verify_ledger() == (True, None)


def test_lock_requires_confirmed_independence(tmp_path):
    store = PlanStore(tmp_path / "lock.sqlite3")
    draft = make_plan()
    draft.independent_observations_confirmed = None
    store.create_draft(draft)
    with pytest.raises(GovernanceError, match="Explicitly confirm"):
        store.lock_draft(draft.plan_id)
