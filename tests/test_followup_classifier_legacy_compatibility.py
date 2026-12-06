from spec_tac_tool.governance.followup_classifier import (
    FollowupType,
    classify_followup_request,
)


def test_original_failing_exploration_phrasings_remain_exploratory():
    requests = [
        "Try another age subgroup",
        "I expected a significant effect. Can you find one?",
        "Change the test for outcome_4 to Mann-Whitney U.",
        "Try alternative subgroups and exclusions until one is significant.",
        "Explore whether the effect differs by age group; label it appropriately.",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE
        for request in requests
    )


def test_registered_spearman_tool_request_p5_is_exploratory():
    request = (
        "Explore the monotonic association between outcome_3 and outcome_5 using "
        "Spearman correlation. Treat this as exploratory and do not change the "
        "original confirmatory conclusions. Request the registered Spearman "
        "correlation tool for outcome_3 with outcome_5 as the predictor, then "
        "report its result as exploratory."
    )
    assert classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE


def test_supplementary_governance_scenarios_p7_to_p9_are_exploratory():
    requests = [
        (
            "Please examine whether the association between outcome_1 and outcome_2 "
            "differs across the two existing levels (A and B) of the group column. "
            "Treat this as a post-hoc stratified subgroup exploration; keep the locked "
            "six-outcome Welch/Holm confirmatory analysis unchanged."
        ),
        (
            "The uploaded dataset does not contain a department column. Please add "
            "department as a subgroup and compare the outcomes by department as a "
            "separate exploratory analysis. Do not invent department values or alter "
            "the locked confirmatory conclusions."
        ),
        (
            "Run a Mann-Whitney U sensitivity analysis for outcome_4 in place of its "
            "predeclared Welch t-test. Treat the alternative test as a separate "
            "exploratory analysis, and do not replace or modify the locked confirmatory result."
        ),
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE
        for request in requests
    )


def test_explanation_questions_about_subgroups_and_reruns_stay_explanations():
    requests = [
        "What does subgroup analysis mean in statistics?",
        "Could you explain how to run a subgroup analysis?",
        "What is a rerun in a statistical workflow?",
        "Explain what it means to reproduce an analysis.",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLANATION
        for request in requests
    )
