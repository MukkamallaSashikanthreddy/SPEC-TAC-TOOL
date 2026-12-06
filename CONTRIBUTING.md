# Contributing to SPEC-TAC TOOL

SPEC-TAC TOOL is an evolving student research implementation. Contributions must preserve analysis-plan governance and keep research claims aligned with the evidence actually available.

## Before changing code

1. Read the [project README](README.md) and [documentation index](docs/INDEX.md).
2. Check the supported statistical registry and known limitations in the README.
3. Identify whether a change affects plan schemas, plan locking, follow-up classification, auditing, statistical execution or evaluation metrics. Coordinate code, tests and documentation for cross-cutting changes.

## Development setup

Use Python 3.11 or newer. On Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
Copy-Item .env.example .env
```

Keep `LLM_PROVIDER=none` for deterministic local development. No API key is required for the statistical engine or test suite.

## Required checks

Run from the repository root:

```powershell
python -m compileall -q src app.py
python -m pytest -q
git diff --check
git status --short --branch
```

GitHub Actions runs compilation and the full test suite on Python 3.11. Live provider calls are not part of CI.

## Change expectations

- Add or update tests for behavioural changes, including failure paths and governance edge cases.
- Keep final numerical inference inside the registered deterministic statistical implementation. Never execute arbitrary model-generated Python.
- Keep the locked confirmatory plan and original run immutable. Post-result changes must be separately versioned and disclosed as exploratory.
- Do not infer independence from a CSV's shape or column names. Independence must be justified by study design.
- Preserve explicit correction-family membership and multiplicity handling.
- Update the README or relevant docs when methods, input requirements, limitations, experiment protocols or user workflows change.
- Keep API credentials in local `.env` only. Never commit secrets, private datasets, raw participant records or evaluator answer keys.
- Keep generated databases, uploads, experiment outputs and isolated B3 state databases under ignored local data/artifact paths.
- Do not version generated ZIP patches or large binary files unless explicitly intended.

## Pull request checklist

- [ ] Focused change and descriptive title.
- [ ] Relevant unit/integration/regression tests added or updated.
- [ ] Compilation and full test suite pass.
- [ ] `git diff --check` is clean.
- [ ] Documentation reflects new behaviour and its limitations.
- [ ] No secrets, local databases, generated raw outputs, benchmark answer keys or user data included.
- [ ] Research claims are restricted to tested conditions and stated evidence.

## Licensing

Project metadata currently describes this as a proprietary student research project. This guide does not grant a blanket open-source licence. Third-party benchmark datasets, model providers and reference implementations retain their own terms and attribution requirements.
