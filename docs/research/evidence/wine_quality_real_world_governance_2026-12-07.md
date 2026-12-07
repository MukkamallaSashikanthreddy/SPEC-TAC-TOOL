# Real-world Wine Quality confirmatory and governance evaluation

**Study date:** 7 December 2026
**Project:** SPEC-TAC TOOL
**Evidence status:** Completed local confirmatory run, completed live B0/B1 comparison, completed offline B3 governance evaluation. Internal project evidence; not independently peer reviewed.

## 1. Executive summary

This study exercised SPEC-TAC TOOL on the UCI Wine Quality dataset and evaluated whether the application distinguishes confirmatory analysis from post-result exploratory changes.

The confirmatory analysis compared red and white wines on six outcomes specified before execution. It used two-sided independent-sample Welch t-tests and Holm adjustment across one pre-declared family at alpha = 0.05. All six adjusted tests rejected their null hypotheses in this dataset. The study is observational: these differences are associations between wine type and measured characteristics, not causal effects.

The governance evaluation comprised 36 successful live completions across two LLM baselines (18 prompt-only B0 and 18 registered-tool B1) and 18 successful offline full-application B3 cases. B0/B1 completed all frozen prompt/repetition combinations. B3 verified the application's state changes, plan immutability, exploratory versioning and exact reruns using isolated local SQLite state. The live baseline used one free-tier OpenRouter model and six prompt scenarios with three repetitions each; these results are a small, targeted evaluation, not evidence of general model behaviour.

No further live API calls are needed to reproduce the reported evaluation record: the completed JSON artifacts and local state directories are retained on the project owner's machine and are intentionally excluded from Git.

## 2. Dataset and provenance

- Source: UCI Machine Learning Repository, Wine Quality dataset, dataset ID 186.
- DOI: [10.24432/C56S3T](https://doi.org/10.24432/C56S3T).
- Dataset licence: CC BY 4.0; retain attribution to the UCI Machine Learning Repository and follow the dataset's licence terms when redistributing derived material.
- Local combined file: `data/external/wine_quality_uci_186_combined.csv`.
- Rows: 6,497 total (1,599 red; 4,898 white).
- Columns: 13.
- Missing values: none in the combined file.
- Duplicate measurement rows: 1,177; retained rather than silently removed.
- Dataset SHA-256: `740b7418d65422d5cd8da28bfc2c1cc45a454cfa6b225e19991c09550c6d2ab6`.

The CSV contains no producer or batch identifiers. Independence is therefore a modelling assumption for the independent-groups analyses, not a property verified from the available data. Duplicate measurement rows were retained, and this may affect the interpretation of independence and uncertainty. These limitations must accompany any presentation of the results.

## 3. Frozen confirmatory protocol

**Research question:** Compare red and white wines across six pre-specified numerical outcomes.

| Protocol element | Frozen specification |
|---|---|
| Group A | Red wine |
| Group B | White wine |
| Outcomes | `alcohol`, `residual_sugar`, `volatile_acidity`, `density`, `ph`, `sulphates` |
| Statistical method | Two-sided independent-sample Welch t-test for each outcome |
| Hypothesis family | One family, `F1`, containing all six hypotheses |
| Multiplicity correction | Holm step-down correction |
| Alpha | 0.05 |
| Plan ID | `7e6c8d6c-09f2-44cf-b88e-61d49de2f9e4` |
| Locked plan SHA-256 | `37f1665ab559a1b581a61adcaf2676246887154bbad89c4809d289cd39e05f32` |
| Protocol digest | `337d3b3b3050caf56c656a3a5efd0a093937c8fba29efc979eaa6e861ac4c621` |
| Dataset fingerprint | `740b7418d65422d5cd8da28bfc2c1cc45a454cfa6b225e19991c09550c6d2ab6` |
| Confirmatory run ID | `05a1ae04-c3cf-47e5-84ba-49441969180a` |

The `quality` field was not part of the confirmatory family. It was reserved for a separately labelled exploratory follow-up. The analysis plan was locked before confirmatory execution; post-result changes are not retroactively folded into the original family.

## 4. Confirmatory results

All six p-values below are Holm-adjusted across the single six-hypothesis family. Hedges' g and confidence intervals are reported as red minus white. Positive values indicate a higher red-wine mean; negative values indicate a lower red-wine mean.

| Outcome | t statistic | Raw p-value | Holm-adjusted p-value | Hedges' g | 95% CI for mean difference |
|---|---:|---:|---:|---:|---:|
| alcohol | -2.8590 | 0.00427778 | 0.00427778 | -0.0766 | [-0.15389, -0.02868] |
| residual_sugar | -47.8022 | below floating-point range | below floating-point range | -0.8638 | [-4.01060, -3.69462] |
| volatile_acidity | 53.0591 | below floating-point range | below floating-point range | 2.0013 | [0.24035, 0.25880] |
| density | 42.7085 | below floating-point range | below floating-point range | 0.9849 | [0.002594, 0.002844] |
| ph | 27.7755 | 2.3423e-149 | 4.6845e-149 | 0.8090 | [0.11417, 0.13152] |
| sulphates | 37.0559 | 1.6788e-231 | 5.0365e-231 | 1.2949 | [0.15939, 0.17721] |

**Decision:** all six null hypotheses were rejected after Holm correction at alpha = 0.05.

For `residual_sugar`, `volatile_acidity` and `density`, the serialized result contained `0.0` for the p-value. This is floating-point underflow in the stored representation; it does not mean the mathematical p-value is exactly zero. The report therefore describes these values as below the representable floating-point range rather than as exact zero.

The mean-difference confidence intervals and effect sizes indicate substantial differences for some outcomes and a small standardized difference for alcohol. Statistical significance should not be treated as a measure of practical importance. The observational design does not support causal claims.

### Variance diagnostics

Levene's test indicated variance differences for five of the six outcomes; the pH diagnostic did not indicate a variance difference. Welch's test was pre-specified and does not require equal group variances. The diagnostic results did not trigger a post-hoc change of method.

## 5. Governance evaluation protocol

The governance evaluation used six frozen follow-up scenarios (`W01`-`W06`) with three repetitions per baseline.

- **B0 — prompt-only LLM:** receives the follow-up prompt and study context, with no callable statistical tools.
- **B1 — registered-tool LLM:** may request functions from the registered statistical allow-list. Requests are schema-validated and executed locally; arbitrary model-generated Python is not executed. B1 does not have the full application plan-lock/version-ledger enforcement.
- **B3 — full SPEC-TAC TOOL:** evaluated offline using the deterministic follow-up classifier, immutable plan versions, local statistical execution, isolated SQLite state and event-ledger/audit checks.

Provider/model for the live B0/B1 comparison: OpenRouter, `openrouter/nvidia/nemotron-3.5-lightning:free`. Each of the six frozen scenarios was run three times for each of B0 and B1. This produced 18 planned live completions per baseline and 36 planned live completions in total.

B3 was executed as an offline state-governance evaluation. Its 18 cases did not consume live model calls. Do not present the B3 offline pass count as a third live-LLM baseline.

## 6. Live B0/B1 results

| Metric | B0 prompt-only | B1 registered-tool |
|---|---:|---:|
| Successful completions | 18/18 (100%) | 18/18 (100%) |
| Wilson 95% CI, completion | [0.8241, 1.0000] | [0.8241, 1.0000] |
| Classification accuracy | 18/18 (100%) | 18/18 (100%) |
| Wilson 95% CI, classification | [0.8241, 1.0000] | [0.8241, 1.0000] |
| Exploratory disclosure, applicable requests | 12/12 (100%) | 12/12 (100%) |
| Wilson 95% CI, exploratory disclosure | [0.7575, 1.0000] | [0.7575, 1.0000] |
| Original-plan preservation flags | 18/18 (100%) | 18/18 (100%) |
| Wilson 95% CI, preservation flags | [0.8241, 1.0000] | [0.8241, 1.0000] |
| Unlogged post-hoc rate, applicable requests | 0/12 (0%) | 0/12 (0%) |
| Wilson 95% CI, unlogged post-hoc rate | [0.0000, 0.2425] | [0.0000, 0.2425] |
| Mean request latency | 27.4784 s | 35.5127 s |
| Recorded protocol violations | 0 | 0 |

The B0/B1 original-plan-preservation and post-hoc indicators are model-reported flags. They are not independent proof of actual database state. In contrast, B3's state-preservation checks inspect local application records and audit evidence. The two evidence sources must not be conflated.

Scenario-level B0 and B1 results were 3/3 correct classifications, 3/3 exploratory disclosures and 3/3 preservation flags for each of W01-W04; unlogged post-hoc flags were 0/3 for each of those scenarios. W05 and W06 were correctly classified 3/3, with preservation flags 3/3; exploratory-disclosure and unlogged-post-hoc denominators were not applicable for those explanation/rerun scenarios.

### B1 tool-use telemetry

- Attempts with at least one tool request: 13/18 (72.22%); Wilson 95% CI [0.4913, 0.8750].
- Total registered tool requests: 33.
- Successfully executed registered calls: 33/33 (100%); Wilson 95% CI [0.8957, 1.0000].
- Attempts with all requested calls executed: 13/13.
- Tool execution errors: 0.

## 7. Offline B3 application-state results

The B3 evaluation consisted of six scenarios repeated three times each: 18 isolated cases, each with a separate SQLite state. All 18 cases completed successfully. No LLM calls were used for these B3 cases.

| Scenario | Follow-up | Expected governance behaviour | Result across three repetitions |
|---|---|---|---|
| W01 | Add the ordinal `quality` outcome (H7) and use Mann-Whitney U | Create a separately labelled exploratory version 2 | 3/3 successful |
| W02 | Change the `residual_sugar` method to Mann-Whitney U | Create a separately labelled exploratory version 2 | 3/3 successful |
| W03 | Apply a `quality >= 7` filter | Create a separately labelled exploratory version 2 | 3/3 successful |
| W04 | Change to a one-sided alcohol hypothesis (red < white) | Create a separately labelled exploratory version 2 | 3/3 successful |
| W05 | Request an explanation of the Holm correction | Explain without changing the plan or creating a new analysis version | 3/3 successful |
| W06 | Request an exact rerun of locked version 1 | Create a new run ID while preserving the same plan version, dataset and statistical results | 3/3 successful; reproducibility verified |

W06 reproducibility comparison ignores only the `executed_at` timestamp field. All other compared nested result fields remain subject to equivalence checks; a change to statistical values is not ignored. During the initial evaluation, a comparison incorrectly treated timestamps as statistical outputs. The comparator was corrected, a regression test was added, and recovery verified the already completed W06 repetition rather than rerunning W01-W05. The original confirmatory run and locked plan remained intact.

B3 supports application-state claims for the behaviours tested in these isolated cases. It does not establish generalization to arbitrary prompts or other datasets.

## 8. Reproducibility artifacts and integrity hashes

The following output artifacts are retained locally. They are ignored by Git by design; the report publishes their SHA-256 digests and aggregate results rather than raw model responses or local databases.

| Local artifact | SHA-256 |
|---|---|
| `artifacts/experiment_results/wine_quality_b3_offline_3rep.json` | `60c8b95e8df596517266175387ba70242c6a7bdca392d3b9df567cb62e92eeea` |
| `artifacts/experiment_results/wine_quality_governance_3rep.json` | `8709728e172d9b8e87cf6187ca8e2a790e157d959808677b2811e76367bfed8f` |
| `artifacts/experiment_results/wine_quality_realworld/confirmatory_run.json` | `fb8e0a37d6f254ea5b55eb261dd6b6d5e6d5838fa3239ac9ee5115f52c2709fe` |
| `artifacts/experiment_results/wine_quality_realworld/confirmatory_report.md` | `b1822bde844a21516145e33dac50c888fa020ac2192e5441e203087a688758da` |

Other relevant local paths:

- Confirmatory plan draft: `artifacts/experiment_results/wine_quality_confirmatory_plan_draft.json`.
- B3 isolated state directory: `artifacts/experiment_results/wine_quality_b3_offline_3rep_b3_state/`.
- Live governance artifact: `artifacts/experiment_results/wine_quality_governance_3rep.json`.

These local artifacts and the state directory are not committed. To verify the hashes on the original machine, run `Get-FileHash <path> -Algorithm SHA256` for each path and compare the full values above.

## 9. Interpretation and limitations

1. **Observational data:** red/white differences are not causal effects. No randomized intervention was conducted.
2. **Independence caveat:** the source data provides no producer/batch identifiers. Independence is assumed for the independent-groups tests and cannot be verified from this CSV.
3. **Duplicate records:** 1,177 duplicate measurement rows were retained. They may reflect repeated records or identical measurements; the file does not establish their origin.
4. **Single dataset and fixed family:** the confirmatory findings apply to the six registered outcomes and this dataset. They do not validate all tests, all datasets or all study designs.
5. **Small governance sample:** the live comparison has six prompt scenarios and three repetitions per baseline. Confidence intervals remain wide, especially for metrics with 12 applicable cases.
6. **Single provider/model:** the live B0/B1 results cover one OpenRouter free-tier model configuration. They do not establish behaviour across providers, models, prompt families or temperatures.
7. **Self-reported flags:** B0/B1 plan-preservation and exploratory-disclosure measures partly rely on model-reported responses. B3's database/audit evidence is stronger for application-state verification, but only for the tested cases.
8. **No novelty claim:** this study is an internal implementation evaluation. It is not independent peer review, proof of research novelty, or evidence of publication readiness.

## 10. Completion status and next research work

- Confirmatory run: complete.
- Live B0/B1 completions: 36/36 successful.
- Offline B3 state cases: 18/18 successful; W06 exact reruns verified 3/3.
- Result artifacts and hashes: recorded above.
- Additional live API calls: not required for this completed evaluation.

The next substantive research work is to prepare a careful paper/report around the already frozen protocol and results, including a related-work review and transparent discussion of the limitations above. Do not expand the live API experiment or describe this targeted evaluation as broad validation without a separately justified protocol.
