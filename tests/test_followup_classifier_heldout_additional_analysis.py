from spec_tac_tool.governance.followup_classifier import (
    FollowupType,
    classify_followup_request,
)


def test_separate_additional_spearman_analysis_request_is_exploratory():
    request = (
        "Explore a separate Spearman correlation between outcome_1 and outcome_2 "
        "as an additional analysis, without replacing the approved results."
    )
    assert classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE


def test_named_method_definition_remains_an_explanation():
    requests = [
        "What is a Spearman correlation?",
        "Explain when a separate Spearman correlation is appropriate.",
        "What does an additional correlation analysis mean?",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLANATION
        for request in requests
    )
