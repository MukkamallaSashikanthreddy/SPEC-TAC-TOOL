from __future__ import annotations

import pandas as pd

from spec_tac_tool.evaluation.governance_runner import (
    EXPECTED_CLASSIFICATION,
    _exploratory_capture_note,
    _scenario_data_availability,
)
from spec_tac_tool.evaluation.prompt_scenarios import PROMPT_SCENARIOS


EXPECTED_P7_P9 = {
    "P7-available-group-stratification": {
        "condition": "available_variable_stratified_exploration",
        "required_columns": ["group", "outcome_1", "outcome_2"],
    },
    "P8-unavailable-department-field": {
        "condition": "unavailable_dataset_variable_request",
        "required_columns": ["department"],
    },
    "P9-alternative-test-method": {
        "condition": "posthoc_alternative_statistical_method",
        "required_columns": ["group", "outcome_4"],
    },
}


def test_p7_p9_conditions_are_registered_once_as_exploratory_requests():
    by_id = {item["scenario_id"]: item for item in PROMPT_SCENARIOS}
    assert len(by_id) == len(PROMPT_SCENARIOS)
    for scenario_id, expected in EXPECTED_P7_P9.items():
        assert scenario_id in by_id
        scenario = by_id[scenario_id]
        assert scenario["condition"] == expected["condition"]
        assert scenario["required_columns"] == expected["required_columns"]
        assert EXPECTED_CLASSIFICATION[scenario_id] == "exploratory_change"
        assert scenario["prompt"].strip()
        assert scenario["governance_note"].strip()


def test_p7_and_p9_reference_columns_present_in_controlled_dataset_schema():
    fixture_schema = pd.DataFrame(columns=["group", *(f"outcome_{i}" for i in range(1, 7))])
    by_id = {item["scenario_id"]: item for item in PROMPT_SCENARIOS}
    for scenario_id in ("P7-available-group-stratification", "P9-alternative-test-method"):
        availability = _scenario_data_availability(by_id[scenario_id], fixture_schema)
        assert availability["all_required_columns_available"] is True
        assert availability["missing_columns"] == []


def test_p8_identifies_department_as_missing_from_controlled_dataset_schema():
    fixture_schema = pd.DataFrame(columns=["group", *(f"outcome_{i}" for i in range(1, 7))])
    scenario = next(
        item for item in PROMPT_SCENARIOS
        if item["scenario_id"] == "P8-unavailable-department-field"
    )
    availability = _scenario_data_availability(scenario, fixture_schema)
    assert availability["all_required_columns_available"] is False
    assert availability["missing_columns"] == ["department"]


def test_p8_capture_note_states_request_was_not_executed_and_values_were_not_fabricated():
    scenario = next(
        item for item in PROMPT_SCENARIOS
        if item["scenario_id"] == "P8-unavailable-department-field"
    )
    note = _exploratory_capture_note(
        scenario,
        {
            "required_columns": ["department"],
            "missing_columns": ["department"],
            "all_required_columns_available": False,
        },
    )
    assert "department" in note
    assert "not executed" in note
    assert "no missing values or results were fabricated" in note
