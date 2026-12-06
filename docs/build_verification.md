# Build verification and known limitations

This record separates software checks from research evidence. Owner-reported local command output is identified as such; it is not represented as a hosted CI run performed by this documentation change.

## Latest owner-reported local test check

On 6 December 2026, the project owner ran the complete local test command from the Windows PowerShell repository working tree:

```powershell
python -m pytest -q
git diff --check
git status --short --branch
```

The displayed pytest output contained **73 passing test dots** and completed with `[100%]`. `git diff --check` emitted no whitespace errors. At that point the working tree was based on `main` and had local, uncommitted changes to `src/spec_tac_tool/governance/followup_classifier.py` plus two new classifier regression test files. This is an owner-reported local result, not a hosted CI result.

The additional final classifier hardening patch distributed with this evidence update was subsequently applied and tested in an isolated snapshot of the post-second-patch classifier files: **11/11 focused tests passed**, and a separate 32-prompt hand-authored regression matrix passed 32/32. The full repository suite has not yet been rerun with this additional patch applied; do not infer a final full-suite count from the earlier 73-test run.

## Latest committed GitHub verification

The live GitHub `main` branch was checked at commit `3a3c61f530b5648178deac955e9117a80d94edf7` (`fix: honor directional alternatives in Spearman tests`). GitHub Actions run #13 for that commit completed with conclusion `success`. The workflow compiles `src` and `app.py` and runs pytest on Python 3.11. It does not run the Streamlit browser workflow or call a hosted model provider. The result applies to the committed state only, not to subsequent uncommitted classifier changes.

## Earlier build verification

The earlier multi-outcome planner integration check recorded:

- Python syntax compilation with `python -m compileall -q src app.py`.
- A controlled-fixture workflow that drafted six hypotheses (H1–H6), grouped them into correction family F1 with Holm correction, locked the plan, executed six Welch tests and returned a passing inference audit.
- A prior FastAPI health check returning HTTP 200.

These earlier results are historical build context and do not replace a smoke test of the current local working tree.

## Research evidence consolidated on 6 December 2026

The dated reports in [`research/evidence/`](research/evidence/INDEX.md) summarise three evidence streams:

- **Synthetic calibration:** seven existing 5,000-replicate artifacts (35,000 replicate families total); stored aggregates recomputed from raw replicate records; 10,000 replicate-cluster bootstrap draws per artifact.
- **P-Bench:** a 31-task, single-run supported-subset execution pilot. The primary scoring follows the formal two-sided H1 wording on two directionally inconsistent Rwanda tasks; the previous one-sided version is retained as sensitivity analysis. This is not the full 425-task benchmark and does not measure autonomous method selection. Exact Welch reference-method parity remains limited for some outcome types.
- **Governance:** 70 selected primary records and 12/12 master validation checks passed. B0/B1 behaviour indicators are model-reported; B3 checks are application-state verified. P6–P9 are targeted repetitions, not untouched held-out scenarios.

These are internal evidence reports, not independent peer review or proof of general validity.

## Runtime integrations still requiring direct smoke testing

The following checks still require the owner's target Windows environment and browser:

- Verify a fresh dependency installation using the documented Python version.
- Verify the installed LangGraph runtime and a no-key deterministic workflow.
- Verify FastAPI `/health` and `/docs` on the current local tree.
- Verify the Streamlit browser UI through upload, profiling, plan drafting, review/lock, execution and report download.
- Verify a hosted model provider only when needed, with a single preflight and the project owner's current provider quota/terms. No live provider call is required for deterministic release checks.
- Confirm secrets, local databases, uploaded datasets and raw experiment artifacts are excluded from the release tree.

## Research interpretation limits

- Simulation results cover only the specified Gaussian two-group configurations; they do not establish general statistical validity.
- P-Bench is a 31-task manifest-driven, single-run execution pilot, not a full benchmark or planner method-selection evaluation.
- Governance evidence is targeted; B0/B1 flags are self-reported and P6–P9 are not held-out scenarios.
- The current evidence does not establish publication readiness, novelty, full benchmark competitiveness or universal prevention of p-hacking.

## Re-run checks locally

```powershell
python -m compileall -q src app.py
python -m pytest -q
git diff --check
```
