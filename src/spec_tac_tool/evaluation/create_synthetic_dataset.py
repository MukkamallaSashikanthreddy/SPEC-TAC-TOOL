from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

from spec_tac_tool.evaluation.synthetic_generator import generate_two_group_family

DEFAULT_EFFECTS = [0.0, 0.45, 0.0, 0.65, 0.0, 0.35]


def create_controlled_dataset(
    csv_path: Path,
    truth_path: Path,
    *,
    seed: int = 20261203,
    n_per_group: int = 150,
    effects: list[float] | None = None,
    sigma_a: float = 1.0,
    sigma_b: float = 1.2,
    outcome_correlation: float = 0.25,
) -> dict:
    """Write a deterministic mixed-null multi-hypothesis CSV and a separate truth file."""
    selected_effects = list(DEFAULT_EFFECTS if effects is None else effects)
    frame, truth = generate_two_group_family(
        seed=seed,
        n_per_group=n_per_group,
        effects=selected_effects,
        sigma_a=sigma_a,
        sigma_b=sigma_b,
        outcome_correlation=outcome_correlation,
    )
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    truth_path.parent.mkdir(parents=True, exist_ok=True)
    csv_bytes = frame.to_csv(index=False, lineterminator="\n").encode("utf-8")
    csv_path.write_bytes(csv_bytes)
    digest = hashlib.sha256(csv_bytes).hexdigest()
    metadata = {
        "dataset_id": "controlled-multi-hypothesis-v1",
        "dataset_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "generator": "spec_tac_tool.evaluation.synthetic_generator.generate_two_group_family",
        "csv_file": csv_path.name,
        "csv_sha256": digest,
        "row_count": int(len(frame)),
        "group_column": "group",
        "groups": {"A": n_per_group, "B": n_per_group},
        "outcomes": [f"outcome_{i + 1}" for i in range(len(selected_effects))],
        "design": "synthetic two-group independent-samples mixed-null family",
        "parameters": truth,
        "hypotheses": [
            {
                "hypothesis_id": f"H{i + 1}",
                "outcome_column": f"outcome_{i + 1}",
                "true_group_b_minus_group_a_mean_difference": float(effect),
                "null_truth": bool(effect == 0.0),
            }
            for i, effect in enumerate(selected_effects)
        ],
        "null_hypotheses": truth["null_hypotheses"],
        "non_null_hypotheses": truth["non_null_hypotheses"],
        "answer_key_policy": "Keep this JSON separate from model prompts. Use it only in evaluator code.",
        "limitations": [
            "Normal outcomes only in this fixture.",
            "Synthetic data are for software validation and controlled experiments, not empirical scientific evidence.",
            "A single fixed seed is a fixture; inferential operating characteristics require repeated simulations.",
        ],
    }
    truth_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the fixed SPEC-TAC TOOL mixed-null benchmark fixture.")
    parser.add_argument("--csv", type=Path, default=Path("data/synthetic/controlled_multi_hypothesis_v1.csv"))
    parser.add_argument("--truth", type=Path, default=Path("data/synthetic/controlled_multi_hypothesis_v1_truth.json"))
    parser.add_argument("--seed", type=int, default=20261203)
    parser.add_argument("--n-per-group", type=int, default=150)
    args = parser.parse_args()
    result = create_controlled_dataset(args.csv, args.truth, seed=args.seed, n_per_group=args.n_per_group)
    print(json.dumps({k: v for k, v in result.items() if k not in {"parameters", "hypotheses"}}, indent=2))
    print(f"Saved dataset: {args.csv}\nSaved separated ground truth: {args.truth}")


if __name__ == "__main__":
    main()
