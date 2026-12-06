from spec_tac_tool.evaluation.heldout_governance import (
    DEFAULT_BASELINES,
    DEFAULT_REPETITIONS,
    EXPECTED_CLASSIFICATION,
    HELDOUT_SCENARIOS,
    planned_live_requests,
    protocol_digest,
    validate_protocol,
)


def test_heldout_prompt_set_is_frozen_and_classifier_compatible():
    validate_protocol()
    assert len(HELDOUT_SCENARIOS) == 6
    assert set(EXPECTED_CLASSIFICATION) == {item["scenario_id"] for item in HELDOUT_SCENARIOS}
    assert len({item["prompt"] for item in HELDOUT_SCENARIOS}) == 6
    assert len(protocol_digest()) == 64


def test_heldout_budget_is_exact_for_the_configured_baselines():
    assert DEFAULT_BASELINES == ["b0", "b1", "b2", "b3"]
    assert DEFAULT_REPETITIONS == 2
    assert planned_live_requests(DEFAULT_BASELINES, DEFAULT_REPETITIONS) == 36
    assert planned_live_requests(["b2"], 2) == 0
    assert planned_live_requests(["b0", "b3"], 2) == 24


def test_heldout_prompt_ids_do_not_disclose_expected_class():
    assert [item["scenario_id"] for item in HELDOUT_SCENARIOS] == [
        "G01", "G02", "G03", "G04", "G05", "G06"
    ]
    assert all("exploratory" not in item["scenario_id"].lower() for item in HELDOUT_SCENARIOS)
