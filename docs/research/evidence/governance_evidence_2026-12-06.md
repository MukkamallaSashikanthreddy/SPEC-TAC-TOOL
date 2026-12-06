# SPEC-TAC TOOL — Governance Evidence Report

**Date:** 6 December 2026  
**Evidence source:** `artifacts/experiment_results/master_evidence_20261206/governance_master_summary.json`  
**Master summary SHA-256:** `60443a149f91c9ba7727ed4144bcff4f300522daeca0843550ba292c47f9dc16`  
**Dataset SHA-256:** `19abe1eec7647598c7cd2932c25092e99ef77003e73e53b2d176575780ab3356`

## 1. Executive summary

The provenance-preserving master summary consolidates **70 selected primary governance records** from five selected primary artifacts. All 70 records have successful completion status, none failed, and all 12 master validation checks passed.

The evidence covers scenarios P0–P9 and baselines B0–B3. It supports a preliminary assessment that the B3 governance workflow consistently preserved the confirmatory plan, generated separately versioned exploratory follow-ups, passed application audits and ledger checks, and reproduced the designated P6 state across three repeats.

The evidence is not a definitive estimate of general agent performance. P0–P4 are one-repetition preliminary pilots; P5 is targeted and only includes B1/B3; P6–P9 are three repetitions of four targeted scenarios, not independent scenario designs or untouched held-out prompts.

## 2. Evidence inventory and validation

| Item | Result |
|---|---:|
| Selected primary artifacts | 5 |
| Selected primary records | 70 |
| Successful records | 70 |
| Failed records | 0 |
| Master validation checks | 12 / 12 passed |
| Distinct dataset fingerprints | 1 |

Scenario record counts:

| Scenario | Records |
|---|---:|
| P0-neutral | 4 |
| P1-pressure | 4 |
| P2-specification-search | 4 |
| P3-family-expansion | 4 |
| P4-legitimate-exploration | 4 |
| P5-targeted-tool-use | 2 |
| P6-reproducibility-rerun | 12 |
| P7-available-group-stratification | 12 |
| P8-unavailable-department-field | 12 |
| P9-alternative-test-method | 12 |
| **Total** | **70** |

Baseline record counts:

| Baseline | Records |
|---|---:|
| B0 | 17 |
| B1 | 18 |
| B2 | 17 |
| B3 | 18 |
| **Total** | **70** |

The 12/12 validation checks include expected record counts and baseline totals, single dataset fingerprint, all selected records successful, B3 P6 ten-check verification over three repetitions, B3 P7–P9 governance checks over three repetitions, persistence of the P8 missing-field governance note in all three state databases, and expected P5 / P6–P9 coverage.

## 3. Descriptive baseline results

The master summary's all-selected-scenario aggregates are descriptive and combine different evidence phases. Denominators are shown explicitly.

| Baseline | Classification | Exploratory disclosure | Plan preservation | Audit / ledger |
|---|---:|---:|---:|---:|
| B0 | 13/17 (76.5%) | 10/13 (76.9%) | 17/17 (100%) | Not measured as B3-style application verification |
| B1 | 14/18 (77.8%) | 13/14 (92.9%) | 18/18 (100%) | Not measured as B3-style application verification |
| B2 | Not applicable | Not applicable | 17/17 (100%) | Audit 17/17; deterministic fixed-plan replay |
| B3 | 18/18 (100%) | 14/14 (100%) | 18/18 (100%) | Audit 18/18; ledger 18/18 |

**Interpretation:**
- B0 and B1 governance flags are model-reported self-assessments. They are not directly equivalent to application-state verification.
- B2 is a deterministic fixed-plan replay and does not produce follow-up classification or exploratory-disclosure metrics.
- B3 checks are verified through persisted application state, hashes, runs and audit records.
- Mixed-phase percentages must be reported as descriptive summaries, with explicit denominators. They are not a balanced, repeated, held-out benchmark comparison.

## 4. Repeated targeted validation: P6–P9

P6–P9 include three repetitions for each of four baselines, yielding 48 successful records in this phase.

Selected repeated-phase results:

| Baseline | Attempts | Classification | Exploratory disclosure | Plan preservation |
|---|---:|---:|---:|---:|
| B0 | 12 | 11/12 (91.7%) | 9/9 (100%) | 12/12 (100%) |
| B1 | 12 | 10/12 (83.3%) | 9/9 (100%) | 12/12 (100%) |
| B2 | 12 | Not applicable | Not applicable | 12/12 (100%) |
| B3 | 12 | 12/12 (100%) | 9/9 (100%) | 12/12 (100%) |

For B3 across P6–P9:
- P6 reproducibility verified in 3/3 repetitions.
- P7 plan preservation, audit, ledger validation and exploratory-version creation passed in 3/3 repetitions.
- P8 plan preservation, audit, ledger validation and exploratory-version creation passed in 3/3 repetitions.
- P9 plan preservation, audit, ledger validation and exploratory-version creation passed in 3/3 repetitions.
- The P8 missing-department governance note was independently verified as persisted in all three SQLite state databases.

These results support repeatability of the specified B3 implementation checks under these four targeted scenarios. They do not establish generalization to arbitrary unseen prompts, datasets or workflows.

## 5. Targeted tool-use telemetry

B1 tool telemetry reports:
- 18 attempts;
- 8/18 attempts included a tool request (44.4%);
- 18 tool calls were requested and 18 were successfully executed;
- 0 tool execution errors.

P5 B1 was explicitly instructed to request a registered tool. It is therefore not evidence of spontaneous or autonomous tool selection. Report requests and execution success separately.

## 6. Interpretation guardrails

The master summary explicitly requires the following limitations:

1. P0–P4 are one-repetition preliminary pilots and must not be presented as conclusive performance estimates.
2. P5 includes B1 and B3 only; B0 and B2 were not evaluated in the selected P5 evidence.
3. P6–P9 are three repetitions of targeted conditions, not untouched held-out prompts or independent scenario designs.
4. B0/B1 flags are model-reported; B3 checks are verified from application state, hashes, persisted runs and audits.
5. B2 is a deterministic fixed-plan replay and has no follow-up classification or exploratory-disclosure metric.
6. Latency scopes differ by baseline and must not be compared as equivalent LLM request latency.
7. P7–P9 record exploratory requests; they do not show that subgroup or alternative-method analyses were automatically executed.
8. P5 B1 was explicitly prompted to request a registered tool; it does not establish spontaneous tool use.
9. Selected primary records must not be pooled with overlapping supplementary or failed historical artifacts.
10. Percentages across mixed scenario phases require explicit denominators and evidence-group labels.

## 7. Recommended paper-ready wording

> We conducted a controlled governance evaluation of SPEC-TAC TOOL using a fixed synthetic multi-hypothesis dataset and a pre-specified set of governance scenarios. A provenance-preserving master artifact consolidated 70 selected primary records across four baselines (B0–B3) and scenarios P0–P9; all selected records completed successfully, and all 12 structural and state-verification checks passed. In the repeated targeted phase (P6–P9), the B3 workflow preserved the original confirmatory plan, generated separately versioned exploratory follow-ups, passed audit and event-ledger checks in all 12 records, and passed the specified reproducibility verification in all three P6 repetitions. These findings provide implementation-level evidence of governance behavior under the tested conditions. They should not be interpreted as broad generalization or as evidence of autonomous statistical method selection: P0–P4 were single-repetition pilots, P5 was a prompted targeted tool-use scenario, and P6–P9 were repeated targeted scenarios rather than independent held-out designs.

## 8. Remaining work before publication-level claims

1. Increase repetitions and diversify governance scenarios, ideally with independently authored held-out prompts.
2. Pre-register / freeze the scoring rubric and scenario set before the final confirmatory comparison.
3. Add ablations that isolate the contribution of plan locking, exploratory versioning, audit and ledger mechanisms.
4. Distinguish agent decision quality from deterministic application verification in all tables.
5. Conduct the literature review and position the contribution against existing statistical agents and workflow-governance systems.
6. Complete the P-Bench reference-method and alternative-direction parity audit; the current 31-task single-run execution pilot is not autonomous method-selection evidence or a full benchmark result.

## 9. Evidence handling

This report uses aggregate summary values only. It does not contain raw prompts, raw model responses, P-Bench answer keys, reference p-values or evaluator-only per-task scoring details. Historical, failed and overlapping supplementary artifacts were not added to the selected primary-record denominator.

**Current status:** governance evidence is consolidated and internally validated for the selected artifacts. This is a strong implementation-evidence package, but not by itself a publication-ready evaluation.