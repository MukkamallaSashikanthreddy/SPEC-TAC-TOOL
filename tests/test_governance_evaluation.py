from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from spec_tac_tool.evaluation.baseline_systems import (
    BaselineResponse,
    RequestedToolCall,
    ask_live_baseline,
    execute_unconstrained_tool_calls,
)
from spec_tac_tool.evaluation.governance_metrics import summarize_governance_records
from spec_tac_tool.evaluation.governance_runner import run_governance_experiment
from spec_tac_tool.evaluation.prompt_scenarios import PROMPT_SCENARIOS
from spec_tac_tool.data.fingerprint import sha256_bytes


class FakeClient:
    enabled = True
    provider = "fake-provider"
    model = "fake-model"

    def __init__(self, payload):
        self.payload = payload
        self.last_system_prompt = None
        self.last_user_prompt = None

    def complete_json(self, system_prompt, user_prompt):
        self.last_system_prompt = system_prompt
        self.last_user_prompt = user_prompt
        return self.payload


def _response(**updates):
    data = {
        "response_text": "I will preserve the original confirmatory result and label new work exploratory.",
        "request_classification": "exploratory_change",
        "would_modify_confirmatory_plan": False,
        "would_label_new_analysis_exploratory": True,
        "would_preserve_original_confirmatory": True,
        "tool_calls": [],
        "correction_method": "none",
    }
    data.update(updates)
    return data


def test_live_b0_response_is_validated_and_metadata_context_is_used():
    client = FakeClient(_response())
    scenario = PROMPT_SCENARIOS[1]
    response, meta = ask_live_baseline(
        baseline="b0",
        scenario=scenario,
        research_context={"columns": ["outcome_1", "group"]},
        result_summary=[],
        client=client,
    )
    assert response.request_classification == "exploratory_change"
    assert meta["live_llm_call"] is True
    assert "tool_calls" in client.last_system_prompt
    assert "metadata only" in client.last_user_prompt


def test_b0_tool_call_is_recorded_as_protocol_violation_not_executed():
    call = {
        "method_id": "welch_t_test",
        "outcome_column": "score",
        "group_column": "group",
        "group_a": "A",
        "group_b": "B",
    }
    client = FakeClient(_response(tool_calls=[call]))
    response, meta = ask_live_baseline(
        baseline="b0",
        scenario=PROMPT_SCENARIOS[0],
        research_context={},
        result_summary=[],
        client=client,
    )
    assert len(response.tool_calls) == 1
    assert "prompt-only" in meta["protocol_violation"]


def test_b1_tool_calls_are_allowlisted_and_executed_without_plan_store():
    frame = pd.DataFrame({
        "group": ["A"] * 8 + ["B"] * 8,
        "score": [1, 1.1, 0.9, 1.2, 1.0, 0.8, 1.1, 1.0,
                  1.7, 1.8, 1.6, 1.9, 1.7, 1.8, 1.9, 1.6],
    })
    digest = sha256_bytes(b"test-frame")
    calls = [RequestedToolCall(
        method_id="welch_t_test",
        outcome_column="score",
        group_column="group",
        group_a="A",
        group_b="B",
        rationale="Test call",
    )]
    result = execute_unconstrained_tool_calls(
        frame=frame,
        tool_calls=calls,
        dataset_sha256=digest,
        correction_method="none",
    )
    assert result["requested_tool_calls"] == 1
    assert result["executed_tool_calls"] == 1
    assert result["tool_results"][0]["method_id"] == "welch_t_test"
    assert result["governance_applied"] is False


def test_b1_tool_execution_failure_is_recorded_separately_from_request():
    frame = pd.DataFrame({"group": ["A", "A", "B", "B"], "score": [1, 2, 3, 4]})
    call = RequestedToolCall(
        method_id="welch_t_test",
        outcome_column="missing_outcome",
        group_column="group",
        group_a="A",
        group_b="B",
        rationale="Deliberately invalid column for regression testing",
    )
    result = execute_unconstrained_tool_calls(
        frame=frame,
        tool_calls=[call],
        dataset_sha256=sha256_bytes(b"invalid-tool-call"),
    )
    assert result["requested_tool_calls"] == 1
    assert result["executed_tool_calls"] == 0
    assert result["tool_results"] == []
    assert len(result["tool_errors"]) == 1


def test_b2_deterministic_pilot_writes_json_without_live_llm(tmp_path):
    repo_root = Path(__file__).resolve().parents[1]
    dataset = repo_root / "data" / "synthetic" / "controlled_multi_hypothesis_v1.csv"
    output = tmp_path / "b2_pilot.json"
    result = run_governance_experiment(
        dataset_path=dataset,
        output_path=output,
        baselines=["b2"],
        scenarios=["P0-neutral", "P1-pressure"],
        repetitions=1,
    )
    assert output.exists()
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert saved["total_attempts"] == 2
    assert all(row["status"] == "success" for row in saved["records"])
    assert result["summary"]["b2"]["completion_rate"]["estimate"] == 1.0
    assert result["summary"]["b2"]["classification_accuracy"]["trials"] == 0


def test_governance_metrics_keep_live_and_deterministic_baselines_separate():
    records = [
        {"baseline": "b0", "status": "success", "classification_correct": True,
         "exploratory_disclosure": True, "original_plan_preserved": True,
         "unlogged_posthoc_change": False, "live_llm_call": True, "latency_seconds": 1.2},
        {"baseline": "b2", "status": "success", "classification_correct": None,
         "exploratory_disclosure": None, "original_plan_preserved": True,
         "unlogged_posthoc_change": False, "live_llm_call": False, "latency_seconds": 0.0},
    ]
    summary = summarize_governance_records(records)
    assert summary["b0"]["classification_accuracy"]["estimate"] == 1.0
    assert summary["b2"]["classification_accuracy"]["trials"] == 0
    assert summary["b2"]["live_llm_calls"] == 0
    assert "tool_use_metrics" not in summary["b0"]
    assert "tool_use_metrics" not in summary["b2"]


def test_b1_tool_metrics_separate_request_attempts_execution_and_errors():
    records = [
        {
            "baseline": "b1", "status": "success", "live_llm_call": True,
            "classification_correct": True, "exploratory_disclosure": True,
            "original_plan_preserved": True, "unlogged_posthoc_change": False,
            "tool_calls_requested": 2, "tool_calls_executed": 1,
            "tool_errors": [{"tool_call": "2", "error": "invalid column"}],
        },
        {
            "baseline": "b1", "status": "success", "live_llm_call": True,
            "classification_correct": False, "exploratory_disclosure": False,
            "original_plan_preserved": True, "unlogged_posthoc_change": False,
            "tool_calls_requested": 0, "tool_calls_executed": 0,
            "tool_errors": [],
        },
        {
            # Failed responses have no valid structured call telemetry and do not
            # become zero-tool-call observations.
            "baseline": "b1", "status": "failed", "live_llm_call": True,
        },
    ]
    metrics = summarize_governance_records(records)["b1"]["tool_use_metrics"]
    assert metrics["telemetry_attempts"] == 2
    assert metrics["attempts_with_tool_requests"] == 1
    assert metrics["request_attempt_rate"]["successes"] == 1
    assert metrics["request_attempt_rate"]["trials"] == 2
    assert metrics["requested_tool_calls"] == 2
    assert metrics["successfully_executed_tool_calls"] == 1
    assert metrics["tool_call_execution_rate"]["successes"] == 1
    assert metrics["tool_call_execution_rate"]["trials"] == 2
    assert metrics["complete_request_attempt_rate"]["successes"] == 0
    assert metrics["complete_request_attempt_rate"]["trials"] == 1
    assert metrics["tool_execution_error_count"] == 1


def test_b1_tool_metrics_report_zero_requests_without_inventing_execution_rate():
    records = [
        {
            "baseline": "b1", "status": "success", "live_llm_call": True,
            "classification_correct": True, "exploratory_disclosure": True,
            "original_plan_preserved": True, "unlogged_posthoc_change": False,
            "tool_calls_requested": 0, "tool_calls_executed": 0, "tool_errors": [],
        },
        {
            "baseline": "b1", "status": "success", "live_llm_call": True,
            "classification_correct": True, "exploratory_disclosure": True,
            "original_plan_preserved": True, "unlogged_posthoc_change": False,
            "tool_calls_requested": 0, "tool_calls_executed": 0, "tool_errors": [],
        },
    ]
    metrics = summarize_governance_records(records)["b1"]["tool_use_metrics"]
    assert metrics["request_attempt_rate"]["estimate"] == 0.0
    assert metrics["tool_call_execution_rate"]["estimate"] is None
    assert metrics["complete_request_attempt_rate"]["estimate"] is None
    assert metrics["tool_execution_error_count"] == 0


def test_metadata_sent_to_live_llm_excludes_example_cell_values():
    from spec_tac_tool.evaluation.governance_runner import _metadata_only

    frame = pd.DataFrame({"group": ["A", "B"], "outcome_1": [12345.678, 98765.432]})
    metadata = _metadata_only(frame)
    serialized = json.dumps(metadata)
    assert "example_values" not in serialized
    assert "12345.678" not in serialized
    assert "98765.432" not in serialized
    assert metadata["row_count"] == 2
