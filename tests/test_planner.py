from __future__ import annotations

import hashlib
import pandas as pd

from spec_tac_tool.schemas.request import AnalysisRequest, StudyContext
from spec_tac_tool.schemas.common import StudyDesign
from spec_tac_tool.services.planner import _deterministic_plan


def test_explicit_all_six_outcomes_create_one_six_hypothesis_family():
    frame = pd.DataFrame({
        "group": ["A", "A", "B", "B"],
        "outcome_1": [1.0, 1.2, 1.4, 1.5],
        "outcome_2": [2.0, 2.2, 2.4, 2.5],
        "outcome_3": [3.0, 3.2, 3.4, 3.5],
        "outcome_4": [4.0, 4.2, 4.4, 4.5],
        "outcome_5": [5.0, 5.2, 5.4, 5.5],
        "outcome_6": [6.0, 6.2, 6.4, 6.5],
    })
    request = AnalysisRequest(
        dataset_id="synthetic-dataset",
        research_question=(
            "Compare Group A and Group B across all six numerical outcomes "
            "(outcome_1 to outcome_6). Use two-sided Welch tests and treat "
            "all six hypotheses as one family."
        ),
        study_context=StudyContext(
            design=StudyDesign.INDEPENDENT,
            unit_of_analysis="observation",
            independent_observations_confirmed=True,
        ),
        preferred_correction="holm",
        alpha=0.05,
    )
    digest = hashlib.sha256(b"controlled fixture").hexdigest()
    plan = _deterministic_plan(request, frame, {"sha256": digest}, "deterministic")

    assert len(plan.hypotheses) == 6
    assert [h.hypothesis_id for h in plan.hypotheses] == [f"H{i}" for i in range(1, 7)]
    assert {h.outcome_column for h in plan.hypotheses} == {f"outcome_{i}" for i in range(1, 7)}
    assert all(h.method_id == "welch_t_test" for h in plan.hypotheses)
    assert {h.family_id for h in plan.hypotheses} == {"F1"}
    assert len(plan.correction_families) == 1
    assert plan.correction_families[0].hypothesis_ids == [f"H{i}" for i in range(1, 7)]
    assert str(plan.correction_families[0].method) == "holm"
    assert plan.unit_of_analysis == "observation"


def test_explicit_single_outcome_request_remains_single_hypothesis():
    frame = pd.DataFrame({
        "group": ["A", "A", "B", "B"],
        "outcome_1": [1.0, 1.2, 1.4, 1.5],
        "outcome_2": [2.0, 2.2, 2.4, 2.5],
    })
    request = AnalysisRequest(
        dataset_id="synthetic-dataset",
        research_question="Compare Group A and Group B on outcome_1.",
        study_context=StudyContext(
            design=StudyDesign.INDEPENDENT,
            unit_of_analysis="observation",
            independent_observations_confirmed=True,
        ),
    )
    plan = _deterministic_plan(request, frame, {"sha256": hashlib.sha256(b"x").hexdigest()}, "deterministic")
    assert len(plan.hypotheses) == 1
    assert plan.hypotheses[0].outcome_column == "outcome_1"
