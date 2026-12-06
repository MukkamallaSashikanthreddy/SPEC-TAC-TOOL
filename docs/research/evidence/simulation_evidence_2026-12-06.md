# SPEC-TAC TOOL — Synthetic Simulation Evidence Summary

**Evidence date:** 6 December 2026  
**Status:** Internal simulation evidence; not independently replicated or peer reviewed  
**Source artifacts:** Seven local JSON experiment artifacts under `artifacts/experiment_results/`  
**Analysis report:** `simulation_cluster_bootstrap_20261206.json` and `.csv`

## 1. Scope and design

This summary consolidates seven existing synthetic calibration experiments. Each experiment contains 5,000 simulation replicates. Each replicate generates a two-group dataset with 80 observations per group and a five-hypothesis family. The inferential procedure is a Welch two-sample t-test for each outcome, followed by Holm family-wise multiplicity correction at nominal alpha = 0.05.

The mixed alternatives scenarios contain two non-null hypotheses and three true null hypotheses. The global-null scenario contains five true null hypotheses. The outcome correlation, group standard deviations, and effect-size settings vary by scenario as shown below.

| Scenario | Outcome correlation | Group SDs (A, B) | Effects | Replicates |
|---|---:|---:|---|---:|
| Standard mixed | 0.0 | (1.0, 1.0) | (0.5, 0.5, 0, 0, 0) | 5,000 |
| Correlation-only mixed | 0.4 | (1.0, 1.0) | (0.5, 0.5, 0, 0, 0) | 5,000 |
| Variance-only mixed | 0.0 | (1.0, 1.5) | (0.5, 0.5, 0, 0, 0) | 5,000 |
| Robust mixed | 0.4 | (1.0, 1.5) | (0.5, 0.5, 0, 0, 0) | 5,000 |
| Variance-only, matched effect | 0.0 | (1.0, 1.5) | (0.637377, 0.637377, 0, 0, 0) | 5,000 |
| Combined, matched effect | 0.4 | (1.0, 1.5) | (0.637377, 0.637377, 0, 0, 0) | 5,000 |
| Global null | 0.4 | (1.0, 1.5) | (0, 0, 0, 0, 0) | 5,000 |

For the matched-effect scenarios, the raw mean difference was increased to 0.637377 to maintain an approximately 0.5 standardized mean difference under the pooled population SD implied by the unequal group variances. This helps distinguish variance-imbalance effects from a change in standardized signal strength.

## 2. Analysis method

The raw replicate records were re-aggregated without rerunning any simulations. The following metrics were recomputed: family-wise error rate (FWER), power, mean false discovery proportion (FDR), pooled null-test false-rejection rate, pooled Welch mean-difference confidence-interval coverage, and mean absolute Hedges' g error.

Uncertainty intervals in the following table are two-sided 95% nonparametric percentile bootstrap intervals based on 10,000 resamples of complete replicate/family records. Resampling the whole record preserves dependence among the five outcomes within each simulation replicate. Each file used a deterministic bootstrap seed derived from the base seed 20261206 and file order.

FWER is the proportion of replicate families with at least one false rejection. Power is the proportion of non-null hypotheses rejected, pooled over the replicates. FDR is the mean replicate-level false discovery proportion, assigning zero when no discoveries occur. The null-test false-rejection rate and confidence-interval coverage are pooled over eligible null tests and confidence intervals, respectively.

## 3. Results

| Scenario | FWER (95% bootstrap CI) | Power (95% bootstrap CI) | FDR mean (95% bootstrap CI) | Null-test false-rejection rate (95% bootstrap CI) | Welch CI coverage (95% bootstrap CI) | Hedges' g MAE (95% bootstrap CI) |
|---|---|---|---|---|---|---|
| Standard mixed | 0.0438 [0.0382, 0.0496] | 0.7342 [0.7254, 0.7430] | 0.017867 [0.015500, 0.020367] | 0.014933 [0.013000, 0.016935] | 0.95012 [0.94740, 0.95276] | 0.126698 [0.125516, 0.127904] |
| Correlation-only mixed | 0.0464 [0.0406, 0.0522] | 0.7291 [0.719298, 0.738900] | 0.023153 [0.019993, 0.026433] | 0.017600 [0.015267, 0.019933] | 0.95064 [0.947440, 0.953800] | 0.126717 [0.125238, 0.128260] |
| Variance-only mixed | 0.0384 [0.0332, 0.0438] | 0.4657 [0.4556, 0.4757] | 0.020967 [0.017867, 0.024167] | 0.013133 [0.011333, 0.015000] | 0.95204 [0.949400, 0.954640] | 0.126507 [0.125300, 0.127705] |
| Robust mixed | 0.0426 [0.0372, 0.0484] | 0.4658 [0.4544, 0.4769] | 0.025247 [0.021660, 0.029073] | 0.015800 [0.013667, 0.018067] | 0.95008 [0.946839, 0.953280] | 0.126763 [0.125224, 0.128262] |
| Variance-only, matched effect | 0.0440 [0.0384, 0.0498] | 0.7290 [0.7202, 0.7379] | 0.018467 [0.016000, 0.021033] | 0.015133 [0.013200, 0.017133] | 0.95204 [0.949360, 0.954680] | 0.126888 [0.125674, 0.128117] |
| Combined, matched effect | 0.0458 [0.0400, 0.0516] | 0.7296 [0.7199, 0.7394] | 0.022747 [0.019533, 0.026013] | 0.016867 [0.014667, 0.019133] | 0.95008 [0.946880, 0.953240] | 0.127155 [0.125627, 0.128672] |
| Global null | 0.0482 [0.0424, 0.0542] | Not applicable | 0.048200 [0.042400, 0.054200] | 0.011240 [0.009800, 0.012760] | 0.95008 [0.946800, 0.953240] | 0.126092 [0.124591, 0.127623] |

## 4. Interpretation

1. The observed FWER point estimates range from 0.0384 to 0.0482 around the nominal 0.05 target. The bootstrap intervals for some scenarios extend above 0.05; therefore these experiments do not establish that the underlying FWER is strictly below 0.05 in every configuration. The evidence is consistent with FWER near the nominal level in the tested settings.
2. Power is approximately 0.73 in the equal-variance mixed scenarios and approximately 0.466 in the unequal-variance mixed scenarios with the same raw mean difference of 0.5. The matched-effect unequal-variance scenarios restore power to approximately 0.729. This pattern is consistent with reduced standardized signal explaining much of the power decline; it should not be described as a failure of Welch's test or Holm correction.
3. The Welch mean-difference confidence-interval coverage point estimates are close to 0.95 across the tested scenarios. These are simulation-specific calibration results and should not be generalized to untested distributions or study designs.
4. The global-null scenario has no non-null hypotheses; power is not defined. Under the global null, FDR equals FWER for this implementation and setup.
5. The mean absolute Hedges' g error is approximately 0.126–0.127 across these configurations. It is a descriptive estimation metric for the chosen effect-size target, not proof of unbiasedness in general.

## 5. Verification and reproducibility checks

- All seven files contained 5,000 raw replicate records, matching the declared and configured replicate counts.
- The independent read-only metric audit recomputed the stored FWER, power, FDR, null-test false-rejection rate, Welch confidence-interval coverage, and Hedges' g error from raw replicate records. All available stored aggregate values matched within 1e-10.
- The replicate-cluster bootstrap completed 10,000 draws for each of the seven files; 7/7 files succeeded and the report status was PASS.
- No simulation was rerun. No API calls were made. The source experiment JSONs were not modified.
- Record the SHA-256 hashes from the audit inventory alongside the exact source artifacts when assembling the final archival package.

## 6. Limitations and claims not supported

- These are local synthetic experiments generated under a small set of specified Gaussian two-group data-generating mechanisms. They do not validate performance for arbitrary empirical datasets, non-normal distributions, outliers, missing-data mechanisms, unbalanced designs, dependence structures beyond those generated, or complex clustered/repeated-measures designs.
- Bootstrap intervals quantify Monte Carlo uncertainty conditional on each specified simulation configuration and the assumption that replicate families are independently generated. They do not capture uncertainty across alternative data-generating assumptions or methodological choices.
- The confidence intervals are percentile bootstrap intervals. Additional sensitivity analysis using alternative interval procedures may be appropriate in a final paper.
- These experiments evaluate the synthetic Welch-plus-Holm calibration path. They do not alone demonstrate the full agent's planning quality, autonomous method selection, governance benefit, or external-benchmark generalization.
- Results are local experiment outputs, not published or independently verified results. Independent reproduction and full research review remain necessary.

## 7. Publication-safe conclusion

Across seven specified synthetic configurations with 5,000 replicate families each, the implemented Welch-test-plus-Holm pipeline produced empirical FWER estimates between 0.0384 and 0.0482, with mean Welch confidence-interval coverage estimates near 0.95. Power varied substantially with standardized effect size, and matched-effect comparisons showed similar power under equal and unequal group variances. All stored metrics were reproducible from the archived raw replicate records, and replicate-cluster bootstrap intervals were calculated to quantify Monte Carlo uncertainty. These findings provide preliminary simulation evidence for the tested configurations only; broader robustness, external validity, and the contribution of the agentic governance components require separate evaluation.