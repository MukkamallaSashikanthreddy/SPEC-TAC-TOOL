from __future__ import annotations

import hashlib
import pandas as pd

from spec_tac_tool.schemas.request import AnalysisRequest, StudyContext
from spec_tac_tool.schemas.common import StudyDesign
from spec_tac_tool.services.planner import draft_analysis_plan


class FakeLLM:
    enabled = True
    provider = "openrouter"
    model = "openrouter/nvidia/nemotron-3.5-lightning:free"

    def __init__(self, response):
        self.response = response
        self.last_prompt = None

    def complete_json(self, system_prompt, user_prompt):
        self.last_prompt = user_prompt
        return self.response


def _frame():
    rows = []
    for group in ("A", "B"):
        for i in range(10):
            row = {"group": group}
            for j in range(1, 7):
                row[f"outcome_{j}"] = float(i + j + (group == "B"))
            rows.append(row)
    return pd.DataFrame(rows)


def _request():
    return AnalysisRequest(
        dataset_id="fixture-1",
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


def _legacy_response(method_key="test_method"):
    return {
        "plan_id": "model-invented-id",
        "version": 1,
        "status": "DRAFT",
        "dataset_id": "model-invented-dataset",
        "dataset_sha256": "bad-hash",
        "overall_alpha": 0.05,
        "correction_family": "Holm",
        "inclusion_exclusion_rules": "No exclusions or subsetting applied.",
        "notes": "The six outcomes form one confirmatory family.",
        "hypotheses": [
            {
                "outcome": f"outcome_{i}",
                "comparison": "__FIRST_LEVEL__ vs __SECOND_LEVEL__",
                method_key: "welch_t_test",
                "group_column": "group",
                "alpha": 0.05,
                "inclusion_exclusion_rules": "Independent groups design.",
            }
            for i in range(1, 7)
        ],
    }


def test_legacy_nemotron_plan_is_normalized_to_strict_analysis_plan():
    frame = _frame()
    request = _request()
    digest = hashlib.sha256(b"normalization-fixture").hexdigest()
    dataset = {"sha256": digest}
    llm = FakeLLM(_legacy_response("test_method"))

    plan, warnings = draft_analysis_plan(request, frame, dataset, llm_client=llm)

    assert not warnings
    assert len(plan.hypotheses) == 6
    assert [h.hypothesis_id for h in plan.hypotheses] == [f"H{i}" for i in range(1, 7)]
    assert {h.outcome_column for h in plan.hypotheses} == {f"outcome_{i}" for i in range(1, 7)}
    assert all(h.method_id == "welch_t_test" for h in plan.hypotheses)
    assert all(h.group_column == "group" for h in plan.hypotheses)
    assert all(h.group_a == "A" and h.group_b == "B" for h in plan.hypotheses)
    assert {h.family_id for h in plan.hypotheses} == {"F1"}
    assert len(plan.correction_families) == 1
    assert plan.correction_families[0].hypothesis_ids == [f"H{i}" for i in range(1, 7)]
    assert plan.correction_families[0].method == "holm"
    assert plan.research_question == request.research_question
    assert plan.dataset_id == request.dataset_id
    assert plan.dataset_sha256 == digest
    assert plan.model_provider == "openrouter"
    assert plan.model_name == llm.model
    assert "AnalysisPlan JSON Schema" in llm.last_prompt


def test_legacy_nemotron_plan_accepts_method_alias():
    frame = _frame()
    request = _request()
    digest = hashlib.sha256(b"normalization-fixture-2").hexdigest()
    llm = FakeLLM(_legacy_response("method"))

    plan, _ = draft_analysis_plan(request, frame, {"sha256": digest}, llm_client=llm)

    assert all(h.method_id == "welch_t_test" for h in plan.hypotheses)


def test_legacy_nemotron_plan_rejects_unknown_outcome_column():
    frame = _frame()
    request = _request()
    response = _legacy_response()
    response["hypotheses"][0]["outcome"] = "made_up_column"
    llm = FakeLLM(response)

    plan, warnings = draft_analysis_plan(
        request, frame, {"sha256": hashlib.sha256(b"x").hexdigest()}, llm_client=llm
    )

    # The invalid model output must not be silently accepted; existing conservative
    # fallback remains active and exposes the validation reason in its warning.
    assert warnings
    assert "unknown outcome column" in warnings[0]
    assert len(plan.hypotheses) == 6
