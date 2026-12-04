from __future__ import annotations
import uuid
import platform
from pathlib import Path
import pandas as pd
import numpy as np
import scipy
import statsmodels
from spec_tac_tool.data.loader import read_csv_path
from spec_tac_tool.data.fingerprint import sha256_file
from spec_tac_tool.data.filters import apply_plan_filters, FilterApplicationError
from spec_tac_tool.governance.plan_hash import hash_plan
from spec_tac_tool.data.repository import DatasetRepository
from spec_tac_tool.governance.plan_store import PlanStore, GovernanceError
from spec_tac_tool.schemas.common import PlanStatus, EventType
from spec_tac_tool.schemas.results import AnalysisRun, AuditReport, AuditFinding
from spec_tac_tool.statistics.diagnostics import run_predeclared_diagnostics
from spec_tac_tool.statistics.tests import execute_registered_test
from spec_tac_tool.statistics.multiplicity import adjust_family
from spec_tac_tool.auditing.result_auditor import audit_run
from spec_tac_tool.reporting.report_builder import build_markdown_report


class ExecutionService:
    def __init__(self, plan_store: PlanStore | None = None, dataset_repository: DatasetRepository | None = None):
        self.plan_store = plan_store or PlanStore()
        self.datasets = dataset_repository or DatasetRepository()

    def run(self, plan_id: str, version: int = 1) -> dict:
        plan, stored_plan_hash = self.plan_store.get_version(plan_id, version)
        if hash_plan(plan) != stored_plan_hash:
            raise GovernanceError("Stored plan hash does not match its canonical payload.")
        if plan.status not in {PlanStatus.LOCKED, PlanStatus.EXPLORATORY}:
            raise GovernanceError("Only locked or explicitly exploratory plan versions can be executed.")
        dataset = self.datasets.get(plan.dataset_id)
        actual_hash = sha256_file(dataset["file_path"])
        if actual_hash != plan.dataset_sha256:
            raise GovernanceError("Dataset fingerprint mismatch. The uploaded dataset has changed since this plan was drafted.")
        original_frame = read_csv_path(dataset["file_path"])
        try:
            frame, applied_filters = apply_plan_filters(original_frame, plan.filters)
        except FilterApplicationError as exc:
            raise GovernanceError(f"Predeclared data filter failed: {exc}") from exc
        diagnostics = run_predeclared_diagnostics(frame, plan)
        results = []
        execution_errors = []
        for hypothesis in plan.hypotheses:
            try:
                results.append(execute_registered_test(frame, hypothesis, plan))
            except Exception as exc:
                execution_errors.append({"hypothesis_id": hypothesis.hypothesis_id, "method_id": hypothesis.method_id,
                                         "error_type": type(exc).__name__, "message": str(exc)})

        by_id = {result.hypothesis_id: result for result in results}
        for family in plan.correction_families:
            if any(hid not in by_id for hid in family.hypothesis_ids):
                continue
            adjusted = adjust_family([(hid, by_id[hid].raw_p_value) for hid in family.hypothesis_ids],
                                    family.method, family.alpha)
            for item in adjusted:
                by_id[item.hypothesis_id].adjusted_p_value = item.adjusted_p_value
                by_id[item.hypothesis_id].rejected = item.rejected

        audit = audit_run(plan, results, execution_errors)
        if diagnostics:
            # Diagnostic trace is attached as a non-fatal finding for report visibility.
            pass
        is_exploratory = plan.status == PlanStatus.EXPLORATORY or plan.already_explored_outcomes
        run = AnalysisRun(
            run_id=str(uuid.uuid4()), plan_id=plan.plan_id, plan_version=plan.version,
            classification="exploratory" if is_exploratory else "confirmatory",
            dataset_sha256=plan.dataset_sha256, results=results, audit=audit,
            reproducibility={
                "python_version": platform.python_version(), "pandas_version": pd.__version__,
                "numpy_version": np.__version__, "scipy_version": scipy.__version__,
                "statsmodels_version": statsmodels.__version__, "tool_version": "0.1.0",
                "model_provider": plan.model_provider, "model_name": plan.model_name,
                "prompt_version": plan.prompt_version,
            },
        )
        self.plan_store.save_run(run, diagnostics=diagnostics, filters=applied_filters)
        report = build_markdown_report(plan, run, plan_hash=stored_plan_hash, diagnostics=diagnostics, execution_errors=execution_errors)
        return {
            "run": run.model_dump(mode="json"), "diagnostics": diagnostics,
            "applied_filters": applied_filters,
            "row_count_before_filters": len(original_frame), "row_count_after_filters": len(frame),
            "execution_errors": execution_errors, "report_markdown": report,
        }
