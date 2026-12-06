# Development guide

The [README](../README.md) remains the full user-facing application and research overview. This page covers local setup, routine checks and generated-file handling.

## Requirements

- Python 3.11 or newer.
- Windows PowerShell, macOS or Linux.
- Git.
- No paid API, GPU or model training is required for deterministic operation.

## Windows PowerShell setup

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
Copy-Item .env.example .env
```

The default `LLM_PROVIDER=none` is appropriate for tests and local deterministic workflows. Configure a provider only when a particular LLM-assisted workflow requires it. Never place credentials in commands, source files or experiment artifacts.

## Run the application

Streamlit UI:

```powershell
streamlit run app.py
```

FastAPI backend in a second terminal:

```powershell
uvicorn spec_tac_tool.api:app --app-dir src --reload
```

API interactive documentation: `http://127.0.0.1:8000/docs`.

## Quality checks

```powershell
python -m compileall -q src app.py
python -m pytest -q
git diff --check
git status --short --branch
```

The regular test suite and CI workflow must not call hosted LLM APIs. A provider preflight is separate and consumes quota.

## Local data and artifact policy

These paths are intentionally local and Git-ignored:

- `data/uploads/`: user-uploaded datasets.
- `data/external/`: downloaded benchmark datasets and local mappings.
- `artifacts/plans/`, `artifacts/runs/`, `artifacts/reports/`: application state and generated reports.
- `artifacts/experiment_results/`: raw simulation, benchmark and governance outputs.
- `artifacts/experiment_results/*_b3_state/`: isolated SQLite state from B3 evaluations.

The fixed synthetic fixture and its separate evaluator-only truth file are explicitly retained in Git. Never include the truth file or benchmark answer keys in model prompts.

Do not commit SQLite files, uploads, raw experiment JSON/CSV outputs, B3 databases, API keys, provider responses containing sensitive data or downloaded answer keys. Preserve raw experiment files and record SHA-256 hashes when preparing evidence archives.

### Archive incidental patch files and backups

The maintenance helper archives only an explicit allow-list of known root-level patch/support files, selected temporary folders and timestamped `.bak_*` backups. It does not delete files, reset tracked source edits or run `git clean`.

Preview first:

```powershell
.\scripts\maintenance\archive_local_artifacts.ps1
```

Apply only after reviewing the preview:

```powershell
.\scripts\maintenance\archive_local_artifacts.ps1 -Apply
```

The archive includes a Git status snapshot and separate staged/unstaged tracked-change patches. Review tracked edits separately before deciding whether to keep, commit or restore them.

## Git workflow

Use a focused branch for each feature or maintenance task. Inspect `git status` and `git diff` before staging. Stage only reviewed paths; avoid `git add .` when generated or local artifacts may be present.
