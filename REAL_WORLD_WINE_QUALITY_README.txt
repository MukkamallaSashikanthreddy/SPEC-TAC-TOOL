SPEC-TAC TOOL — Real-world Wine Quality governance study package

Purpose
-------
This package prepares the UCI Wine Quality dataset and runs a focused real-world
governance case study through the existing SPEC-TAC TOOL services. It does not
change the production statistical registry or follow-up classifier.

Included files
--------------
- scripts/prepare_wine_quality_study.py
  Downloads UCI dataset 186, validates the red/white source files, adds wine_type,
  retains all rows, and writes an ignored local CSV plus SHA-256 manifest.
- src/spec_tac_tool/evaluation/real_world_wine_quality.py
  Implements live plan draft, explicit human approval/lock, confirmatory execution,
  B3-only offline state validation, and B0/B1 live baseline comparisons.
- tests/test_wine_quality_study_preparation.py
- tests/test_real_world_wine_quality_protocol.py
- docs/research/real_world_wine_quality_protocol_v1.md

Apply the add-only patch at the repository root. It creates new files only; it does
not overwrite existing application files or local experiment artifacts.

Offline preparation and validation (zero API calls)
---------------------------------------------------
1. Download, validate and combine the UCI data:
   python scripts/prepare_wine_quality_study.py

2. Validate all six follow-up prompts against the current deterministic classifier:
   python -m spec_tac_tool.evaluation.real_world_wine_quality validate-only

3. Print the planned request budget:
   python -m spec_tac_tool.evaluation.real_world_wine_quality print-call-budget --repetitions 3

4. Run the complete project tests:
   python -m pytest -q

Live plan draft (one expected model request)
--------------------------------------------
The independent-sample assumption must be explicitly acknowledged. The UCI data
do not include producer/batch IDs, so possible clustering cannot be assessed.

   python -m spec_tac_tool.evaluation.real_world_wine_quality draft --confirm-independence-assumption

Review artifacts/experiment_results/wine_quality_confirmatory_plan_draft.json. Do not
lock a draft with warnings, deterministic fallback, unsupported fields, a missing
outcome, an incorrect direction, or an incorrect correction family. The validator
requires exactly six two-sided Welch hypotheses (red minus white), one Holm family
F1 and alpha 0.05.

After reviewing the complete draft, approve and execute version 1:

   python -m spec_tac_tool.evaluation.real_world_wine_quality approve-and-run --plan-id <PLAN_ID> --approved-by "student-researcher" --confirm-review

Offline B3 state validation (zero API calls)
--------------------------------------------
Run this only after the original confirmatory version 1 has been locked and executed:

   python -m spec_tac_tool.evaluation.real_world_wine_quality run-b3-offline --plan-id <PLAN_ID> --repetitions 3

This creates 18 isolated B3 cases (six follow-ups x three repetitions), executing
real exploratory plan versions for W01-W04 and verifying unchanged version 1 for
W05-W06. Preserve the JSON artifact and sibling _b3_state directory.

Live governance comparison (planned 36 follow-up requests)
-----------------------------------------------------------
Check the provider dashboard before starting. No extra API preflight is planned.
The initial plan draft above uses one expected live completion. The following B0/B1
comparison uses 36 planned completions (six prompts x three repetitions x two
baselines). Its safety cap is 48 B0/B1 request attempts, leaving up to 12 attempts
for retries. Including the initial plan draft, the total cap is 49 client attempts
out of a nominal quota of 50. Provider-side retries or billing rules can differ, so
verify actual provider usage after execution.

   python -m spec_tac_tool.evaluation.real_world_wine_quality run-governance --plan-id <PLAN_ID> --repetitions 3 --max-live-requests 48 --b3-artifact artifacts/experiment_results/wine_quality_b3_offline_3rep.json

If a live request fails, the harness stops at the first failure and saves a partial
artifact. Resume without repeating successful responses using --resume. Retry a failed
request only after checking the provider dashboard, with --resume --retry-failed.
Never delete the partial JSON or _b3_state directory.

API-call accounting
-------------------
- Initial AI-assisted plan draft: 1 expected completion.
- B0 prompt-only baseline: 18 expected completions.
- B1 unconstrained tool-using baseline: 18 expected completions.
- B3: 18 local isolated application-state cases; no additional model calls.
- Planned total: 37 expected completions.
- Hard total client-attempt cap: 49 including the initial draft; no optional preflight.

The project harness does not execute B0/B1 arbitrary code. B1 requests only registered
statistical tools, which are validated and executed locally. B0/B1 governance flags are
model-reported; B3 state assertions are read from isolated SQLite databases.

Scientific limitations
----------------------
This is an observational red/white comparison, not a causal study. The row-level
independence assumption must be acknowledged, and possible producer/batch clustering
cannot be ruled out because the released dataset does not provide those identifiers.
The six outcomes are fixed for this governance case study, not claimed to be the only
or most important wine characteristics. Three repetitions across six prompts provide
limited case-study evidence, not broad language generalization.
