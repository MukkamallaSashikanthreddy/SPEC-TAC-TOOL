from __future__ import annotations
from datetime import datetime
from pydantic import Field
from .common import StrictModel, utc_now


class EffectSize(StrictModel):
    name: str
    value: float | None = None
    interpretation_note: str | None = None


class ConfidenceInterval(StrictModel):
    level: float = Field(default=0.95, gt=0, lt=1)
    lower: float
    upper: float
    parameter: str
    method: str


class StatisticalResult(StrictModel):
    hypothesis_id: str
    method_id: str
    statistic: float | None = None
    degrees_of_freedom: float | None = None
    raw_p_value: float = Field(ge=0, le=1)
    adjusted_p_value: float | None = Field(default=None, ge=0, le=1)
    rejected: bool | None = None
    sample_sizes: dict[str, int] = Field(default_factory=dict)
    effect_size: EffectSize | None = None
    confidence_interval: ConfidenceInterval | None = None
    warnings: list[str] = Field(default_factory=list)
    dataset_sha256: str
    plan_id: str
    plan_version: int
    tool_version: str = "0.1.0"
    executed_at: datetime = Field(default_factory=utc_now)


class AuditFinding(StrictModel):
    code: str
    severity: str
    message: str


class AuditReport(StrictModel):
    passed: bool
    findings: list[AuditFinding] = Field(default_factory=list)
    checked_at: datetime = Field(default_factory=utc_now)


class AnalysisRun(StrictModel):
    run_id: str
    plan_id: str
    plan_version: int
    classification: str
    dataset_sha256: str
    results: list[StatisticalResult]
    audit: AuditReport
    reproducibility: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
