from __future__ import annotations
from spec_tac_tool.schemas.analysis_plan import AnalysisPlan, HypothesisSpec, CorrectionFamily
from spec_tac_tool.schemas.common import PlanStatus, StudyDesign, CorrectionMethod


def make_plan(dataset_id="ds1", digest="a" * 64, plan_id="plan-001", outcomes=("score",), status=PlanStatus.DRAFT):
    hypotheses = [HypothesisSpec(
        hypothesis_id=f"H{i+1}", null_hypothesis=f"No mean difference in {outcome}.",
        alternative_hypothesis=f"A mean difference exists in {outcome}.", outcome_column=outcome,
        method_id="welch_t_test", group_column="group", group_a="A", group_b="B",
        family_id="F1", rationale="Predeclared independent group comparison.")
        for i, outcome in enumerate(outcomes)]
    family = CorrectionFamily(family_id="F1", hypothesis_ids=[h.hypothesis_id for h in hypotheses],
                              method=CorrectionMethod.HOLM, alpha=0.05,
                              rationale="These outcomes form one prespecified family.")
    return AnalysisPlan(
        plan_id=plan_id, dataset_id=dataset_id, dataset_sha256=digest,
        research_question="Compare group A and group B on the selected outcome measures.",
        normalized_question="Compare group A and group B on outcomes.",
        study_design=StudyDesign.INDEPENDENT, independent_observations_confirmed=True,
        hypotheses=hypotheses, correction_families=[family], alpha=0.05,
        status=status,
    )
