# Research evidence index

**Evidence package version:** 1
**Evidence date:** 7 December 2026
**Status:** Internal research evidence; not independently peer reviewed.

This folder stores aggregate-only reports from the 6-7 December 2026 evidence-consolidation work. Raw experiment JSON, local SQLite state, P-Bench task data, answer keys and evaluator-only task-level files remain in local ignored artifact directories and are not included here.

## Reports

| Report | Coverage | Main qualification |
| [Real-world Wine Quality confirmatory and governance evaluation](wine_quality_real_world_governance_2026-12-07.md) | Six-outcome UCI Wine Quality confirmatory analysis; 36 live B0/B1 completions; 18 offline B3 state cases | Observational single-dataset study; one live model configuration and six prompt scenarios with three repetitions |
|---|---|---|
| [Synthetic simulation evidence](simulation_evidence_2026-12-06.md) | Seven 5,000-replicate Welch-plus-Holm configurations and replicate-cluster bootstrap intervals | Conditional on the tested synthetic data-generating configurations |
| [P-Bench scope review](pbench_scope_review_2026-12-06.md) | Provisional 31-task supported-subset; formal-H1 primary score and one-sided direction sensitivity | Single-run execution pilot; not the full 425-task benchmark or autonomous method selection |
| [Governance evidence report](governance_evidence_2026-12-06.md) | 70 selected primary records and B0–B3 validation summary | P0–P4 pilot; P6–P9 targeted repetitions, not held-out generalization |
| [Project evidence and research positioning review](project_evidence_and_positioning_review_2026-12-06.md) | Consolidated implementation, simulation, P-Bench, governance, classifier and related-work assessment | Evidence synthesis and scope review; not independent peer review or a claim of publication readiness |

## Reproduction helpers

Run from the repository root. These require local artifacts and, where relevant, local benchmark candidate manifests/datasets that are intentionally not committed.

```powershell
# Inventory existing 5,000-replicate simulation artifacts (read-only).
python scripts/research_audit/audit_simulation_artifacts.py

# Recompute stored metrics from raw replicate records (read-only).
python scripts/research_audit/validate_simulation_artifacts.py

# Recompute cluster-bootstrap intervals from existing simulation outputs.
python scripts/research_audit/simulation_cluster_bootstrap.py --input-dir artifacts/experiment_results --pattern "*5000*.json" --bootstrap 10000 --seed 20261206 --output artifacts/experiment_results/simulation_cluster_bootstrap_20261206.json

# Audit the local P-Bench candidate mapping and aggregate scores.
python scripts/research_audit/audit_pbench_scope.py --root . --manifest artifacts/experiment_results/pbench_candidate_manifest_scoring_v2_20261206.json

# Inspect candidate mappings.
python scripts/research_audit/inspect_pbench_welch_cases.py --manifest artifacts/experiment_results/pbench_candidate_manifest_scoring_v2_20261206.json
python scripts/research_audit/inspect_pbench_spearman_cases.py --manifest artifacts/experiment_results/pbench_candidate_manifest_scoring_v2_20261206.json

# Inventory governance artifacts and inspect the validated master summary.
python scripts/research_audit/audit_governance_evidence.py --root artifacts/experiment_results
python scripts/research_audit/inspect_governance_master_summary.py --summary artifacts/experiment_results/master_evidence_20261206/governance_master_summary.json
```

The inventory/inspection helpers are read-only. The bootstrap helper writes new JSON/CSV summaries but does not modify its source experiment files.

## Claim limitations

- Simulation results cover the exact generated Gaussian two-group configurations in the report, not untested distributions or study designs.
- The P-Bench result is a curated 31-task, manifest-driven, single-run execution pilot. The formal-H1 two-sided direction policy is primary for the two Rwanda tasks, with the earlier one-sided results retained as sensitivity analysis. Method and variable mapping are supplied to the runner; autonomous method selection is not measured.
- Governance metrics combine phases with different denominators and verification sources. B0/B1 flags are model-reported; B3 state checks are application-verified. P6–P9 are targeted repeats, not held-out prompt generalization.
- These reports do not establish novelty, full benchmark competitiveness or publication readiness.

For application capabilities and statistical limitations, see the [main README](../../../README.md). The remaining owner-machine checks and research interpretation limits are listed in [build verification](../../build_verification.md) and the individual evidence reports.
