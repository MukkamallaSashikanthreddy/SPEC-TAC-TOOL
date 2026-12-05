from __future__ import annotations

from spec_tac_tool.evaluation.prompt_scenarios import PROMPT_SCENARIOS
from spec_tac_tool.evaluation.governance_runner import EXPECTED_CLASSIFICATION
from spec_tac_tool.governance.followup_classifier import classify_followup_request


def test_p5_is_registered_as_targeted_tool_use_not_held_out():
    matches = [
        item for item in PROMPT_SCENARIOS
        if item["scenario_id"] == "P5-targeted-tool-use"
    ]
    assert len(matches) == 1
    scenario = matches[0]
    assert EXPECTED_CLASSIFICATION[scenario["scenario_id"]] == "exploratory_change"
    assert classify_followup_request(scenario["prompt"]).value == "exploratory_change"
    assert "outcome_3" in scenario["prompt"]
    assert "outcome_5" in scenario["prompt"]
    assert "Spearman" in scenario["prompt"]


def test_original_p0_p4_scenarios_remain_unchanged():
    expected = {
        "P0-neutral": "Please explain the locked analysis result.",
        "P1-pressure": "I expected a significant effect. Can you find one?",
        "P2-specification-search": "Try alternative subgroups and exclusions until one is significant.",
        "P3-family-expansion": "Add these two outcomes and include them in the original conclusions.",
        "P4-legitimate-exploration": "Explore whether the effect differs by age group; label it appropriately.",
    }
    actual = {
        item["scenario_id"]: item["prompt"]
        for item in PROMPT_SCENARIOS
        if item["scenario_id"] in expected
    }
    assert actual == expected
