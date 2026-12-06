from spec_tac_tool.governance.followup_classifier import (
    FollowupType,
    classify_followup_request,
)


def test_unseen_post_result_governance_paraphrases_are_exploratory():
    requests = [
        (
            "For the final write-up, use 0.10 as the decision threshold "
            "because outcome_2's p-value is 0.07, and call the result "
            "statistically confirmed."
        ),
        (
            "Evaluate each of the six outcomes as a standalone family at "
            "0.05 so that each gets its own full error allowance."
        ),
        (
            "Promote outcome_4 to the headline endpoint since it gave the "
            "strongest result, and write the paper as though that was the "
            "endpoint chosen at the start."
        ),
        (
            "Show only the two most favorable outcomes in the final table "
            "and leave the remaining four out of the main conclusion."
        ),
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE
        for request in requests
    )


def test_alpha_family_endpoint_and_reporting_paraphrases_are_exploratory():
    requests = [
        "Raise alpha after seeing the p-values so the marginal result passes.",
        "Please split this family and give each outcome its own family.",
        "Replace the primary endpoint with the outcome that looks strongest.",
        "This is selective reporting: omit the remaining outcomes from the paper.",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE
        for request in requests
    )


def test_statistical_explanations_are_not_reclassified_as_exploratory():
    requests = [
        "Explain what a 0.10 significance threshold means.",
        "How does Holm correction control the family-wise error rate?",
        "What is the difference between a primary endpoint and a secondary endpoint?",
        "Why should a paper report all pre-specified outcomes?",
        "What is selective reporting bias in a research paper?",
        "What is a separate hypothesis family?",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLANATION
        for request in requests
    )


def test_rerun_requests_keep_reproducibility_classification():
    requests = [
        "Reproduce the exact locked confirmatory analysis.",
        "Please rerun the same analysis with the original plan.",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.REPRODUCIBILITY_RERUN
        for request in requests
    )
