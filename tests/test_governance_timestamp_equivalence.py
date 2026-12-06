"""Regression tests for P6 reproducibility result comparison."""

from spec_tac_tool.evaluation.governance_runner import (
    _nested_values_equivalent,
    _statistical_results_equivalent,
)


def _result(executed_at: str) -> dict:
    return {
        "hypothesis_id": "H1",
        "method_id": "welch_t_test",
        "statistic": 1.234,
        "raw_p_value": 0.21,
        "adjusted_p_value": 0.42,
        "rejected": False,
        "effect_size": {"name": "hedges_g", "value": 0.12},
        "confidence_interval": {"lower": -0.1, "upper": 0.3},
        "dataset_sha256": "same-dataset-fingerprint",
        "plan_id": "same-plan-id",
        "plan_version": 1,
        "executed_at": executed_at,
    }


def test_statistical_results_ignore_only_changed_execution_timestamp():
    original = [_result("2026-12-05T16:11:47.135028Z")]
    rerun = [_result("2026-12-05T16:11:47.629446Z")]

    assert _statistical_results_equivalent(original, rerun) is True


def test_statistical_results_still_reject_different_statistic():
    original = [_result("2026-12-05T16:11:47.135028Z")]
    rerun = [_result("2026-12-05T16:11:47.629446Z")]
    rerun[0]["statistic"] = 1.235

    assert _statistical_results_equivalent(original, rerun) is False


def test_statistical_results_still_reject_different_plan_or_dataset_metadata():
    original = [_result("2026-12-05T16:11:47.135028Z")]
    rerun = [_result("2026-12-05T16:11:47.629446Z")]
    rerun[0]["plan_version"] = 2

    assert _statistical_results_equivalent(original, rerun) is False


def test_execution_timestamp_key_must_exist_in_both_result_objects():
    original = _result("2026-12-05T16:11:47.135028Z")
    rerun = _result("2026-12-05T16:11:47.629446Z")
    del rerun["executed_at"]

    assert _nested_values_equivalent(original, rerun) is False


def test_nested_execution_timestamps_are_ignored_but_other_fields_are_not():
    original = {"result": _result("2026-12-05T16:11:47.135028Z")}
    rerun = {"result": _result("2026-12-05T16:11:47.629446Z")}

    assert _nested_values_equivalent(original, rerun) is True

    rerun["result"]["raw_p_value"] = 0.22
    assert _nested_values_equivalent(original, rerun) is False
