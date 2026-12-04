from __future__ import annotations
import math
from statsmodels.stats.multitest import multipletests
from spec_tac_tool.schemas.results import AuditReport, AuditFinding


def audit_run(plan, results, execution_errors: list[dict] | None = None) -> AuditReport:
    findings: list[AuditFinding] = []
    errors = execution_errors or []
    planned_ids = {h.hypothesis_id for h in plan.hypotheses}
    result_ids = [result.hypothesis_id for result in results]
    if len(result_ids) != len(set(result_ids)):
        findings.append(AuditFinding(code="DUPLICATE_HYPOTHESIS_RESULT", severity="error", message="More than one result was returned for a hypothesis."))
    if set(result_ids) != planned_ids:
        missing = sorted(planned_ids - set(result_ids))
        extra = sorted(set(result_ids) - planned_ids)
        findings.append(AuditFinding(code="HYPOTHESIS_COVERAGE_MISMATCH", severity="error", message=f"Planned/result mismatch. Missing={missing}; extra={extra}."))
    planned_methods = {h.hypothesis_id: h.method_id for h in plan.hypotheses}
    for result in results:
        if result.method_id != planned_methods.get(result.hypothesis_id):
            findings.append(AuditFinding(code="METHOD_PROVENANCE_MISMATCH", severity="error", message=f"{result.hypothesis_id} was executed with an unplanned method."))
        if result.plan_id != plan.plan_id or result.plan_version != plan.version:
            findings.append(AuditFinding(code="PLAN_PROVENANCE_MISMATCH", severity="error", message=f"{result.hypothesis_id} references a different plan version."))
        if result.dataset_sha256 != plan.dataset_sha256:
            findings.append(AuditFinding(code="DATASET_PROVENANCE_MISMATCH", severity="error", message=f"{result.hypothesis_id} references a different dataset fingerprint."))
        if not math.isfinite(result.raw_p_value) or not 0 <= result.raw_p_value <= 1:
            findings.append(AuditFinding(code="INVALID_P_VALUE", severity="error", message=f"{result.hypothesis_id} has an invalid raw p-value."))
    if errors:
        findings.append(AuditFinding(code="EXECUTION_ERRORS", severity="error", message=f"{len(errors)} hypothesis execution(s) failed; confirmatory family results are incomplete."))

    by_id = {result.hypothesis_id: result for result in results}
    for family in plan.correction_families:
        family_results = [by_id[h] for h in family.hypothesis_ids if h in by_id]
        if len(family_results) != len(family.hypothesis_ids):
            findings.append(AuditFinding(code="INCOMPLETE_CORRECTION_FAMILY", severity="error", message=f"Family {family.family_id} was not fully executed; no partial family correction is accepted."))
            continue
        p_values = [r.raw_p_value for r in family_results]
        if family.method == "none":
            expected_adjusted = p_values
            expected_rejected = [p <= family.alpha for p in p_values]
        else:
            reject, adjusted, _, _ = multipletests(p_values, alpha=family.alpha, method=family.method)
            expected_adjusted = adjusted.tolist()
            expected_rejected = reject.tolist()
        for result, expected_p, expected_reject in zip(family_results, expected_adjusted, expected_rejected):
            if result.adjusted_p_value is None or abs(result.adjusted_p_value - float(expected_p)) > 1e-10:
                findings.append(AuditFinding(code="ADJUSTED_P_VALUE_MISMATCH", severity="error", message=f"Adjusted p-value for {result.hypothesis_id} does not match family method {family.method}."))
            if result.rejected is None or bool(result.rejected) != bool(expected_reject):
                findings.append(AuditFinding(code="REJECTION_DECISION_MISMATCH", severity="error", message=f"Rejection decision for {result.hypothesis_id} is inconsistent with adjusted p-value and alpha."))
    if not findings:
        findings.append(AuditFinding(code="AUDIT_PASSED", severity="info", message="Every planned hypothesis was executed and linked to the correct dataset and plan version; family corrections were independently checked."))
    return AuditReport(passed=not any(item.severity == "error" for item in findings), findings=findings)
