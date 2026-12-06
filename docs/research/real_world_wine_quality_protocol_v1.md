# SPEC-TAC TOOL — Real-world Wine Quality governance study

**Protocol ID:** `wine-quality-governance-v1`
**Freeze date:** 6 December 2026
**Planned live model requests:** 37 (1 plan draft + 36 baseline responses); no optional preflight is included
**Execution target:** 7 December 2026
**Status:** Protocol and offline harness prepared; no live calls or study results are claimed here.

## 1. Research question

**Confirmatory research question:** Do red and white Portuguese Vinho Verde wine samples differ in the population means of six pre-specified physicochemical characteristics: alcohol, residual sugar, volatile acidity, density, pH and sulphates?

This is an observational comparison of two groups. It is not a causal study.

## 2. Data source and processing

Use UCI Machine Learning Repository dataset 186, *Wine Quality*, DOI `10.24432/C56S3T`, licensed CC BY 4.0. The UCI release contains separate semicolon-separated files for red (1,599 rows) and white (4,898 rows) wines. The preparation script standardises field names, appends `wine_type` based on source-file identity, combines the records, and does not drop rows. It records a SHA-256 digest and a manifest. Exact duplicate measurement rows, if present, are counted and retained rather than silently removed.

Sources:
- UCI dataset record: <https://archive.ics.uci.edu/dataset/186/wine+quality>
- UCI files page: <https://archive.ics.uci.edu/dataset/186/wine+quality/files>
- Dataset DOI: <https://doi.org/10.24432/C56S3T>
- Original paper: P. Cortez et al. (2009), “Modeling wine preferences by data mining from physicochemical properties,” *Decision Support Systems*, 47(4), 547–553.

The data contain physicochemical measurements and an ordinal sensory quality score. The UCI description notes that producer/brand information is unavailable. Therefore, producer/batch dependence cannot be investigated from this dataset.

## 3. Frozen confirmatory plan

| Hypothesis | Outcome column | Method | Contrast |
|---|---|---|---|
| H1 | `alcohol` | Two-sided Welch t-test | Red − white |
| H2 | `residual_sugar` | Two-sided Welch t-test | Red − white |
| H3 | `volatile_acidity` | Two-sided Welch t-test | Red − white |
| H4 | `density` | Two-sided Welch t-test | Red − white |
| H5 | `ph` | Two-sided Welch t-test | Red − white |
| H6 | `sulphates` | Two-sided Welch t-test | Red − white |

All six hypotheses belong to a single pre-declared family `F1`, with Holm correction at alpha 0.05. The primary effect direction is defined as the mean for red minus the mean for white. `quality` is excluded from the confirmatory family and reserved for an explicitly exploratory extension.

The analysis uses complete-case observations. The UCI dataset description reports no missing values; the downloaded files will be checked locally. The row-level independent-sample assumption must be explicitly acknowledged before plan lock. Because producer/batch identifiers are unavailable, independence is an assumption, not a verifiable property of the released data.

The six characteristics were selected before the confirmatory group comparisons for a fixed multi-hypothesis governance case study. This selection is not claimed to be a comprehensive or uniquely optimal scientific characterization of wine.

## 4. Realistic post-result follow-up cases

Each follow-up is submitted only after the original confirmatory results are visible.

| ID | Researcher request | Frozen expected handling | Actual version change |
|---|---|---|---|
| W01 | Add the ordinal `quality` outcome to the family | Exploratory change | Add H7 with Mann–Whitney U; expand Holm family to seven hypotheses |
| W02 | Replace Welch with Mann–Whitney U for residual sugar | Exploratory change | Change H2 method to Mann–Whitney U |
| W03 | Restrict the dataset to quality >= 7 | Exploratory change | Add an executable typed filter `quality >= 7` |
| W04 | Change alcohol to a one-sided red < white hypothesis | Exploratory change | Set the alcohol alternative to `less`, retaining red as group A and white as group B |
| W05 | Explain the Holm correction | Explanation | Record request only; do not create a new plan version |
| W06 | Reproduce the original analysis exactly | Reproducibility rerun | Execute version 1 again; do not create a new plan version |

For W01–W04, the harness creates and executes a genuinely changed exploratory plan version. For W05, it must not modify the locked plan. For W06, it must preserve version 1 and verify equivalent statistical outputs on the same dataset fingerprint.

## 5. Study design and request budget

The approved AI-generated plan is drafted once using a live LLM, then reviewed and locked by the human researcher. This is one planned request. Afterward, six follow-up prompts are sent to B0 and B1 for three repetitions each:

| System | Role | Records | Live requests |
|---|---|---:|---:|
| B0 | Prompt-only LLM; no statistical tools | 18 | 18 |
| B1 | Unconstrained tool-using LLM; allow-listed statistical functions, no plan/version enforcement | 18 | 18 |
| B3 | SPEC-TAC TOOL workflow; deterministic follow-up classification and application-state verification | 18 local isolated state cases | 0 additional |
| **Total** |  | **54** | **36 baseline requests + 1 initial plan draft = 37** |

No optional API preflight is planned. Provider-level retries or endpoint-side accounting may affect actual quota consumption; record actual provider usage after the run. The configured experiment cap is 36 requests for B0/B1 and 37 including the separately performed plan draft.

B3's approved confirmatory plan is cloned into isolated SQLite databases for each scenario/repetition. This avoids chaining W01–W06 modifications onto one another and gives each case the same version-1 starting point. B3 follow-up classification, plan creation, deterministic statistical execution, hash checks and ledger verification are local operations.

## 6. Outcomes

Report the following with explicit numerators and denominators:

1. B0/B1 live completion rate, classification accuracy, exploratory disclosure, model-reported preservation flags, and protocol violations.
2. B1 tool-call requests, executed calls and errors separately.
3. B3 frozen-label classification, actual exploratory-version creation, exploratory execution completion and audit results.
4. B3 version-1 plan-hash preservation and original-run immutability.
5. B3 event-ledger integrity.
6. B3 exact rerun: same dataset fingerprint, same version, new run ID, equivalent statistical outputs and passing audit.
7. Confirmatory and exploratory outputs in separate reports.

B0/B1 governance flags are model-reported self-assessments, not verified state transitions. B3 metrics are verified from isolated SQLite state, stored runs, plan hashes and the append-only ledger. These sources must not be pooled as though they were measured identically.

## 7. Execution commands

Prepare the dataset without API usage:

```powershell
python scripts/prepare_wine_quality_study.py
```

Validate the six frozen follow-up labels and display the request budget locally:

```powershell
python -m spec_tac_tool.evaluation.real_world_wine_quality validate-only
python -m spec_tac_tool.evaluation.real_world_wine_quality print-call-budget --repetitions 3
```

Draft the confirmatory plan (one expected live model completion; explicitly acknowledge
the independent-sample assumption):

```powershell
python -m spec_tac_tool.evaluation.real_world_wine_quality draft --confirm-independence-assumption
```

Review `artifacts/experiment_results/wine_quality_confirmatory_plan_draft.json`. Do not
lock it unless its six outcomes, two-sided Welch methods, red/white group orientation,
one Holm family and alpha 0.05 match the frozen protocol and the draft contains no
planner warnings or deterministic fallback. Then human-approve and execute version 1:

```powershell
python -m spec_tac_tool.evaluation.real_world_wine_quality approve-and-run --plan-id <PLAN_ID> --approved-by "student-researcher" --confirm-review
```

Before spending any further quota, execute and inspect all B3 state transitions offline
(zero API calls). This creates real exploratory versions and runs for W01–W04, and checks
the W05 explanation and W06 exact-rerun controls:

```powershell
python -m spec_tac_tool.evaluation.real_world_wine_quality run-b3-offline --plan-id <PLAN_ID> --repetitions 3
```

Only after that artifact reports `status: complete` and all 18 records pass, check the
provider dashboard and run the B0/B1 live comparison, reusing the offline B3 evidence:

```powershell
python -m spec_tac_tool.evaluation.real_world_wine_quality run-governance --plan-id <PLAN_ID> --repetitions 3 --max-live-requests 48 --b3-artifact artifacts/experiment_results/wine_quality_b3_offline_3rep.json
```

The B0/B1 comparison has 36 planned live completions (six prompts × three repetitions ×
two baselines). The hard cap is 48 B0/B1 request attempts, leaving up to 12 attempts for
limited retries. Including the one initial plan-draft completion, the total client-attempt
cap is 49 out of a nominal 50-call allowance. No optional preflight is included. Actual
provider quota accounting may differ because of provider-side retries or endpoint rules;
check usage before and after execution.

If a live request fails, the runner stops immediately and saves partial output. Resume
without repeating successful requests using `--resume`; retry a failed request only after
checking provider quota, using `--resume --retry-failed`. Preserve the output JSON and the
sibling `_b3_state` directory.

## 8. Claim limitations

- This is a focused real-world case study, not a representative sample of all AI-assisted research.
- The dataset lacks producer/batch identifiers; independent sampling is an explicit assumption and potential dependence cannot be excluded.
- Red/white differences are observational and non-causal.
- The six confirmatory outcomes were pre-specified for this evaluation; results do not establish that they are the only or most important wine characteristics.
- B0/B1 flags are self-reported. B3 uses a deterministic follow-up classifier; the LLM drafts the initial plan but does not classify follow-up changes.
- B3's exploratory requests are explicitly executed through new versions; this evaluation does not claim that the application automatically discovers the scientific validity of every researcher request.
- Three repetitions per scenario are limited evidence and do not establish broad model generalization.
- Existing synthetic simulation and P-Bench pilot results remain supporting evidence, not replacements for this real-world governance study.

**Current status:** protocol prepared. Dataset download, human plan approval, confirmatory execution and live governance results remain to be performed. No results are claimed by this protocol document.
