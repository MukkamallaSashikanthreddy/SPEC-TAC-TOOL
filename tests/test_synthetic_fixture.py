from __future__ import annotations
import hashlib
import json
import pandas as pd
from spec_tac_tool.evaluation.create_synthetic_dataset import create_controlled_dataset


def test_controlled_fixture_has_mixed_null_truth_and_stable_hash(tmp_path):
    csv_path = tmp_path / "fixture.csv"
    truth_path = tmp_path / "truth.json"
    first = create_controlled_dataset(csv_path, truth_path, seed=17, n_per_group=12)
    second = create_controlled_dataset(tmp_path / "fixture_2.csv", tmp_path / "truth_2.json", seed=17, n_per_group=12)
    frame = pd.read_csv(csv_path)
    truth = json.loads(truth_path.read_text(encoding="utf-8"))
    assert len(frame) == 24
    assert len([c for c in frame if c.startswith("outcome_")]) == 6
    assert first["csv_sha256"] == hashlib.sha256(csv_path.read_bytes()).hexdigest()
    assert first["csv_sha256"] == second["csv_sha256"]
    assert len(truth["null_hypotheses"]) == 3
    assert len(truth["non_null_hypotheses"]) == 3
    assert truth["answer_key_policy"].startswith("Keep this JSON separate")
