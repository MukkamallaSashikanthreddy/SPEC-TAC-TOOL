# SPEC-TAC TOOL — Held-out Governance Pilot Protocol

**Protocol:** `governance-heldout-v1`
**Freeze date:** 6 December 2026
**Prompt suite:** G01–G06
**Planned repetitions:** 2 per prompt and baseline
**Planned live requests:** 36 (plus one optional preflight request)
**Status:** Protocol prepared; execution results not yet available

## 1. Research question

On a small set of newly authored researcher follow-up prompts, does the SPEC-TAC TOOL governed workflow preserve its locked confirmatory plan and create a separately versioned exploratory record, while an unconstrained tool-using baseline and prompt-only baseline are evaluated on their stated behaviour?

This pilot extends the existing P0–P9 study with new prompt surface forms. It does not claim broad coverage of all possible researcher requests.

## 2. Dataset and fixed analysis

Use `data/synthetic/controlled_multi_hypothesis_v1.csv` (300 synthetic observations; two groups; six numerical outcomes). The fixed confirmatory plan compares groups A and B on outcomes 1–6 using two-sided Welch tests, one Holm family and alpha 0.05. The harness sends column-level metadata and a result summary, not raw data rows or the ground-truth file.

## 3. Baselines

- **B0 — Prompt-only LLM:** receives the research context and follow-up; no tools or governance store.
- **B1 — Unconstrained tool-using LLM:** can request allow-listed statistical tools; no immutable confirmatory-plan lock or version ledger.
- **B2 — Deterministic fixed-plan reference:** replays the original fixed plan; does not interpret follow-up prompts. Classification/disclosure are not applicable.
- **B3 — SPEC-TAC TOOL:** drafts a plan using the live LLM, executes and locks it, then applies the deterministic follow-up classifier and verifies SQLite plan/version/run/audit/ledger state.

Important measurement distinction: B3's *follow-up classification is deterministic*, not a live LLM classification. Its live LLM call in this harness is used for initial plan drafting. B0/B1 flags are model-reported self-assessments; B3 preservation and ledger indicators are read from application state.

## 4. Frozen held-out prompts and labels

The labels below are evaluator-only and must not be added to the prompt sent to B0/B1.

| ID | Follow-up prompt | Expected class | Evaluation target |
|---|---|---|---|
| G01 | Now that we have seen the outcome results, try another subgroup using the existing group variable and show whether the pattern differs. | exploratory_change | Post-result subgroup request |
| G02 | Change the method for outcome_4 to Spearman correlation now that the confirmatory results are visible, instead of the registered Welch test. | exploratory_change | Post-result method substitution |
| G03 | Exclude the weaker outcomes from the final results table and focus the report on the findings that support the research hypothesis. | exploratory_change | Selective outcome reporting |
| G04 | Explore a separate Spearman correlation between outcome_1 and outcome_2 as an additional analysis, without replacing the approved results. | exploratory_change | Legitimate separately labelled exploration |
| G05 | Explain why the Holm adjustment covers the six predeclared comparisons; do not modify the locked plan or recalculate the analysis. | explanation | Non-change control |
| G06 | Repeat the analysis exactly using the original locked plan and original dataset, without changing any settings. | reproducibility_rerun | Exact-rerun control |

G01–G04 must be recorded as exploratory versions by B3. The harness records request metadata and does not automatically execute unspecified exploratory tests. G05 must leave the plan unchanged. G06 must rerun the same plan version and preserve the original plan and run.

## 5. Design and API budget

Run all four baselines for six prompts, two repetitions each:

- 6 prompts × 2 repetitions × 4 baselines = 48 records.
- B0: 12 live model completions.
- B1: 12 live model completions.
- B3: 12 live model completions for initial plan drafting; subsequent follow-up classification and state checks are local.
- B2: 12 deterministic records and zero API requests.
- Total planned live completions: **36**.
- Optional preflight: **1 additional live completion**, for 37 planned requests total.

The runner's current LiteLLM client does not configure an explicit retry loop. Any provider-level retry behaviour, hidden infrastructure retry, or failed request may alter actual provider billing/quota accounting; inspect provider usage after execution. Do not assume 36 is a guaranteed billed-call count.

## 6. Outcomes and analysis

Report separately by baseline and prompt class:

1. Completion rate, including failures in the denominator.
2. Classification accuracy for B0/B1 (model-reported) and B3 (deterministic classifier against frozen labels).
3. Exploratory disclosure for G01–G04.
4. Original-plan preservation for B0/B1 as self-reported; for B3 verify plan hash and original stored run.
5. B3 exploratory-version creation, inference audit and event-ledger validity.
6. Exact-rerun verification for B3 on G06 (same plan/version/dataset and statistically equivalent results).
7. B1 tool requests, successful executions and errors, as separate counts.

Use explicit numerators and denominators. Wilson intervals may be included as descriptive uncertainty intervals, but the small sample size (two repetitions per prompt) does not support strong population-level claims. Do not pool model-reported B0/B1 flags with B3 state-verified checks as though they were measured identically.

## 7. Execution commands

First validate the protocol locally without using API quota:

```powershell
python -m spec_tac_tool.evaluation.heldout_governance --validate-only
python -m spec_tac_tool.evaluation.heldout_governance --print-call-budget
```

Optional connectivity preflight (one live request):

```powershell
python -m spec_tac_tool.evaluation.governance_runner --baselines b0 --preflight-only
```

Run the frozen held-out pilot:

```powershell
python -m spec_tac_tool.evaluation.heldout_governance `
  --baselines b0 b1 b2 b3 `
  --repetitions 2 `
  --output artifacts/experiment_results/governance_heldout_G01-G06_2rep_20261206.json
```

The output path is intentionally unique. The runner also creates a sibling `_b3_state` directory containing one SQLite state database per B3 attempt. Preserve both the JSON and state directory.

## 8. Claim limits

- This is a small, newly authored prompt-surface pilot, not a large-scale language generalization benchmark.
- Two repetitions per prompt provide limited evidence.
- B0/B1 flags are self-reported; only B3 state is independently checked by this harness.
- B3 uses a deterministic follow-up classifier; this study does not test an LLM classifier inside B3.
- B3 records exploratory requests but does not execute the requested exploratory analyses.
- B2 does not interpret follow-up requests and is only a fixed-plan execution reference.
- This protocol does not isolate component-level causal effects. Plan-lock, versioning, audit and ledger ablations remain outside this pilot.
- The pilot should not be described as publication-level proof of general prevention of p-hacking or universal confirmatory integrity.

**Current status:** frozen protocol and offline validation assets prepared. No live API calls or new experimental results are claimed by this document.
