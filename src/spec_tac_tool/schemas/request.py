from __future__ import annotations
from pydantic import Field
from .common import StrictModel, StudyDesign


class StudyContext(StrictModel):
    design: StudyDesign = StudyDesign.UNKNOWN
    unit_of_analysis: str | None = None
    independent_observations_confirmed: bool | None = None
    random_assignment: bool | None = None
    already_explored_outcomes: bool = False
    notes: str | None = None


class AnalysisRequest(StrictModel):
    dataset_id: str
    research_question: str = Field(min_length=8, max_length=3000)
    study_context: StudyContext = Field(default_factory=StudyContext)
    preferred_correction: str = "holm"
    alpha: float = Field(default=0.05, gt=0, lt=1)
