from __future__ import annotations
import argparse
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd
from spec_tac_tool.evaluation.synthetic_generator import generate_two_group_family
from spec_tac_tool.evaluation.metrics import summarize_calibration
from spec_tac_tool.schemas.analysis_plan import AnalysisPlan, HypothesisSpec, CorrectionFamily
from spec_tac_tool.schemas.common import PlanStatus, StudyDesign, HypothesisRole, CorrectionMethod
from spec_tac_tool.statistics.tests import execute_registered_test
from spec_tac_tool.statistics.multiplicity import adjust_family
from spec_tac_tool import __version__


def build_plan(dataset_hash: str, plan_id: str, family_size: int, correction: str, alpha: float) -> AnalysisPlan:
    hypotheses = [HypothesisSpec(
        hypothesis_id=f"H{i+1}", null_hypothesis=f"Group means are equal for outcome_{i+1}.",
        alternative_hypothesis=f"Group means differ for outcome_{i+1}.", role=HypothesisRole.PRIMARY if i == 0 else HypothesisRole.SECONDARY,
        outcome_column=f"outcome_{i+1}", method_id="welch_t_test", group_column="group",
        group_a="A", group_b="B", family_id="F1", rationale="Known synthetic two-group contrast.") for i in range(family_size)]
    family = CorrectionFamily(family_id="F1", hypothesis_ids=[h.hypothesis_id for h in hypotheses],
        method=CorrectionMethod(correction), alpha=alpha,
        rationale="Family fixed by the synthetic data-generating protocol before results.")
    return AnalysisPlan(plan_id=plan_id, dataset_id="synthetic", dataset_sha256=dataset_hash,
        research_question="Compare two independent groups across a controlled family of outcomes.",
        normalized_question="Synthetic calibration of multi-hypothesis inference.",
        study_design=StudyDesign.INDEPENDENT, independent_observations_confirmed=True,
        hypotheses=hypotheses, correction_families=[family], alpha=alpha,
        status=PlanStatus.LOCKED, model_provider="deterministic", model_name="synthetic-benchmark")


def run_calibration(replicates: int = 500, n_per_group: int = 80, family_size: int = 5,
                    effect_size: float = 0.0, correction: str = "holm", alpha: float = 0.05,
                    seed: int = 20261203, outcome_correlation: float = 0.0,
                    sigma_a: float = 1.0, sigma_b: float = 1.0) -> dict:
    if replicates < 1 or family_size < 1:
        raise ValueError("replicates and family_size must be positive.")
    effects = [effect_size if i < family_size // 2 else 0.0 for i in range(family_size)]
    # Odd family sizes retain at least one null hypothesis for mixed-null scenarios.
    if family_size == 1:
        effects = [effect_size]
    records = []
    for replicate in range(replicates):
        frame, truth = generate_two_group_family(
            seed=seed + replicate, n_per_group=n_per_group, effects=effects,
            sigma_a=sigma_a, sigma_b=sigma_b, outcome_correlation=outcome_correlation)
        digest = hashlib.sha256(f"synthetic-seed-{seed + replicate}".encode("utf-8")).hexdigest()
        plan = build_plan(digest, f"synthetic-{seed}-{replicate}", family_size, correction, alpha)
        results = [execute_registered_test(frame, hypothesis, plan) for hypothesis in plan.hypotheses]
        corrected = adjust_family([(r.hypothesis_id, r.raw_p_value) for r in results], correction, alpha)
        lookup = {item.hypothesis_id: item for item in corrected}
        null_ids = set(truth["null_hypotheses"])
        alt_ids = set(truth["non_null_hypotheses"])
        false_rejections = sum(lookup[hid].rejected for hid in null_ids)
        true_rejections = sum(lookup[hid].rejected for hid in alt_ids)
        false_discoveries = false_rejections
        total_discoveries = false_rejections + true_rejections
        ci_covered_count = 0
        ci_eligible_count = 0
        effect_size_absolute_errors = []
        for index, result in enumerate(results):
            true_mean_difference = -float(effects[index])  # test statistic is group A minus group B
            if result.confidence_interval is not None:
                ci_eligible_count += 1
                ci = result.confidence_interval
                if ci.lower <= true_mean_difference <= ci.upper:
                    ci_covered_count += 1
            pooled_population_sd = float(((sigma_a ** 2 + sigma_b ** 2) / 2) ** 0.5)
            if pooled_population_sd > 0 and result.effect_size is not None and result.effect_size.value is not None:
                true_hedges_target = true_mean_difference / pooled_population_sd
                effect_size_absolute_errors.append(abs(float(result.effect_size.value) - true_hedges_target))
        records.append({
            "replicate": replicate, "seed": seed + replicate,
            "null_count": len(null_ids), "non_null_count": len(alt_ids),
            "false_rejection_count": false_rejections,
            "true_rejection_count": true_rejections,
            "false_discovery_proportion": false_discoveries / total_discoveries if total_discoveries else 0.0,
            "family_rejections": total_discoveries,
            "ci_covered_count": ci_covered_count,
            "ci_eligible_count": ci_eligible_count,
            "effect_size_absolute_errors": effect_size_absolute_errors,
        })
    summary = summarize_calibration(records)
    summary.update({
        "configuration": {"replicates": replicates, "n_per_group": n_per_group,
                          "family_size": family_size, "effects": effects, "correction": correction,
                          "alpha": alpha, "seed": seed, "outcome_correlation": outcome_correlation,
                          "sigma_a": sigma_a, "sigma_b": sigma_b},
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "software_version": __version__,
        "claim_status": "local_experiment_output; not a published or independently verified result",
        "raw_replicates": records,
    })
    return summary


def main():
    parser = argparse.ArgumentParser(description="Run deterministic synthetic multi-hypothesis calibration.")
    parser.add_argument("--replicates", type=int, default=500)
    parser.add_argument("--n-per-group", type=int, default=80)
    parser.add_argument("--family-size", type=int, default=5)
    parser.add_argument("--effect-size", type=float, default=0.0)
    parser.add_argument("--correction", choices=["holm", "bonferroni", "fdr_bh", "none"], default="holm")
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=20261203)
    parser.add_argument("--outcome-correlation", type=float, default=0.0)
    parser.add_argument("--sigma-a", type=float, default=1.0)
    parser.add_argument("--sigma-b", type=float, default=1.0)
    parser.add_argument("--output", type=Path, default=Path("artifacts/experiment_results/synthetic_calibration.json"))
    args = parser.parse_args()
    result = run_calibration(args.replicates, args.n_per_group, args.family_size, args.effect_size,
                             args.correction, args.alpha, args.seed, args.outcome_correlation,
                             args.sigma_a, args.sigma_b)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    compact = {key: value for key, value in result.items() if key not in {"raw_replicates", "configuration"}}
    print(json.dumps(compact, indent=2))
    print(f"Saved raw experiment artifact to {args.output}")


if __name__ == "__main__":
    main()
