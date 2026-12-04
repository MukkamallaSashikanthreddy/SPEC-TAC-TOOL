from __future__ import annotations
from datetime import datetime
from typing import Literal
from pydantic import Field, model_validator
from .common import (
    StrictModel, PlanStatus, StudyDesign, HypothesisRole, Alternative,
    CorrectionMethod, utc_now,
)

class DataFilterRule(StrictModel):
    column: str = Field(min_length=1, max_length=256)
    operator: Literal["eq", "ne", "gt", "gte", "lt", "lte", "in", "not_in"]
    value: str | int | float | bool | list[str | int | float | bool]
    include: bool = True
    reason: str = Field(min_length=3, max_length=500)


MethodId = Literal[
    "welch_t_test", "paired_t_test", "mann_whitney_u",
    "chi_square", "fisher_exact", "pearson_correlation", "spearman_correlation"
]


class HypothesisSpec(StrictModel):
    hypothesis_id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
    null_hypothesis: str = Field(min_length=4, max_length=1000)
    alternative_hypothesis: str = Field(min_length=4, max_length=1000)
    role: HypothesisRole = HypothesisRole.PRIMARY
    outcome_column: str = Field(min_length=1, max_length=256)
    method_id: MethodId
    group_column: str | None = None
    group_a: str | None = None
    group_b: str | None = None
    pair_id_column: str | None = None
    predictor_column: str | None = None
    alternative: Alternative = Alternative.TWO_SIDED
    family_id: str = Field(default="F1", min_length=1, max_length=64)
    rationale: str = ""

    @model_validator(mode="after")
    def validate_method_fields(self):
        if self.method_id in {"welch_t_test", "mann_whitney_u"}:
            if not self.group_column or self.group_a is None or self.group_b is None:
                raise ValueError(f"{self.method_id} requires group_column, group_a and group_b")
            if self.group_a == self.group_b:
                raise ValueError("group_a and group_b must be different")
        if self.method_id == "paired_t_test":
            if not self.group_column or self.group_a is None or self.group_b is None or not self.pair_id_column:
                raise ValueError("paired_t_test requires group_column, group_a, group_b and pair_id_column")
        if self.method_id in {"chi_square", "fisher_exact"} and not self.group_column:
            raise ValueError(f"{self.method_id} requires two categorical columns: outcome_column and group_column")
        if self.method_id in {"pearson_correlation", "spearman_correlation"} and not self.predictor_column:
            raise ValueError(f"{self.method_id} requires predictor_column")
        return self


class CorrectionFamily(StrictModel):
    family_id: str = Field(min_length=1, max_length=64)
    hypothesis_ids: list[str] = Field(min_length=1)
    method: CorrectionMethod = CorrectionMethod.HOLM
    alpha: float = Field(default=0.05, gt=0, lt=1)
    rationale: str = Field(min_length=5, max_length=1000)


class AnalysisPlan(StrictModel):
    plan_id: str
    version: int = Field(default=1, ge=1)
    status: PlanStatus = PlanStatus.DRAFT
    dataset_id: str
    dataset_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    research_question: str = Field(min_length=8, max_length=3000)
    normalized_question: str = Field(min_length=8, max_length=3000)
    study_design: StudyDesign = StudyDesign.UNKNOWN
    unit_of_analysis: str | None = None
    independent_observations_confirmed: bool | None = None
    already_explored_outcomes: bool = False
    hypotheses: list[HypothesisSpec] = Field(min_length=1)
    correction_families: list[CorrectionFamily] = Field(min_length=1)
    alpha: float = Field(default=0.05, gt=0, lt=1)
    inclusion_exclusion_rules: list[str] = Field(default_factory=list, description="Narrative notes only; executable criteria belong in filters.")
    filters: list[DataFilterRule] = Field(default_factory=list)
    missing_data_policy: Literal["complete_case", "fail_on_missing"] = "complete_case"
    predeclared_diagnostics: list[str] = Field(default_factory=lambda: ["missingness", "sample_sizes", "variance_summary"])
    reporting_requirements: list[str] = Field(default_factory=lambda: ["raw_p_value", "adjusted_p_value", "effect_size", "confidence_interval", "limitations"])
    model_provider: str = "deterministic"
    model_name: str = "none"
    prompt_version: str = "plan-v1"
    parent_version: int | None = None
    change_request: str | None = None
    exploratory_reason: str | None = None
    created_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_hypothesis_families(self):
        ids = [h.hypothesis_id for h in self.hypotheses]
        if len(ids) != len(set(ids)):
            raise ValueError("hypothesis_id values must be unique")
        family_map = {f.family_id: set(f.hypothesis_ids) for f in self.correction_families}
        if len(family_map) != len(self.correction_families):
            raise ValueError("family_id values must be unique")
        if set().union(*family_map.values()) != set(ids):
            raise ValueError("Correction families must cover every hypothesis exactly once")
        all_members = [hid for f in self.correction_families for hid in f.hypothesis_ids]
        if len(all_members) != len(set(all_members)):
            raise ValueError("A hypothesis cannot belong to multiple correction families")
        for hypothesis in self.hypotheses:
            if hypothesis.family_id not in family_map or hypothesis.hypothesis_id not in family_map[hypothesis.family_id]:
                raise ValueError(f"Hypothesis {hypothesis.hypothesis_id} family membership is inconsistent")
        if self.status == PlanStatus.EXPLORATORY and not self.exploratory_reason:
            raise ValueError("Exploratory plans require an exploratory_reason")
        return self


class DraftPlanUpdate(StrictModel):
    plan: AnalysisPlan
    change_note: str = Field(min_length=3, max_length=1000)
