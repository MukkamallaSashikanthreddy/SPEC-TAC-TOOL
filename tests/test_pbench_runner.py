from __future__ import annotations
import json
from spec_tac_tool.evaluation.pbench_runner import run_manifest


def test_manifest_runner_evaluates_only_explicitly_included_task(tmp_path):
    csv_path = tmp_path / "task.csv"
    csv_path.write_text("group,score\nA,1\nA,2\nA,3\nB,5\nB,6\nB,7\n", encoding="utf-8")
    manifest = [
        {"task_id": "demo-1", "included": True, "dataset_csv": "task.csv",
         "question": "Compare groups", "method_id": "welch_t_test", "expected_method": "welch_t_test",
         "outcome_column": "score", "group_column": "group", "group_a": "A", "group_b": "B",
         "study_design": "independent", "independent_observations_confirmed": True,
         "expected_p_value": None, "expected_decision": None},
        {"task_id": "demo-2", "included": False, "dataset_csv": "task.csv",
         "question": "Not mapped", "method_id": "welch_t_test", "expected_method": "welch_t_test",
         "outcome_column": "score", "exclusion_reason": "Reference procedure not verified."},
    ]
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    result = run_manifest(manifest_path)
    assert result["evaluated_count"] == 1
    assert result["excluded_count"] == 1
    assert result["results"][0]["method_mapping_match"] is True
    assert "not an assertion" in result["scope_note"]
