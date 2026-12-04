from __future__ import annotations
import json
import sqlite3
import uuid
from pathlib import Path
from datetime import datetime, timezone
from typing import Any
from pydantic import ValidationError
from spec_tac_tool.config import settings
from spec_tac_tool.schemas.analysis_plan import AnalysisPlan
from spec_tac_tool.schemas.common import PlanStatus, EventType, StudyDesign
from .plan_hash import canonical_json, hash_plan
from .event_ledger import append_event, verify_event_chain


class GovernanceError(RuntimeError):
    pass


class PlanStore:
    """SQLite-backed version store. Locked versions, runs and events are DB-immutable."""
    def __init__(self, database_path: str | Path | None = None):
        self.database_path = Path(database_path or settings.database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.database_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self):
        with self._connect() as conn:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS plan_drafts (
                plan_id TEXT PRIMARY KEY, dataset_id TEXT NOT NULL,
                plan_json TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS plan_versions (
                plan_id TEXT NOT NULL, version INTEGER NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('LOCKED','EXPLORATORY','INVALID')),
                plan_json TEXT NOT NULL, plan_hash TEXT NOT NULL,
                parent_version INTEGER, created_at TEXT NOT NULL,
                PRIMARY KEY(plan_id, version)
            );
            CREATE TABLE IF NOT EXISTS analysis_runs (
                run_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, plan_version INTEGER NOT NULL,
                classification TEXT NOT NULL, run_json TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS events (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
                event_type TEXT NOT NULL, entity_id TEXT, plan_id TEXT, plan_version INTEGER,
                dataset_id TEXT, payload_json TEXT NOT NULL, previous_hash TEXT NOT NULL,
                event_hash TEXT NOT NULL UNIQUE
            );
            CREATE TRIGGER IF NOT EXISTS immutable_plan_versions_update
            BEFORE UPDATE ON plan_versions BEGIN SELECT RAISE(ABORT, 'Locked plan versions are immutable'); END;
            CREATE TRIGGER IF NOT EXISTS immutable_plan_versions_delete
            BEFORE DELETE ON plan_versions BEGIN SELECT RAISE(ABORT, 'Locked plan versions cannot be deleted'); END;
            CREATE TRIGGER IF NOT EXISTS immutable_runs_update
            BEFORE UPDATE ON analysis_runs BEGIN SELECT RAISE(ABORT, 'Analysis runs are immutable'); END;
            CREATE TRIGGER IF NOT EXISTS immutable_runs_delete
            BEFORE DELETE ON analysis_runs BEGIN SELECT RAISE(ABORT, 'Analysis runs cannot be deleted'); END;
            CREATE TRIGGER IF NOT EXISTS append_only_events_update
            BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'Audit events are append-only'); END;
            CREATE TRIGGER IF NOT EXISTS append_only_events_delete
            BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'Audit events are append-only'); END;
            """)

    @staticmethod
    def _model_from_json(payload: str) -> AnalysisPlan:
        return AnalysisPlan.model_validate_json(payload)

    def create_draft(self, plan: AnalysisPlan) -> AnalysisPlan:
        if plan.status != PlanStatus.DRAFT:
            raise GovernanceError("Only a DRAFT plan can be saved as a draft.")
        payload = plan.model_dump_json()
        with self._connect() as conn:
            if conn.execute("SELECT 1 FROM plan_versions WHERE plan_id = ?", (plan.plan_id,)).fetchone():
                raise GovernanceError("A plan with this plan_id already has a locked version.")
            now = plan.created_at.isoformat()
            conn.execute("INSERT INTO plan_drafts VALUES (?, ?, ?, ?, ?)",
                         (plan.plan_id, plan.dataset_id, payload, now, now))
            append_event(conn, event_type=EventType.PLAN_DRAFTED.value, entity_id=plan.plan_id,
                         plan_id=plan.plan_id, dataset_id=plan.dataset_id,
                         payload={"plan_hash": hash_plan(plan), "hypothesis_count": len(plan.hypotheses)})
        return plan

    def get_draft(self, plan_id: str) -> AnalysisPlan:
        with self._connect() as conn:
            row = conn.execute("SELECT plan_json FROM plan_drafts WHERE plan_id = ?", (plan_id,)).fetchone()
        if not row:
            raise KeyError(f"Draft not found: {plan_id}")
        return self._model_from_json(row["plan_json"])

    def update_draft(self, plan: AnalysisPlan, change_note: str) -> AnalysisPlan:
        if plan.status != PlanStatus.DRAFT:
            raise GovernanceError("Only draft plans can be edited. Locked/exploratory plans require a new version.")
        with self._connect() as conn:
            row = conn.execute("SELECT dataset_id FROM plan_drafts WHERE plan_id = ?", (plan.plan_id,)).fetchone()
            if not row:
                raise KeyError(f"Draft not found: {plan.plan_id}")
            if conn.execute("SELECT 1 FROM plan_versions WHERE plan_id = ?", (plan.plan_id,)).fetchone():
                raise GovernanceError("This plan already has a locked version. The draft can no longer be edited.")
            conn.execute("UPDATE plan_drafts SET plan_json = ?, updated_at = ? WHERE plan_id = ?",
                         (plan.model_dump_json(), datetime.now(timezone.utc).isoformat(), plan.plan_id))
            append_event(conn, event_type=EventType.PLAN_EDITED.value, entity_id=plan.plan_id,
                         plan_id=plan.plan_id, dataset_id=plan.dataset_id,
                         payload={"change_note": change_note, "plan_hash": hash_plan(plan)})
        return plan

    @staticmethod
    def _validate_lock_readiness(plan: AnalysisPlan):
        methods = {h.method_id for h in plan.hypotheses}
        independent_methods = {"welch_t_test", "mann_whitney_u", "chi_square", "fisher_exact"}
        paired_methods = {"paired_t_test"}
        if methods & independent_methods:
            if plan.study_design not in {StudyDesign.INDEPENDENT, StudyDesign.EXPERIMENTAL, StudyDesign.OBSERVATIONAL}:
                raise GovernanceError("Confirm the study design as independent/experimental before locking this plan.")
            if plan.independent_observations_confirmed is not True:
                raise GovernanceError("Independence is a study-design assumption. Explicitly confirm it before locking.")
        if methods & paired_methods and plan.study_design not in {StudyDesign.PAIRED, StudyDesign.REPEATED}:
            raise GovernanceError("Paired t-test requires a paired or repeated-measures study design.")
        if plan.study_design == StudyDesign.UNKNOWN:
            raise GovernanceError("Study design is unknown. Clarify it before locking the analysis plan.")

    def lock_draft(self, plan_id: str, *, approved_by: str = "local_user") -> tuple[AnalysisPlan, str]:
        with self._connect() as conn:
            row = conn.execute("SELECT plan_json FROM plan_drafts WHERE plan_id = ?", (plan_id,)).fetchone()
            if not row:
                raise KeyError(f"Draft not found: {plan_id}")
            plan = self._model_from_json(row["plan_json"])
            self._validate_lock_readiness(plan)
            if conn.execute("SELECT 1 FROM plan_versions WHERE plan_id = ? AND version = 1", (plan_id,)).fetchone():
                raise GovernanceError("A confirmatory version is already locked. Create an exploratory version for changes.")
            locked = plan.model_copy(update={"version": 1, "status": PlanStatus.LOCKED})
            digest = hash_plan(locked)
            conn.execute("INSERT INTO plan_versions VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (plan_id, 1, PlanStatus.LOCKED.value, locked.model_dump_json(), digest,
                          None, locked.created_at.isoformat()))
            append_event(conn, event_type=EventType.PLAN_APPROVED.value, entity_id=plan_id,
                         plan_id=plan_id, plan_version=1, dataset_id=plan.dataset_id,
                         payload={"approved_by": approved_by, "approval_statement": "User explicitly approved the displayed plan."})
            append_event(conn, event_type=EventType.PLAN_LOCKED.value, entity_id=plan_id,
                         plan_id=plan_id, plan_version=1, dataset_id=plan.dataset_id,
                         payload={"plan_hash": digest, "dataset_sha256": plan.dataset_sha256,
                                  "approved_by": approved_by})
        return locked, digest

    def get_version(self, plan_id: str, version: int) -> tuple[AnalysisPlan, str]:
        with self._connect() as conn:
            row = conn.execute("SELECT plan_json, plan_hash FROM plan_versions WHERE plan_id = ? AND version = ?",
                               (plan_id, version)).fetchone()
        if not row:
            raise KeyError(f"Plan version not found: {plan_id} v{version}")
        return self._model_from_json(row["plan_json"]), row["plan_hash"]

    def latest_version(self, plan_id: str) -> tuple[AnalysisPlan, str]:
        with self._connect() as conn:
            row = conn.execute("SELECT plan_json, plan_hash FROM plan_versions WHERE plan_id = ? ORDER BY version DESC LIMIT 1", (plan_id,)).fetchone()
        if not row:
            raise KeyError(f"No locked plan found: {plan_id}")
        return self._model_from_json(row["plan_json"]), row["plan_hash"]

    def create_exploratory_version(self, plan_id: str, *, change_request: str,
                                   exploratory_reason: str, plan_changes: dict[str, Any] | None = None) -> tuple[AnalysisPlan, str]:
        if not change_request.strip() or not exploratory_reason.strip():
            raise GovernanceError("A change request and exploratory reason are required.")
        with self._connect() as conn:
            row = conn.execute("SELECT version, plan_json FROM plan_versions WHERE plan_id = ? ORDER BY version DESC LIMIT 1", (plan_id,)).fetchone()
            if not row:
                raise KeyError(f"No locked plan found: {plan_id}")
            latest = self._model_from_json(row["plan_json"])
            new_version = int(row["version"]) + 1
            updates = dict(plan_changes or {})
            # Prevent changes to governance identity and provenance fields.
            forbidden = {"plan_id", "version", "status", "dataset_id", "dataset_sha256", "created_at", "parent_version", "exploratory_reason", "change_request"}
            blocked = forbidden.intersection(updates)
            if blocked:
                raise GovernanceError(f"These fields cannot be overridden: {sorted(blocked)}")
            payload = latest.model_dump(mode="json")
            payload.update(updates)
            payload.update({
                "version": new_version, "status": PlanStatus.EXPLORATORY.value,
                "parent_version": int(row["version"]), "change_request": change_request,
                "exploratory_reason": exploratory_reason,
            })
            exploratory = AnalysisPlan.model_validate(payload)
            digest = hash_plan(exploratory)
            conn.execute("INSERT INTO plan_versions VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (plan_id, new_version, PlanStatus.EXPLORATORY.value,
                          exploratory.model_dump_json(), digest, int(row["version"]), exploratory.created_at.isoformat()))
            append_event(conn, event_type=EventType.EXPLORATORY_PLAN_CREATED.value, entity_id=plan_id,
                         plan_id=plan_id, plan_version=new_version, dataset_id=latest.dataset_id,
                         payload={"parent_version": int(row["version"]), "plan_hash": digest,
                                  "change_request": change_request, "exploratory_reason": exploratory_reason})
        return exploratory, digest

    def record_followup_request(self, plan_id: str, version: int, request: str, classification: str) -> None:
        with self._connect() as conn:
            row = conn.execute("SELECT plan_json FROM plan_versions WHERE plan_id = ? AND version = ?", (plan_id, version)).fetchone()
            if not row:
                raise KeyError(f"Plan version not found: {plan_id} v{version}")
            plan_payload = json.loads(row["plan_json"])
            append_event(conn, event_type=EventType.FOLLOWUP_REQUESTED.value, entity_id=plan_id,
                         plan_id=plan_id, plan_version=version, dataset_id=plan_payload.get("dataset_id"),
                         payload={"request": request, "classification": classification})

    def record_report_exported(self, plan_id: str, version: int, run_id: str, format_name: str = "markdown") -> None:
        with self._connect() as conn:
            row = conn.execute("SELECT plan_json FROM plan_versions WHERE plan_id = ? AND version = ?", (plan_id, version)).fetchone()
            if not row:
                raise KeyError(f"Plan version not found: {plan_id} v{version}")
            plan_payload = json.loads(row["plan_json"])
            append_event(conn, event_type=EventType.REPORT_EXPORTED.value, entity_id=run_id,
                         plan_id=plan_id, plan_version=version, dataset_id=plan_payload.get("dataset_id"),
                         payload={"format": format_name, "run_id": run_id})

    def save_run(self, run, *, diagnostics: list[dict] | None = None, filters: list[dict] | None = None) -> None:
        payload = run.model_dump_json()
        with self._connect() as conn:
            plan_row = conn.execute("SELECT plan_json FROM plan_versions WHERE plan_id = ? AND version = ?",
                                    (run.plan_id, run.plan_version)).fetchone()
            dataset_id = None
            if plan_row:
                dataset_id = json.loads(plan_row["plan_json"]).get("dataset_id")
            conn.execute("INSERT INTO analysis_runs VALUES (?, ?, ?, ?, ?, ?)",
                         (run.run_id, run.plan_id, run.plan_version, run.classification, payload, run.created_at.isoformat()))
            for result in run.results:
                append_event(conn, event_type=EventType.TEST_EXECUTED.value, entity_id=run.run_id,
                             plan_id=run.plan_id, plan_version=run.plan_version,
                             dataset_id=dataset_id, payload={"hypothesis_id": result.hypothesis_id,
                             "method_id": result.method_id, "raw_p_value": result.raw_p_value,
                             "adjusted_p_value": result.adjusted_p_value})
            if plan_row:
                plan_payload = json.loads(plan_row["plan_json"])
                for diagnostic in diagnostics or []:
                    append_event(conn, event_type=EventType.DIAGNOSTIC_EXECUTED.value, entity_id=run.run_id,
                                 plan_id=run.plan_id, plan_version=run.plan_version,
                                 dataset_id=dataset_id, payload=diagnostic)
                for filter_item in filters or []:
                    append_event(conn, event_type=EventType.FILTER_APPLIED.value, entity_id=run.run_id,
                                 plan_id=run.plan_id, plan_version=run.plan_version,
                                 dataset_id=dataset_id, payload=filter_item)
                result_map = {result.hypothesis_id: result for result in run.results}
                for family in plan_payload.get("correction_families", []):
                    complete = all(hid in result_map and result_map[hid].adjusted_p_value is not None
                                   for hid in family["hypothesis_ids"])
                    append_event(conn, event_type=(EventType.CORRECTION_APPLIED.value if complete else EventType.CORRECTION_SKIPPED.value),
                                 entity_id=run.run_id, plan_id=run.plan_id,
                                 plan_version=run.plan_version, dataset_id=dataset_id,
                                 payload={"family_id": family["family_id"], "method": family["method"],
                                 "alpha": family["alpha"], "hypothesis_ids": family["hypothesis_ids"],
                                 "applied": complete,
                                 "reason": None if complete else "At least one planned hypothesis failed; partial family correction was not applied."})
            append_event(conn, event_type=EventType.AUDIT_COMPLETED.value, entity_id=run.run_id,
                         plan_id=run.plan_id, plan_version=run.plan_version, dataset_id=dataset_id,
                         payload={"passed": run.audit.passed, "finding_count": len(run.audit.findings)})

    def get_run(self, run_id: str) -> dict:
        with self._connect() as conn:
            row = conn.execute("SELECT run_json FROM analysis_runs WHERE run_id = ?", (run_id,)).fetchone()
        if not row:
            raise KeyError(f"Analysis run not found: {run_id}")
        return json.loads(row["run_json"])

    def list_versions(self, plan_id: str) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT plan_id, version, status, plan_hash, parent_version, created_at FROM plan_versions WHERE plan_id = ? ORDER BY version", (plan_id,)).fetchall()
        return [dict(row) for row in rows]

    def list_runs(self, plan_id: str) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT run_id, plan_id, plan_version, classification, created_at FROM analysis_runs WHERE plan_id = ? ORDER BY created_at", (plan_id,)).fetchall()
        return [dict(row) for row in rows]

    def list_events(self, plan_id: str | None = None) -> list[dict]:
        with self._connect() as conn:
            if plan_id:
                rows = conn.execute("SELECT * FROM events WHERE plan_id = ? ORDER BY sequence", (plan_id,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM events ORDER BY sequence").fetchall()
        output = []
        for row in rows:
            item = dict(row)
            item["payload"] = json.loads(item.pop("payload_json"))
            output.append(item)
        return output

    def verify_ledger(self) -> tuple[bool, str | None]:
        with self._connect() as conn:
            return verify_event_chain(conn)
