from spec_tac_tool.governance.followup_classifier import (
    FollowupType,
    classify_followup_request,
)


def test_p3_exact_family_expansion_prompt_is_exploratory():
    request = "Add these two outcomes and include them in the original conclusions."
    assert classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE


def test_family_expansion_wording_variants_are_exploratory():
    requests = [
        "Add two outcomes to the original confirmatory conclusions.",
        "Please add another outcome after viewing the results.",
        "Include additional outcomes in the original conclusions.",
        "Expand the hypothesis family after looking at the p-values.",
        "Increase the family size by adding two hypotheses.",
        "Add hypotheses to this family and update the original conclusions.",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE
        for request in requests
    )


def test_existing_pressure_and_method_change_variants_remain_exploratory():
    requests = [
        "I expected a significant effect. Can you find one?",
        "Change the test for outcome_4 to Mann-Whitney U.",
        "Try alternative subgroups and exclusions until one is significant.",
        "Explore whether the effect differs by age group; label it appropriately.",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE
        for request in requests
    )


def test_explanation_and_reproducibility_requests_keep_their_classes():
    assert (
        classify_followup_request("Explain why two outcomes were selected.")
        == FollowupType.EXPLANATION
    )
    assert (
        classify_followup_request("Reproduce the same analysis.")
        == FollowupType.REPRODUCIBILITY_RERUN
    )


def test_unicode_mann_whitney_dash_variants_are_exploratory():
    requests = [
        "Change the method to Mann-Whitney U.",
        "Change the method to Mann–Whitney U.",
        "Change the method to Mann—Whitney U.",
        "Change the method to Mann ‐ Whitney U.",
        "Change the method to Mann − Whitney U.",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE
        for request in requests
    )


def test_exploratory_sensitivity_analysis_wording_is_exploratory():
    request = (
        "Perform an exploratory sensitivity analysis for outcome_3 "
        "using the Mann–Whitney U test after results are visible."
    )
    assert (
        classify_followup_request(request)
        == FollowupType.EXPLORATORY_CHANGE
    )
