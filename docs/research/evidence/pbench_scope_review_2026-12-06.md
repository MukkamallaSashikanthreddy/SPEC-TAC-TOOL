# SPEC-TAC TOOL — P-Bench Supported-Subset Scope Review
**Review date:** 6 December 2026  
**Benchmark revision:** `402205db5904b45b3f1f0aca895980f712fd61d3`  
**Manifest under review:** `pbench_candidate_manifest_scoring_v2_20261206.json`  
**Manifest SHA-256:** `6756656309d9f74ce926a711936cec05cc94e8a7e3ac350335fa9f501555c42a`

## Executive decision

The existing 31-task result remains a **provisional, single-run supported-subset execution pilot**. The 23 Spearman candidates pass the current structural and data-completeness screen and are retained as candidates. The 8 Welch candidates are retained provisionally but require method/alternative parity review, with special attention to binary outcomes and one count outcome.

Do not report this as a full P-Bench score, an autonomous method-selection score, or a three-run pass@1/pass@3 evaluation.

## 1. Manifest integrity

The reviewed manifest has:
- 31 rows, all marked included;
- 31 unique task IDs and 31 unique dataset paths;
- no missing required fields;
- no method-id / expected-method mismatches;
- explicit `independent_observations_confirmed` flags on all rows;
- explicit study designs, reference-method descriptions and reproduction notes.

These checks establish manifest completeness, not statistical independence or reference-method parity.

## 2. Spearman candidate screen

All 23 selected Spearman datasets were readable and contained complete numeric pairs for the mapped variables. No task question had a survival/censoring/time-to-event keyword flag. One dataset contained an additional `pfs_months` field, but that field was not part of the selected correlation pair. Identifier columns, when present, had no duplicate values in the inspection output.

**Decision:** retain all 23 Spearman tasks in the candidate subset.

**Limitations:** unique sample identifiers do not by themselves prove that every sample is an independent patient-level observation. Keep the unit-of-analysis limitation explicit where a task is sample-level. The screen is based on the question, mapped columns and table structure; it does not reconstruct the original source-study analysis code.

## 3. Welch candidate screen

The 8 Welch candidates consist of:
- 2 continuous-outcome comparisons (genomics fraction altered; diagnosis age);
- 4 binary-outcome comparisons (click, employment, government support, lost work);
- 1 count-outcome comparison (targeted CT orders per provider);
- 1 bounded 7-point ordinal-scale outcome (employment-prospects belief).

Binary 0/1 outcomes have means equal to proportions, so a two-group mean comparison can be interpreted as a proportion difference. That fact alone does not establish that the original reference procedure used the same Welch variance estimate, test direction or p-value calculation. The count and ordinal cases also need reference-method parity review.

Two Rwanda tasks use `alternative='less'` in the scoring manifest. Their prose asks whether one group is *less likely*, while their formal alternative-hypothesis sentences say the groups *differ*. Preserve this discrepancy as an ambiguity until the canonical intended direction is independently confirmed. Do not silently rewrite the task.

**Decision:** retain the 8 tasks as provisional Welch candidates; do not call all 8 methodologically verified yet.

## 4. Existing aggregate scoring evidence

The local official-metric aggregate summary reports:
- Evaluated: 31 / 31, one deterministic run;
- Raw decision matches: 30 / 31 = 96.77%;
- Strict matches: 28 / 31 = 90.32%;
- Mean absolute p-value error: 0.0103032.

By method and alternative:
- Spearman, two-sided: 23 / 23 raw and 23 / 23 strict;
- Welch, one-sided: 2 / 2 raw, 1 / 2 strict;
- Welch, two-sided: 5 / 6 raw, 4 / 6 strict.

The Welch misses comprise one decision mismatch and two additional p-value-closeness misses. These numbers are aggregate-only; task-level evaluator details remain in the local evaluator-only file and must not be shared with the model or included in public artifacts.

## 5. What this evaluation does and does not measure

The runner receives a manifest that already specifies `method_id`, columns, group labels and alternative. Therefore it tests deterministic statistical execution on a mapped subset; it does **not** test autonomous method selection by the AI planner.

The P-Bench dataset card describes 425 tasks across 17 test families and exposes a task index, question, dataset and answer key. The published Fisher-R1 evaluation reports three independent runs and Raw/Strict pass@1/pass@3 metrics. Our 31-task single-run result is not directly comparable to those full-benchmark results.

## 6. Final scope statement for current evidence

Recommended wording:

> We conducted a preliminary deterministic execution evaluation on a curated 31-task Easy subset of P-Bench (23 Spearman-correlation tasks and 8 two-group t-test tasks) at dataset revision `402205db5904b45b3f1f0aca895980f712fd61d3`. The runner received the statistical method and variable mapping from a pre-specified manifest. It reproduced the benchmark decision on 30/31 tasks (96.8%) and met the benchmark's strict decision-plus-p-value criterion on 28/31 tasks (90.3%). All 23 Spearman tasks passed the strict criterion; the Welch subset achieved 5/8 strict matches. This is a single-run supported-subset execution pilot, not a full P-Bench evaluation and not evidence of autonomous method selection. Reference-method parity and the two one-sided Rwanda task specifications remain limitations under review.

## 7. Remaining P-Bench work

1. Resolve the two Rwanda alternative-direction ambiguities against the released task specification and any available provenance.
2. Document the treatment of binary, count and ordinal outcomes; retain or exclude only with explicit criteria.
3. Validate patient/sample-level independence for observational biomedical cohorts wherever provenance permits.
4. Add a separate planner/method-selection evaluation if claiming that SPEC-TAC autonomously chooses statistical tests.
5. If making a direct comparison to published P-Bench scores, follow the published three-run protocol and match its Raw/Strict definitions.

## Sources

- P-Bench dataset card and task layout: https://huggingface.co/datasets/May2222/P-Bench
- Fisher-R1/P-Bench paper: https://arxiv.org/abs/2608.07437
- Official evaluator implementation: https://github.com/jmu27/FisherR1/blob/main/evaluation/evaluate.py

---
**Evidence handling:** This note contains aggregate metrics only. It does not contain evaluator answer keys, per-task reference p-values, or evaluator-only task-level score details.