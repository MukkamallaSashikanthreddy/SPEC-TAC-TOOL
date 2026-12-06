# Release and research-submission checklist

Use this before preparing a demonstration build, release or research submission. It is stricter than the everyday test checklist.

## Software quality

- [ ] Fresh environment installs using the documented Python version and dependency instructions.
- [ ] `python -m compileall -q src app.py` passes.
- [ ] `python -m pytest -q` passes.
- [ ] FastAPI health/docs endpoint responds in local smoke testing.
- [ ] Streamlit completes upload, profile, plan draft, review/lock, execution and report download.
- [ ] Optional live-provider path is separately smoke-tested only when needed; provider/model and quota use are recorded.
- [ ] Secrets, local databases, uploaded datasets and generated raw experiment data are absent from the release tree.

## Statistical and governance integrity

- [ ] Supported methods, assumptions, diagnostics, missing-data policy, effect sizes and confidence intervals are documented accurately.
- [ ] Correction family and alpha are preserved from reviewed plan through execution and report.
- [ ] Confirmatory plans and runs remain immutable after lock; post-result changes are exploratory.
- [ ] Audit failures and unsupported methods fail visibly rather than silently switching tests.
- [ ] Tests cover positive paths and governance/validation failure cases.

## Research evidence

- [ ] Research questions, hypotheses, primary outcomes, data-generating assumptions and metrics are frozen before final runs.
- [ ] Raw simulation/evaluation artifacts are archived with SHA-256 hashes and exact software/configuration versions.
- [ ] Monte Carlo uncertainty is reported for simulation estimates.
- [ ] P-Bench inclusion, reference-method parity, alternative direction and exclusions are independently reviewed.
- [ ] Governance prompts include independently authored held-out cases and pre-specified scoring rules.
- [ ] Ablations isolate plan locking, exploratory versioning, auditing and ledger mechanisms.
- [ ] Baselines receive comparable information and compute/API budgets where applicable.
- [ ] Related-work review is complete; novelty claims are supported.
- [ ] Tables and conclusions trace to archived artifacts and the stated protocol.

## Submission package

- [ ] README and documentation index are current.
- [ ] Architecture diagram matches the implementation.
- [ ] Known limitations and unsupported methods are explicit.
- [ ] Installation and reproduction steps have been independently followed.
- [ ] Dataset/model/provider licences and attribution requirements are satisfied.
- [ ] No claim of publication readiness, benchmark parity or novelty exceeds the evidence.
