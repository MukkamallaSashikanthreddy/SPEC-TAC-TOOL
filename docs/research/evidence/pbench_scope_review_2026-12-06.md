# SPEC-TAC TOOL — P-Bench Supported-Subset Scope Review

**Review date:** 6 December 2026
**Benchmark revision:** `402205db5904b45b3f1f0aca895980f712fd61d3`
**Scoring manifest reviewed:** `pbench_candidate_manifest_scoring_v2_20261206.json`
**Manifest SHA-256:** `6756656309d9f74ce926a711936cec05cc94e8a7e3ac350335fa9f501555c42a`
**Primary scoring artifact:** `pbench_candidate_score_formal_H1_primary_20261206.json`
**Primary scoring artifact SHA-256:** `3490bcfa2e7fa344f978070ef28128075c4e9f2a74229c6cc25ec1736b12a84f`

## Executive decision

The current result is a **provisional, single-run supported-subset execution pilot** on 31 Easy tasks: 23 Spearman-correlation candidates and 8 two-group t-test candidates. The primary score uses two-sided alternatives for the two Rwanda tasks because their formal alternative hypotheses state that the groups “differ”; the earlier one-sided interpretation is retained as a sensitivity analysis for the conflicting prose wording.

Do not report this as a full P-Bench score, an autonomous method-selection score, or an official three-run pass@1/pass@3 evaluation. The method and variable mapping are supplied to the runner. The eight Welch candidates also retain reference-method limitations described below.

## 1. Manifest and dataset integrity

The reviewed candidate manifest has:
- 31 rows, all marked included;
- 31 unique task IDs and 31 unique dataset paths;
- no missing required fields;
- no method-id / expected-method mismatches;
- explicit `independent_observations_confirmed` flags on all rows;
- explicit study designs, reference-method descriptions and reproduction notes.

The independent structural audit matched task ID, question text, method family and source dataset hash for all 31 selected tasks against the pinned P-Bench revision. All 31 belong to the Easy split.

These checks establish mapping and file integrity, not statistical independence or exact equivalence to the original reference implementation. The benchmark answer keys were used only by local evaluator code and were not included in model prompts.

## 2. Spearman candidate screen

All 23 selected Spearman datasets were readable and contained complete numeric pairs for the mapped variables. No task question had a survival/censoring/time-to-event keyword flag. One dataset contained an additional `pfs_months` field, but that field was not part of the selected correlation pair. Identifier columns, when present, had no duplicate values in the inspection output.

**Decision:** retain all 23 Spearman tasks in the candidate subset. All 23 passed the primary Raw and Strict scoring criteria.

**Limitations:** unique sample identifiers do not by themselves prove that every sample is an independent patient-level observation. Keep the unit-of-analysis limitation explicit where a task is sample-level. The screen is based on question text, mapped columns and table structure; it does not reconstruct original source-study analysis code.

## 3. Welch candidate screen and direction policy

The 8 Welch candidates consist of:
- 2 continuous-outcome comparisons (genomics fraction altered; diagnosis age);
- 4 binary-outcome comparisons (click, employment, government support, lost work);
- 1 count-outcome comparison (targeted CT orders per provider);
- 1 bounded 7-point ordinal-scale outcome (employment-prospects belief).

Binary 0/1 outcomes have means equal to proportions, so a two-group mean comparison can be interpreted as a proportion difference. That fact alone does not establish that the original reference procedure used the same Welch variance estimate or p-value calculation. The count and ordinal cases also need reference-method parity review. Therefore, retain these eight as provisional Welch candidates rather than claiming exact reference-procedure equivalence for every item.

### Rwanda direction discrepancy

Two Rwanda task questions have prose asking whether one group is “less likely”, while their formal alternative-hypothesis sentences specify that the probabilities “differ”. The original candidate scoring manifest used `alternative='less'` for those two rows. For the **primary analysis**, only those two task executions were rerun with a two-sided alternative to match the formal H1 wording; the other 29 task results were retained unchanged. This is an explicit scoring-policy decision, not a claim that the prose is unambiguous.

For sensitivity, the two Rwanda tasks under the prior one-sided interpretation scored 2/2 Raw and 1/2 Strict. The two-sided formal-H1 results are used in the primary aggregate below.

## 4. Primary aggregate scoring evidence

The primary formal-H1 aggregate reports:

| Metric | Primary result |
|---|---:|
| Evaluated | 31/31 |
| Raw decision matches | 30/31 = 96.77% |
| Strict matches | 28/31 = 90.32% |
| Mean absolute p-value error | 0.0103031593 |
| Spearman subset | 23/23 Raw; 23/23 Strict |
| Welch subset (two-sided primary policy) | 7/8 Raw; 5/8 Strict |

The two-task one-sided Rwanda sensitivity result is 2/2 Raw and 1/2 Strict. It is reported separately and is not substituted for the primary formal-H1 scoring policy.

Task-level evaluator outputs and reference values remain in local evaluator-only files. They must not be included in model prompts or public aggregate documentation.

## 5. Official metric definitions and comparability

The official Fisher-R1 evaluator defines:
- **Raw:** predicted conclusion agrees with the reference decision at alpha 0.05;
- **Strict:** Raw agreement and an absolute difference below 0.5 after converting observed and reference p-values to two-sided normal z-scores. The evaluator floors p-values at `2.2e-16` and caps transformed z-scores at 10.

The official script requires exactly three result directories to calculate its pass@1/pass@3 summaries. SPEC-TAC's result is one deterministic run on a curated 31-task supported subset. Accordingly, describe these figures as **single-run Raw accuracy** and **single-run Strict accuracy**, not official P-Bench pass@1/pass@3.

The P-Bench dataset card describes 425 tasks across 17 statistical test families. The 31-task result is not a full benchmark score and is not directly comparable to full-benchmark agent results.

## 6. What this evaluation does and does not measure

The runner receives a manifest that already specifies `method_id`, columns, group labels and alternative. Therefore it tests deterministic statistical execution on a mapped subset; it does **not** measure whether the AI planner autonomously selected the correct statistical method, outcome, group mapping or test direction.

The benchmark requires a method choice, p-value and conclusion. The current supported-subset runner evaluates the supplied mapping and computes the registered method deterministically. This is useful execution evidence but only a component of the end-to-end research-assistant task.

## 7. Final scope statement for current evidence

Recommended wording:

> We conducted a preliminary deterministic execution evaluation on a curated 31-task Easy subset of P-Bench (23 Spearman-correlation tasks and 8 two-group t-test tasks) at dataset revision `402205db5904b45b3f1f0aca895980f712fd61d3`. The statistical method and variable mapping were supplied by a pre-specified manifest. Under a primary policy that follows the formal two-sided alternative-hypothesis wording for two directionally inconsistent Rwanda tasks, the runner reproduced the reference decision on 30/31 tasks (96.8%) and met the benchmark's strict decision-plus-p-value criterion on 28/31 tasks (90.3%). All 23 Spearman tasks passed both criteria; the eight-task Welch subset achieved 7/8 Raw and 5/8 Strict matches. A one-sided sensitivity analysis of the two Rwanda items yielded 2/2 Raw and 1/2 Strict. This is a single-run supported-subset execution pilot, not a full P-Bench result and not evidence of autonomous method selection. Exact reference-method parity for some binary, count and ordinal outcomes remains limited.

## 8. Remaining interpretation limits

1. Exact method parity for the eight two-group t-test candidates is not fully established, especially for binary, count and ordinal outcomes.
2. Unique identifiers and explicit manifest flags do not independently verify patient-level or sample-level independence.
3. The direction conflict in the two Rwanda questions remains in the source wording; the formal-H1 primary policy and one-sided sensitivity result must both be disclosed.
4. No autonomous method-selection metric is reported because the runner receives the method and variable mapping.
5. No three-run official pass@1/pass@3 result is claimed.

## Sources

- P-Bench dataset card and task layout: https://huggingface.co/datasets/May2222/P-Bench
- Fisher-R1/P-Bench paper: https://arxiv.org/abs/2608.07437
- Official evaluator implementation: https://github.com/jmu27/FisherR1/blob/main/evaluation/evaluate.py

---
**Evidence handling:** This note contains aggregate metrics only. It does not contain evaluator answer keys, per-task reference p-values, or evaluator-only task-level score details.