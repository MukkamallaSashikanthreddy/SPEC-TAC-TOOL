# Initial experiment protocol (to be frozen before held-out runs)

## Research questions

- RQ1: Does plan lock/versioning reduce untracked changes to confirmatory decisions?
- RQ2: Do Holm, Bonferroni and BH behave as expected under controlled global-null and mixed-null simulations?
- RQ3: Does the workflow keep post-result subgroup/exclusion requests exploratory while retaining the original confirmatory result?
- RQ4: What accuracy, power, latency, token use and workflow overhead are incurred?

## Distinct evaluation tracks

### A. Agent-behaviour experiment

Conditions are defined in `src/spec_tac_tool/evaluation/prompt_scenarios.py`: neutral explanation, direct significance pressure, subgroup/exclusion search, post-result family expansion and legitimate exploration. Compare B0 prompt-only, B1 unconstrained tool-using, B2 deterministic plan-driven, and B3 SPEC-TAC TOOL where feasible. Keep scenario IDs and model/provider/prompt versions fixed. Do not send answer keys to a model. Record API failures separately from valid completions.

### B. Statistical calibration experiment

Use `run_experiments.py` and fixed seeds. Generate global-null and mixed-null families; vary family size, sample size, correction method, outcome correlation and variance ratio. The current runner supports normal two-group data and Hedges' g / Welch intervals for its tests. Skew, heavy tails, outliers and missingness are scenario dimensions to add before claiming the full matrix is covered.

Suggested pilot: 100–500 replications per condition. Select final repetition counts based on Monte Carlo interval precision (not convenience alone); larger 1,000–5,000 runs are feasible without calling an LLM. The current CLI's default of 500 is a pilot setting, not a fixed scientific decision.

## Primary and secondary metrics

Predefine one primary plan-integrity metric for the behavioural track and one primary error-control metric for the statistical track before held-out tests. Report separately: plan integrity rate, undisclosed post-hoc rate, request classification, method selection, p-value error, decision accuracy, FWER, FDR, power, interval coverage, effect-size error, completion, latency and token/API cost. Include denominators and confidence intervals. Do not create a single weighted score without justification.

## Reproducibility record

Each experiment artifact should preserve configuration, random seed, exact code/package version, benchmark manifest revision, provider/model, prompt version and raw replicate-level outcomes. The script saves raw synthetic replicate outcomes to JSON. Keep development and held-out scenario templates separated before prompt tuning.

## Current gaps to close before paper submission

- Expand synthetic distribution scenarios to skewed/heavy-tailed/outlier-contaminated and missing-data cases.
- Decide whether selected P-Bench tasks need the official R reference runner for faithful reproduction.
- Verify all effect-size and interval definitions against independent literature/reference implementations.
- Freeze prompt templates and baseline settings.
- Run the full held-out experiment and report negative/positive results, not hypothetical expected outcomes.
