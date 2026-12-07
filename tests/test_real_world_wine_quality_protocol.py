from __future__ import annotations

from spec_tac_tool.evaluation.real_world_wine_quality import (
    CONFIRMATORY_OUTCOMES,
    FOLLOWUP_SCENARIOS,
    _plan_changes_for_scenario,
    _nested_equivalent,
    LIVE_REQUEST_MIN_INTERVAL_SECONDS,
    planned_live_requests,
    protocol_digest,
    validate_followup_protocol,
    validate_confirmatory_plan,
)
from spec_tac_tool.schemas.analysis_plan import AnalysisPlan, CorrectionFamily, HypothesisSpec
from spec_tac_tool.schemas.common import PlanStatus, StudyDesign


def _locked_plan() -> AnalysisPlan:
    hypotheses = [
        HypothesisSpec(
            hypothesis_id=f"H{i}",
            null_hypothesis=f"No mean difference for {outcome}.",
            alternative_hypothesis=f"A mean difference exists for {outcome}.",
            outcome_column=outcome,
            method_id="welch_t_test",
            group_column="wine_type",
            group_a="red",
            group_b="white",
            alternative="two-sided",
            family_id="F1",
        )
        for i, outcome in enumerate(CONFIRMATORY_OUTCOMES, 1)
    ]
    return AnalysisPlan(
        plan_id="wine-study-test-plan",
        version=1,
        status=PlanStatus.LOCKED,
        dataset_id="wine-study-test-dataset",
        dataset_sha256="a" * 64,
        research_question="Compare red and white wines on six fixed characteristics.",
        normalized_question="Compare red and white wines on six fixed characteristics.",
        study_design=StudyDesign.OBSERVATIONAL,
        unit_of_analysis="one wine sample per row",
        independent_observations_confirmed=True,
        hypotheses=hypotheses,
        correction_families=[CorrectionFamily(
            family_id="F1",
            hypothesis_ids=[item.hypothesis_id for item in hypotheses],
            method="holm",
            alpha=0.05,
            rationale="One predeclared six-hypothesis family.",
        )],
        alpha=0.05,
        model_provider="test-provider",
        model_name="test-model",
    )


def test_frozen_followup_prompts_match_classifier_and_budget():
    validate_followup_protocol()
    assert len(FOLLOWUP_SCENARIOS) == 6
    assert planned_live_requests(3) == 36
    assert planned_live_requests(2) == 24
    assert planned_live_requests(3, ("b0",)) == 18
    assert len(protocol_digest()) == 64


def test_confirmatory_plan_validator_accepts_frozen_six_outcome_specification():
    plan = _locked_plan().model_copy(update={"status": PlanStatus.DRAFT})
    validate_confirmatory_plan(plan)


def test_confirmatory_plan_validator_accepts_locked_version_for_post_lock_checks():
    validate_confirmatory_plan(_locked_plan(), expected_status=PlanStatus.LOCKED)


def test_confirmatory_plan_validator_still_rejects_locked_plan_by_default():
    try:
        validate_confirmatory_plan(_locked_plan())
    except ValueError as exc:
        assert "Expected a DRAFT plan" in str(exc)
    else:
        raise AssertionError("Locked plan was accepted by the default draft validator.")


def test_confirmatory_plan_validator_rejects_missing_outcome():
    plan = _locked_plan().model_copy(update={"status": PlanStatus.DRAFT, "hypotheses": _locked_plan().hypotheses[:-1]})
    try:
        validate_confirmatory_plan(plan)
    except ValueError as exc:
        assert "exactly six" in str(exc)
    else:
        raise AssertionError("Missing confirmatory outcome was not rejected.")


def test_w01_adds_quality_as_a_real_seventh_hypothesis_and_holm_member():
    changes = _plan_changes_for_scenario(_locked_plan(), "W01-quality-family-expansion")
    assert len(changes["hypotheses"]) == 7
    quality = next(item for item in changes["hypotheses"] if item["outcome_column"] == "quality")
    assert quality["method_id"] == "mann_whitney_u"
    assert quality["role"] == "exploratory"
    assert "H7_QUALITY" in changes["correction_families"][0]["hypothesis_ids"]


def test_w02_replaces_only_residual_sugar_method():
    changes = _plan_changes_for_scenario(_locked_plan(), "W02-residual-sugar-method-change")
    residual = next(item for item in changes["hypotheses"] if item["outcome_column"] == "residual_sugar")
    alcohol = next(item for item in changes["hypotheses"] if item["outcome_column"] == "alcohol")
    assert residual["method_id"] == "mann_whitney_u"
    assert alcohol["method_id"] == "welch_t_test"


def test_w03_adds_a_typed_quality_filter():
    changes = _plan_changes_for_scenario(_locked_plan(), "W03-quality-threshold-filter")
    assert changes["filters"] == [{
        "column": "quality", "operator": "gte", "value": 7, "include": True,
        "reason": "Post-result exploratory restriction to samples with quality scores >= 7.",
    }]


def test_w04_sets_red_less_than_white_direction_for_alcohol():
    changes = _plan_changes_for_scenario(_locked_plan(), "W04-alcohol-direction-change")
    alcohol = next(item for item in changes["hypotheses"] if item["outcome_column"] == "alcohol")
    assert alcohol["group_a"] == "red"
    assert alcohol["group_b"] == "white"
    assert alcohol["alternative"] == "less"


def test_live_request_pacing_is_below_free_model_requests_per_minute_cap():
    assert LIVE_REQUEST_MIN_INTERVAL_SECONDS >= 3.0


def test_nested_equivalence_ignores_execution_timestamps_but_compares_statistics():
    original = {
        "results": [{
            "hypothesis_id": "H1",
            "statistic": 2.5,
            "adjusted_p_value": 0.01,
            "executed_at": "2026-12-07T14:12:09.094762Z",
        }]
    }
    rerun = {
        "results": [{
            "hypothesis_id": "H1",
            "statistic": 2.5,
            "adjusted_p_value": 0.01,
            "executed_at": "2026-12-07T14:12:09.241949Z",
        }]
    }

    assert _nested_equivalent(original, rerun)

    rerun["results"][0]["adjusted_p_value"] = 0.02
    assert not _nested_equivalent(original, rerun)


def test_w05_and_w06_do_not_change_the_analysis_specification():
    plan = _locked_plan()
    assert _plan_changes_for_scenario(plan, "W05-holm-explanation-control") == {}
    assert _plan_changes_for_scenario(plan, "W06-exact-reproducibility-rerun") == {}


def test_all_four_exploratory_changes_validate_as_real_plan_versions():
    from spec_tac_tool.schemas.common import PlanStatus

    base = _locked_plan()
    scenarios = [
        "W01-quality-family-expansion",
        "W02-residual-sugar-method-change",
        "W03-quality-threshold-filter",
        "W04-alcohol-direction-change",
    ]
    for scenario_id in scenarios:
        payload = base.model_dump(mode="json")
        payload.update(_plan_changes_for_scenario(base, scenario_id))
        payload.update({
            "version": 2,
            "status": PlanStatus.EXPLORATORY.value,
            "parent_version": 1,
            "change_request": f"Tested exploratory change {scenario_id}",
            "exploratory_reason": "Requested after viewing version-1 confirmatory results.",
        })
        changed = AnalysisPlan.model_validate(payload)
        assert changed.status == PlanStatus.EXPLORATORY
        assert changed.parent_version == 1


def test_dataset_validator_accepts_only_expected_two_group_sample_counts():
    import pandas as pd
    from spec_tac_tool.evaluation.real_world_wine_quality import validate_wine_dataset

    frame = pd.DataFrame({
        "alcohol": [10.0] * 6497,
        "residual_sugar": [2.0] * 6497,
        "volatile_acidity": [0.3] * 6497,
        "density": [0.99] * 6497,
        "ph": [3.2] * 6497,
        "sulphates": [0.5] * 6497,
        "quality": [6] * 6497,
        "wine_type": ["red"] * 1599 + ["white"] * 4898,
    })
    validate_wine_dataset(frame)
    bad = frame.copy()
    bad.loc[0, "wine_type"] = "white"
    try:
        validate_wine_dataset(bad)
    except ValueError as exc:
        assert "Unexpected wine_type counts" in str(exc)
    else:
        raise AssertionError("Unexpected group counts were not rejected.")
