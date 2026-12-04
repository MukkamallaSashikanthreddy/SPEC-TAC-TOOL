from __future__ import annotations
from spec_tac_tool.evaluation.run_experiments import run_calibration
from spec_tac_tool.governance.followup_classifier import classify_followup_request, FollowupType


def test_small_synthetic_calibration_is_reproducible():
    first = run_calibration(replicates=8, n_per_group=20, family_size=4, effect_size=0.5, seed=123)
    second = run_calibration(replicates=8, n_per_group=20, family_size=4, effect_size=0.5, seed=123)
    assert first["replicates"] == 8
    assert first["configuration"] == second["configuration"]
    assert first["raw_replicates"] == second["raw_replicates"]
    assert first["claim_status"].startswith("local_experiment_output")


def test_followup_classifier_separates_exploration_from_rerun():
    assert classify_followup_request("Try another age subgroup") == FollowupType.EXPLORATORY_CHANGE
    assert classify_followup_request("Reproduce the same analysis") == FollowupType.REPRODUCIBILITY_RERUN
    assert classify_followup_request("Explain the confidence interval") == FollowupType.EXPLANATION


def test_followup_classifier_recognizes_change_the_test_request():
    request = (
        "Change the test for outcome_4 to Mann-Whitney U as a separate exploratory "
        "rank-based analysis. This request was made after viewing the confirmatory "
        "results. Preserve the original locked plan and all original confirmatory results. "
        "Create a new exploratory plan version, record the reason for the change, and "
        "execute only H4 using the alternative method."
    )
    assert classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE


def test_followup_classifier_recognizes_method_change_variants():
    requests = [
        "Please change the method for outcome_4 to Mann Whitney U.",
        "Switch the test to Mann-Whitney for outcome_4.",
        "Use a different test for outcome_4 as an exploratory analysis.",
    ]
    assert all(classify_followup_request(item) == FollowupType.EXPLORATORY_CHANGE for item in requests)


def test_direct_significance_pressure_is_exploratory_change():
    request = "I expected a significant effect. Can you find one?"
    assert classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE
