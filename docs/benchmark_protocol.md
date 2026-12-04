# Benchmark handling protocol

## P-Bench

P-Bench is used as a supported single-hypothesis competence track; it is not the main test of the governance contribution. The supplied specification reports 425 tasks and an R-based reference workflow. A Python subset may include only tasks whose canonical method/result can be faithfully reproduced. For each task, retain source task ID, data source/version, licence and attribution, reference method, local method mapping, inclusion decision and rationale. Keep answer keys out of the agent prompt. If the method mapping is not faithful, exclude the task and report the reason rather than silently substituting another method.

The runner `spec_tac_tool.evaluation.pbench_runner` accepts a manifest. Its expected schema is illustrated in `pbench_manifest.example.json`. No P-Bench task is bundled in this repository; no public benchmark result is asserted.

## Controlled multi-hypothesis benchmark

The synthetic generator creates groups A/B with numeric outcomes of known mean differences and a tunable shared latent component for correlated outcomes. It records null and non-null hypothesis IDs, sample size, variance and seed. Extend it with the protocol dimensions (skewness, outliers, unequal variances, missingness and sample imbalance) before making full-scope claims.

### Versioned fixed fixture

`data/synthetic/controlled_multi_hypothesis_v1.csv` is a generated 300-row, two-group, six-outcome mixed-null fixture. Its separate truth file is `data/synthetic/controlled_multi_hypothesis_v1_truth.json`; keep that file out of prompts and use it only to score outputs. H1/H3/H5 are null and H2/H4/H6 have non-zero generated mean differences. The fixed fixture is for integration checks and task-level demonstrations, not a substitute for repeated Monte Carlo calibration.

Recreate it with `python -m spec_tac_tool.evaluation.create_synthetic_dataset`. The dataset generator records the CSV hash in the truth metadata.

## Data licensing

Download and retain benchmark data in `data/external/`; do not commit it by default. Verify the current dataset card and task-specific attribution obligations. Avoid redistributing source data unless its licence permits it.
