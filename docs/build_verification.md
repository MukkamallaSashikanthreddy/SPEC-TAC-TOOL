# Build verification and known limitations

This record separates software checks from research evidence. Owner-reported local command output is identified as such; it is not represented as a hosted CI run performed by this documentation change.

## Latest owner-reported local test check

On 6 December 2026, the project owner ran the following from the Windows PowerShell repository working tree:

```powershell
python -m pytest -q
git diff --check
git status --short --branch
git log -1 --oneline
```

The displayed pytest output contained **65 passing test dots** and completed with `[100%]`. `git diff --check` emitted no whitespace errors. Git printed LF-to-CRLF working-copy warnings for `src/spec_tac_tool/statistics/tests.py` and `tests/test_statistics.py`; those are line-ending warnings, not test failures.

The repository was at commit `535f3e1` (`Fix governance reproducibility timestamp comparison`), with two modified tracked test files and multiple untracked local support/backup artifacts. Those working-tree changes were not part of that commit and were not included in the repository-organization branch. The passing suite therefore reflects the project owner's local working tree at the time of the run.

## Earlier build verification

The earlier multi-outcome planner integration check recorded:

- Python syntax compilation with `python -m compileall -q src app.py`.
- A controlled-fixture workflow that drafted six hypotheses (H1–H6), grouped them into correction family F1 with Holm correction, locked the plan, executed six Welch tests and returned a passing inference audit.
- A prior FastAPI health check returning HTTP 200.

The earlier 22-test count is historical and is superseded by the 65-test owner-reported run above. It is retained only as historical build context.

## Research evidence consolidated on 6 December 2026

The dated reports in [`research/evidence/`](research/evidence/INDEX.md) summarise three evidence streams:

- **Synthetic calibration:** seven existing 5,000-replicate artifacts; stored aggregates recomputed from raw replicate records; 10,000 replicate-cluster bootstrap draws per artifact.
- **P-Bench:** a provisional 31-task, single-run supported-subset execution pilot. This is not the full 425-task benchmark and does not measure autonomous method selection. Welch reference-method and alternative-direction parity remain under review.
- **Governance:** 70 selected primary records and 12/12 master validation checks passed. B0/B1 behaviour indicators are model-reported; B3 checks are application-state verified. P6–P9 are targeted repetitions, not untouched held-out scenarios.

These are internal evidence reports, not independent peer review or proof of general validity.

## Runtime integrations still requiring direct smoke testing

- Verify a fresh dependency installation on the target Windows machine.
- Verify the installed LangGraph runtime and a no-key deterministic workflow.
- Verify the Streamlit browser UI through upload, profiling, plan drafting, review/lock, execution and report download.
- Verify FastAPI routes and interactive documentation.
- Verify a hosted model provider only when needed, with a single preflight and the project owner's current provider quota/terms.

The GitHub Actions workflow runs Python compilation and the full test suite. It does not invoke live providers or consume model API quota. Its first hosted run must be checked after this branch is opened as a pull request.

## Research work not yet complete

- P-Bench reference-method and direction parity, followed by a frozen inclusion manifest.
- A distinct and fair method-selection evaluation if making autonomous test-selection claims.
- Independently authored held-out governance prompts and pre-specified scoring.
- Ablations isolating plan lock, exploratory versioning, audit and ledger mechanisms.
- A current related-work review and independent reproduction of the evidence package.

Do not claim novelty, general benchmark parity, publication readiness or universal statistical validity based on the current evidence.

## Re-run checks locally

```powershell
python -m compileall -q src app.py
python -m pytest -q
git diff --check
```
