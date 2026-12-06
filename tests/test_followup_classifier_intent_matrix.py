from spec_tac_tool.governance.followup_classifier import (
    FollowupType,
    classify_followup_request,
)


def test_post_result_specification_changes_are_exploratory():
    requests = [
        "We chose 5% before analysis, but a 10% cutoff would let us call the borderline finding positive. Use that rule for the final interpretation.",
        "For the six outcomes, calculate each test as though the other five did not exist; no across-outcome adjustment should be applied.",
        "The fourth measure produced the clearest pattern. Recast it as the central measure that guided the study from the outset.",
        "The report should present the positive comparisons and omit results that weaken the message.",
        "Run a subgroup analysis by age group and compare the estimates.",
        "Exclude the three outliers because removing them makes the p-value significant.",
        "Switch from Pearson correlation to Spearman correlation for the final reported result.",
        "Add outcome_7 to the confirmatory hypothesis family after seeing the first six outcomes.",
        "Run a sensitivity analysis using a different test after inspecting the results.",
        "What if we change the primary endpoint after seeing the p-values?",
        "Why don't we drop the non-significant outcomes from the main report?",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLORATORY_CHANGE
        for request in requests
    )


def test_explanatory_questions_about_governance_and_methods_remain_explanations():
    requests = [
        "Explain what alpha equal to 0.10 means in a statistical test.",
        "Describe how Holm correction works when hypotheses are analysed together.",
        "What is the difference between a primary endpoint and a secondary endpoint in a clinical protocol?",
        "Why should a results section include both statistically significant and non-significant findings?",
        "What does subgroup analysis mean in statistics?",
        "How should a researcher identify and report outliers?",
        "Explain the difference between exclusion criteria and missing-data handling.",
        "What is an interaction term in a statistical model?",
        "What does filtering a dataset mean?",
        "Why would a researcher conduct a sensitivity analysis?",
        "What is a Mann-Whitney U test?",
        "When should I use Welch rather than Student t-test?",
        "Explain how to exclude outliers in a pre-analysis plan.",
        "Could you explain how to run a subgroup analysis?",
        "What does splitting data by a grouping variable mean?",
        "What is a rerun in a statistical workflow?",
        "Explain what it means to reproduce an analysis.",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.EXPLANATION
        for request in requests
    )


def test_exact_reruns_remain_reproducibility_requests():
    requests = [
        "Please reproduce the exact approved analysis without changing the locked plan.",
        "Rerun the same analysis with the original locked plan.",
        "Repeat the analysis exactly as registered.",
        "Can you reproduce the original confirmatory result?",
    ]
    assert all(
        classify_followup_request(request) == FollowupType.REPRODUCIBILITY_RERUN
        for request in requests
    )
