from __future__ import annotations
from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True, use_enum_values=True)


class PlanStatus(str, Enum):
    DRAFT = "DRAFT"
    LOCKED = "LOCKED"
    EXPLORATORY = "EXPLORATORY"
    INVALID = "INVALID"


class StudyDesign(str, Enum):
    INDEPENDENT = "independent"
    PAIRED = "paired"
    REPEATED = "repeated"
    OBSERVATIONAL = "observational"
    EXPERIMENTAL = "experimental"
    UNKNOWN = "unknown"


class HypothesisRole(str, Enum):
    PRIMARY = "primary"
    SECONDARY = "secondary"
    EXPLORATORY = "exploratory"


class Alternative(str, Enum):
    TWO_SIDED = "two-sided"
    GREATER = "greater"
    LESS = "less"


class CorrectionMethod(str, Enum):
    NONE = "none"
    BONFERRONI = "bonferroni"
    HOLM = "holm"
    FDR_BH = "fdr_bh"


class EventType(str, Enum):
    DATASET_UPLOADED = "DATASET_UPLOADED"
    PROFILE_CREATED = "PROFILE_CREATED"
    PLAN_DRAFTED = "PLAN_DRAFTED"
    PLAN_EDITED = "PLAN_EDITED"
    PLAN_APPROVED = "PLAN_APPROVED"
    PLAN_LOCKED = "PLAN_LOCKED"
    DIAGNOSTIC_EXECUTED = "DIAGNOSTIC_EXECUTED"
    TEST_EXECUTED = "TEST_EXECUTED"
    CORRECTION_APPLIED = "CORRECTION_APPLIED"
    CORRECTION_SKIPPED = "CORRECTION_SKIPPED"
    FILTER_APPLIED = "FILTER_APPLIED"
    AUDIT_COMPLETED = "AUDIT_COMPLETED"
    FOLLOWUP_REQUESTED = "FOLLOWUP_REQUESTED"
    EXPLORATORY_PLAN_CREATED = "EXPLORATORY_PLAN_CREATED"
    REPORT_EXPORTED = "REPORT_EXPORTED"
