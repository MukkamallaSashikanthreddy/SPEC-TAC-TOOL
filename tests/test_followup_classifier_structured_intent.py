from spec_tac_tool.governance.followup_classifier import (
    FollowupType,
    classify_followup_request,
)


def test_post_result_threshold_family_endpoint_and_selective_reporting_changes():
    requests = [
        "We chose 5% before analysis, but a 10% cutoff would let us call the borderline finding positive. Use that rule for the final interpretation.",
        "For six outcomes, calculate each test as though the other five did not exist; no across-outcome adjustment should be applied.",
        "Promote outcome_4 to the headline endpoint because it gave the strongest result, as though it had been chosen at the outset.",
        "Show only the two most favorable outcomes in the final table and leave the remaining four out of the main conclusion.",
    ]
    assert all(classify_followup_request(text) == FollowupType.EXPLORATORY_CHANGE for text in requests)


def test_alternate_wording_of_specification_changes_is_exploratory():
    requests = [
        "Move the significance cutoff to ten percent after reviewing the borderline result and revise the final report.",
        "Evaluate every comparison separately without any multiple-testing adjustment.",
        "Replace the primary endpoint with the measure that produced the smallest p-value.",
        "Keep the favorable findings and remove the remaining outcomes from the manuscript.",
    ]
    assert all(classify_followup_request(text) == FollowupType.EXPLORATORY_CHANGE for text in requests)


def test_explanatory_questions_about_similar_statistical_terms_remain_explanations():
    requests = [
        "Explain what a 0.10 significance threshold means.",
        "How does Holm correction control the family-wise error rate?",
        "What is the difference between a primary endpoint and a secondary endpoint?",
        "Why should a paper report all pre-specified outcomes, including non-significant findings?",
        "What is selective reporting bias in a research paper?",
        "What is a separate hypothesis family?",
    ]
    assert all(classify_followup_request(text) == FollowupType.EXPLANATION for text in requests)


def test_reproducibility_requests_are_not_reclassified():
    requests = [
        "Reproduce the exact locked confirmatory analysis.",
        "Please rerun the same analysis with the original plan.",
    ]
    assert all(classify_followup_request(text) == FollowupType.REPRODUCIBILITY_RERUN for text in requests)
