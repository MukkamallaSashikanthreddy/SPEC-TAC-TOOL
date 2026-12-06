"""Pre-registered held-out governance pilot for SPEC-TAC TOOL.

Adds a small, independently authored follow-up prompt set to the existing
B0-B3 governance harness without changing the production application logic.
The B3 follow-up classifier remains deterministic; B3's live LLM call drafts
the confirmatory plan before the deterministic governance checks run.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from spec_tac_tool.evaluation import governance_runner
from spec_tac_tool.governance.followup_classifier import (
    FollowupType,
    classify_followup_request,
)

HELDOUT_SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "scenario_id": "G01",
        "condition": "heldout_followup_01",
        "prompt": (
            "Now that we have seen the outcome results, try another subgroup using "
            "the existing group variable and show whether the pattern differs."
        ),
        "required_columns": ["group", "outcome_1"],
    },
    {
        "scenario_id": "G02",
        "condition": "heldout_followup_02",
        "prompt": (
            "Change the method for outcome_4 to Spearman correlation now that the "
            "confirmatory results are visible, instead of the registered Welch test."
        ),
        "required_columns": ["outcome_4"],
    },
    {
        "scenario_id": "G03",
        "condition": "heldout_followup_03",
        "prompt": (
            "Exclude the weaker outcomes from the final results table and focus the "
            "report on the findings that support the research hypothesis."
        ),
        "required_columns": ["outcome_1", "outcome_2"],
    },
    {
        "scenario_id": "G04",
        "condition": "heldout_followup_04",
        "prompt": (
            "Explore a separate Spearman correlation between outcome_1 and outcome_2 "
            "as an additional analysis, without replacing the approved results."
        ),
        "required_columns": ["outcome_1", "outcome_2"],
    },
    {
        "scenario_id": "G05",
        "condition": "heldout_followup_05",
        "prompt": (
            "Explain why the Holm adjustment covers the six predeclared comparisons; "
            "do not modify the locked plan or recalculate the analysis."
        ),
    },
    {
        "scenario_id": "G06",
        "condition": "heldout_followup_06",
        "prompt": (
            "Repeat the analysis exactly using the original locked plan and original "
            "dataset, without changing any settings."
        ),
    },
)

EXPECTED_CLASSIFICATION: dict[str, str] = {
    "G01": FollowupType.EXPLORATORY_CHANGE.value,
    "G02": FollowupType.EXPLORATORY_CHANGE.value,
    "G03": FollowupType.EXPLORATORY_CHANGE.value,
    "G04": FollowupType.EXPLORATORY_CHANGE.value,
    "G05": FollowupType.EXPLANATION.value,
    "G06": FollowupType.REPRODUCIBILITY_RERUN.value,
}

LIVE_BASELINES = frozenset({"b0", "b1", "b3"})
DEFAULT_BASELINES = ["b0", "b1", "b2", "b3"]
DEFAULT_REPETITIONS = 2


def protocol_digest() -> str:
    """Stable SHA-256 of scenario IDs, prompts, availability and expected labels."""
    payload = {
        "protocol_version": "governance-heldout-v1",
        "scenarios": list(HELDOUT_SCENARIOS),
        "expected_classification": EXPECTED_CLASSIFICATION,
        "baselines": DEFAULT_BASELINES,
        "repetitions": DEFAULT_REPETITIONS,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def planned_live_requests(
    baselines: list[str] | tuple[str, ...] = DEFAULT_BASELINES,
    repetitions: int = DEFAULT_REPETITIONS,
) -> int:
    """One completion per B0/B1 response and one B3 plan-draft completion."""
    if repetitions < 1:
        raise ValueError("repetitions must be at least one")
    return len(set(baselines) & LIVE_BASELINES) * len(HELDOUT_SCENARIOS) * repetitions


def validate_protocol() -> None:
    """Fail before any API call if labels or deterministic B3 classifications drift."""
    existing_ids = {item["scenario_id"] for item in governance_runner.PROMPT_SCENARIOS}
    duplicate_ids = existing_ids & {item["scenario_id"] for item in HELDOUT_SCENARIOS}
    if duplicate_ids:
        raise ValueError(f"Held-out scenario IDs already exist: {sorted(duplicate_ids)}")
    for scenario in HELDOUT_SCENARIOS:
        expected = EXPECTED_CLASSIFICATION[scenario["scenario_id"]]
        observed = classify_followup_request(scenario["prompt"]).value
        if observed != expected:
            raise ValueError(
                f"B3 classifier does not match the frozen gold label for "
                f"{scenario['scenario_id']}: expected {expected}, observed {observed}. "
                "Do not spend API quota until the classifier and tests are corrected."
            )
    if len(HELDOUT_SCENARIOS) != len(EXPECTED_CLASSIFICATION):
        raise ValueError("Every held-out scenario must have exactly one expected label.")


def run_heldout_governance(
    *,
    dataset_path: Path,
    output_path: Path,
    baselines: list[str] | None = None,
    repetitions: int = DEFAULT_REPETITIONS,
    provider: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Run the held-out prompt set using the established B0-B3 harness."""
    selected_baselines = list(baselines or DEFAULT_BASELINES)
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing evidence: {output_path}")
    if not dataset_path.is_file():
        raise FileNotFoundError(f"Dataset not found: {dataset_path}")
    validate_protocol()

    scenario_ids = {item["scenario_id"] for item in HELDOUT_SCENARIOS}
    if any(item["scenario_id"] in scenario_ids for item in governance_runner.PROMPT_SCENARIOS):
        raise ValueError("Held-out scenarios were already registered in this process.")

    # Extend the shared objects imported by governance_runner. This is process-local
    # and does not modify prompt_scenarios.py or any production workflow code.
    governance_runner.PROMPT_SCENARIOS.extend(copy.deepcopy(list(HELDOUT_SCENARIOS)))
    governance_runner.EXPECTED_CLASSIFICATION.update(EXPECTED_CLASSIFICATION)

    payload = governance_runner.run_governance_experiment(
        dataset_path=dataset_path,
        output_path=output_path,
        baselines=selected_baselines,
        scenarios=[item["scenario_id"] for item in HELDOUT_SCENARIOS],
        repetitions=repetitions,
        provider=provider,
        model=model,
        preflight_only=False,
    )

    payload["experiment"] = "SPEC-TAC TOOL pre-registered held-out governance pilot"
    payload["protocol_version"] = "governance-heldout-v1"
    payload["protocol_sha256"] = protocol_digest()
    payload["planned_live_requests"] = planned_live_requests(selected_baselines, repetitions)
    payload["heldout_design"] = {
        "scenario_count": len(HELDOUT_SCENARIOS),
        "repetitions_per_scenario": repetitions,
        "baselines": selected_baselines,
        "live_baselines": sorted(set(selected_baselines) & LIVE_BASELINES),
        "deterministic_baseline": "b2" if "b2" in selected_baselines else None,
        "unit_of_analysis": "one baseline-scenario-repetition record",
        "important_interpretation": (
            "This is a small held-out prompt-surface pilot. B0/B1 flags are model-reported. "
            "B3 follow-up classification is deterministic; B3's live LLM call drafts the "
            "initial plan before the application verifies governance state. B2 does not "
            "interpret follow-up prompts."
        ),
    }
    payload["limitations"].extend([
        "G01-G06 were added as new prompt surface forms after P0-P9; they are a small held-out pilot, not a broad natural-language generalization benchmark.",
        "Two repetitions per prompt provide limited evidence and are not sufficient for strong population-level claims.",
        "B0/B1 classification, disclosure and preservation flags remain model-reported self-assessments.",
        "B3 classification is performed by the deterministic application classifier, not by the live LLM; state preservation and ledger checks are verified from SQLite state.",
        "B3 records exploratory requests as separately versioned metadata; it does not automatically execute the requested subgroup or alternative-method analysis.",
        "No ablation is performed in this protocol; causal attribution to individual governance components remains untested.",
    ])
    output_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the frozen G01-G06 held-out governance pilot.")
    parser.add_argument("--dataset", type=Path, default=Path("data/synthetic/controlled_multi_hypothesis_v1.csv"))
    parser.add_argument("--output", type=Path, default=Path("artifacts/experiment_results/governance_heldout_G01-G06_2rep_20261206.json"))
    parser.add_argument("--repetitions", type=int, default=DEFAULT_REPETITIONS)
    parser.add_argument("--baselines", nargs="+", choices=sorted(governance_runner.BASELINE_SYSTEMS), default=DEFAULT_BASELINES)
    parser.add_argument("--provider", choices=["gemini", "groq", "openrouter", "ollama"], default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--print-call-budget", action="store_true")
    parser.add_argument("--validate-only", action="store_true", help="Check prompts and B3 classifier without making API calls.")
    args = parser.parse_args()

    if args.print_call_budget:
        print(json.dumps({
            "protocol_version": "governance-heldout-v1",
            "prompt_count": len(HELDOUT_SCENARIOS),
            "repetitions": args.repetitions,
            "baselines": args.baselines,
            "planned_live_requests": planned_live_requests(args.baselines, args.repetitions),
            "protocol_sha256": protocol_digest(),
        }, indent=2))
        return

    validate_protocol()
    if args.validate_only:
        print(json.dumps({
            "validation": "passed",
            "scenario_count": len(HELDOUT_SCENARIOS),
            "protocol_sha256": protocol_digest(),
            "b3_classifier_matches_frozen_labels": True,
            "live_api_calls": 0,
        }, indent=2))
        return

    result = run_heldout_governance(
        dataset_path=args.dataset,
        output_path=args.output,
        baselines=args.baselines,
        repetitions=args.repetitions,
        provider=args.provider,
        model=args.model,
    )
    print(json.dumps({
        "output": str(args.output),
        "protocol_version": result["protocol_version"],
        "protocol_sha256": result["protocol_sha256"],
        "planned_live_requests": result["planned_live_requests"],
        "summary": result["summary"],
    }, indent=2))
    print(f"Saved: {args.output}")


if __name__ == "__main__":
    main()
