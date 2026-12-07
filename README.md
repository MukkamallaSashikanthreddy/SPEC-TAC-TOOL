# SPEC-TAC TOOL

**SPEC-TAC TOOL: An Analysis-Plan-Governed Agentic AI Framework for Trustworthy Multi-Hypothesis Statistical Analysis**

SPEC-TAC TOOL is an Agentic AI-powered statistical research assistant. It turns a natural-language research question and CSV dataset into a reviewable analysis plan, requires explicit user approval before confirmatory inference, runs only registered statistical procedures, corrects p-values across pre-declared hypothesis families, and preserves all post-result changes as separately labelled exploratory versions.

> **Research status:** This repository is an initial working implementation, not evidence that the proposed research hypotheses have been proven or that the candidate contribution is novel. Run the benchmark experiments and complete the literature review before making research claims.

## What is implemented

- CSV upload, dataset SHA-256 fingerprinting, and metadata-only profiling (types, missingness, counts and duplicate rows). The pre-lock profiler does not run inferential tests.
- Pydantic schemas for requests, study context, hypotheses, correction families, plans, results and audits.
- A single LangGraph workflow with profiling, plan drafting and plan validation nodes. It stops for explicit human review/approval.
- LiteLLM adapter for Gemini, Groq or local Ollama-style models. It sends dataset metadata only, not raw rows. Deterministic local planning works without an API key.
- SQLite governance store with immutable locked plan versions, immutable run records, append-only events and a SHA-256 hash-chained ledger.
- Allow-listed deterministic tests: Welch two-sample t-test, paired t-test, Mann–Whitney U, chi-square, 2x2 Fisher exact, Pearson correlation and Spearman correlation.
- Family-level Bonferroni, Holm and Benjamini–Hochberg adjustments; no correction can also be declared for a genuinely single-hypothesis family.
- Supported effect sizes and intervals (not all tests provide an interval in this MVP); independent inference auditor; Markdown reports.
- FastAPI backend and Streamlit UI.
- A controlled synthetic multi-hypothesis generator/calibration runner and a manifest-driven P-Bench supported-subset runner.

## Multi-outcome planning fix (2026-12-03)

The deterministic planner now recognizes explicit requests such as “all six numerical outcomes” or `outcome_1 to outcome_6`. It creates one hypothesis per requested outcome and places the complete set in the selected correction family. The LLM path also rejects a draft that omits explicitly requested outcomes or does not respect a requested single-family correction, then falls back to the deterministic planner. For the bundled `controlled_multi_hypothesis_v1.csv`, enter `observation` as the unit of analysis and confirm independent observations if that matches your data-generation protocol.

If a provider key is invalid, the application can still draft and run the plan locally; the corrected deterministic planner handles all explicitly requested outcomes without an API key.

## Repository structure

```text
SPEC-TAC-TOOL/
├── .github/workflows/             # Automated Python compilation and tests
├── app.py                         # Streamlit UI entry point
├── src/spec_tac_tool/
│   ├── api.py                     # FastAPI endpoints
│   ├── graph/                     # LangGraph orchestrator and state
│   ├── llm/                       # LiteLLM adapter and prompts
│   ├── schemas/                   # Pydantic request/plan/result models
│   ├── data/                      # CSV loader, profiler, fingerprint, repository
│   ├── governance/                # Immutable plans, versions, event hash-chain
│   ├── statistics/                # Registered tests, diagnostics, corrections
│   ├── auditing/                  # Plan/provenance/result audit
│   ├── reporting/                 # Markdown report builder
│   ├── services/                  # Workflow and execution services
│   └── evaluation/                # Synthetic, governance and P-Bench runners
├── tests/                         # Unit, integration and regression tests
├── data/                          # Synthetic fixture; uploads/external data stay local
├── artifacts/                     # Local plans, runs, reports and experiment outputs
├── scripts/
│   ├── maintenance/               # Safe local repository housekeeping
│   └── research_audit/            # Read-only evidence review helpers
├── docs/
│   ├── reference/                 # Supplied project handoff materials
│   └── research/evidence/         # Dated aggregate-only research reports
├── .env.example                   # Safe provider configuration template
├── .gitignore / .gitattributes    # Local-file exclusions and line-ending policy
├── CONTRIBUTING.md / SECURITY.md # Contribution and data-handling guidance
├── pyproject.toml
└── requirements.txt
```

For the documentation entry point, see [docs/INDEX.md](docs/INDEX.md). Development setup and safe artifact handling are described in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md), and contributor expectations are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Requirements

- Python 3.11 or newer (tested in the provided build environment with Python 3.13).
- No paid API, GPU or model training is required.
- Optional Gemini or Groq API key for LLM-assisted plan drafting. The statistical engine, reports, governance and synthetic calibration run locally without one.

## Installation (Windows PowerShell)

```powershell
cd SPEC-TAC-TOOL
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
Copy-Item .env.example .env
```

On macOS/Linux:

```bash
cd SPEC-TAC-TOOL
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
cp .env.example .env
```

The default `.env.example` sets `LLM_PROVIDER=none`. Leave it that way to run the complete deterministic workflow without credentials. To enable an LLM, edit `.env` and set one provider plus its key and LiteLLM model string:

```dotenv
# Gemini example
LLM_PROVIDER=gemini
LLM_MODEL=gemini/gemini-3.8-flash
GEMINI_API_KEY=...

# OR Groq example
LLM_PROVIDER=groq
LLM_MODEL=groq/openai/gpt-oss-20b
GROQ_API_KEY=...
```

Model availability, free-tier quotas and data-use terms can change. Check the provider dashboard before running. Gemini's currently listed free tier may use submitted content to improve provider products; this application therefore sends column-level metadata only to the LLM and keeps raw rows on the local machine. Groq exposes a Free tier, but its Developer tier is metered/pay-as-you-go and requires a payment method; do not upgrade or enable paid usage for this zero-budget project. Verify the current account tier and model pricing before making any API call. Do not use hosted API mode for confidential or identifiable research data. If you need local-only processing, keep the provider disabled or configure a local LiteLLM/Ollama-compatible model.

## Run the application

Open two terminals in the repository root (with the virtual environment active).

**Terminal 1 — Streamlit UI:**

```bash
streamlit run app.py
```

**Terminal 2 — FastAPI backend:**

```bash
uvicorn spec_tac_tool.api:app --app-dir src --reload
```

API documentation is available at `http://127.0.0.1:8000/docs`.

The Streamlit UI operates directly against the local services and SQLite store. FastAPI is available for integrations and scripted workflows. Both use the same `.env` paths.

## First end-to-end workflow

1. Upload a CSV in **Upload & profile**.
2. Inspect row count, column types, missingness and category counts. No p-values are generated at this stage.
3. Enter the research question and explicitly describe the study design. Independence is a study-design property; do not infer it from the CSV.
4. Draft the plan. With no API key, a deterministic metadata-based planner proposes a narrow plan. With a configured model, LangGraph calls LiteLLM using metadata only and validates its JSON using Pydantic.
5. Review/edit the full plan JSON. Check the outcome, group values, method, hypothesis family, correction, alpha and missing-data policy.
6. Explicitly approve and lock the plan. The locked version is immutable and receives a SHA-256 hash.
7. Execute the confirmatory analysis. The app runs diagnostics and allow-listed statistical tools, then applies the plan's family correction and audits provenance/decisions.
8. Download the Markdown report.
9. A follow-up that changes subgroups, outcomes, exclusions or methods is recorded as a new exploratory plan version. The original locked confirmatory version and run remain unchanged.

## Supported statistical registry and limitations

| Method | Required columns/design | Effect size | Confidence interval |
|---|---|---|---|
| Welch two-sample t-test | Numeric outcome, two groups | Hedges' g | Welch mean-difference interval |
| Paired t-test | Numeric outcome, pair ID, two repeated conditions | Cohen's dz | Paired mean-difference interval |
| Mann–Whitney U | Numeric outcome, two independent groups | Rank-biserial correlation | Not yet included |
| Chi-square independence | Two categorical columns | Cramér's V | Not yet included |
| Fisher exact | Two categorical columns, 2x2 table | Odds ratio | Not yet included |
| Pearson correlation | Two numeric variables | Pearson's r | Fisher z interval |
| Spearman correlation | Two numeric variables | Spearman's rho | Not yet included |

The test registry is deliberately limited. Welch's test is the default independent-groups mean comparison; Mann–Whitney U is not automatically a median test. Shapiro–Wilk is not used as an automatic test switch. Independence is never claimed to be verified by the profiler. Missing observations are complete-case for the columns used by each registered test under the default policy; `fail_on_missing` instead stops the affected test. Typed filters in the plan's `filters` field are applied before diagnostics/tests; free-text inclusion/exclusion notes are descriptive only and are never silently executed. Complex repeated-measures, ANOVA/post-hoc families, regression, causal inference, survival analysis, Bayesian methods and multilevel methods are outside this MVP.

## Run tests

```bash
pytest
```

The tests cover metadata-only profiling, malformed CSV handling, registered statistical procedures against reference implementations, correction values against Statsmodels, plan locking and versioning, append-only ledger verification, and an end-to-end upload → lock → execute → report workflow.

## Run the controlled synthetic calibration

This experiment requires no API key, GPU or external dataset. It uses known data-generating processes and writes every replicate to a JSON artifact.

```bash
python -m spec_tac_tool.evaluation.run_experiments --replicates 500 --n-per-group 80 --family-size 5 --effect-size 0.5 --correction holm --output artifacts/experiment_results/holm_mixed_null.json
```

Set `--effect-size 0` to produce a global-null family. Use `--correction bonferroni`, `fdr_bh` or `none` to compare procedures. Change `--outcome-correlation`, `--sigma-a` and `--sigma-b` for correlated outcomes and variance imbalance. Use identical seeds and configurations when comparing conditions. Pilot sizes in the UI are only for development; choose final repetitions based on Monte Carlo interval precision and predefine the primary metric.

The current calibration script reports family-wise error rate (FWER), mean false-discovery proportion, null-test false rejection rate, power, Welch mean-difference interval coverage and Hedges' g mean absolute error. It does not yet implement the full study matrix for all distributions, missingness and prompt conditions. Extend the generator/configuration before presenting this as a complete evaluation.

## Controlled multi-hypothesis dataset

A fixed synthetic mixed-null fixture is included:

- `data/synthetic/controlled_multi_hypothesis_v1.csv`: 300 rows (150 independent synthetic observations per group), six numeric outcomes, correlated outcomes and unequal group variances.
- `data/synthetic/controlled_multi_hypothesis_v1_truth.json`: separate ground truth with the generator seed, SHA-256, effect sizes and null/non-null hypothesis IDs. **Do not include this truth file in model prompts**; it is for evaluator code only.
- H1, H3 and H5 are generated under the null; H2, H4 and H6 have non-zero mean differences. This describes the data-generating process, not the result of a statistical analysis.

Regenerate the fixed fixture using:

```bash
python -m spec_tac_tool.evaluation.create_synthetic_dataset
```

The general generator and Monte Carlo calibration runner can create other family sizes/seeds and vary effect, outcome correlation and variance. The fixed CSV is a development/evaluation fixture; empirical error-control claims require many independent simulation replicates and a pre-defined experiment protocol.

## P-Bench supported-subset runner

P-Bench's published tasks are not silently downloaded or treated as all supported. The published benchmark uses an R-based reference workflow, so tasks must be mapped only where the Python implementation reproduces the reference method faithfully.

Create a JSON manifest from the example at `docs/pbench_manifest.example.json` after downloading P-Bench under its current licence. Each task must identify its local CSV, question, implementation method, reference method, and an inclusion/exclusion decision. Keep answer keys out of model prompts. Run:

```bash
python -m spec_tac_tool.evaluation.pbench_runner docs/your_pbench_manifest.json --output artifacts/experiment_results/pbench_subset.json
```

The output contains included tasks, failed/excluded tasks and per-task method/p-value/decision comparisons. It reports only the exact mapped subset. No P-Bench results are included in this repository.

## Important research safeguards

- A locked analysis plan is immutable. Any outcome, subgroup, covariate, exclusion, hypothesis-family or method change after results are visible gets a new exploratory version by default.
- Exploratory results are never appended to the original confirmatory report.
- The LLM cannot execute arbitrary Python or directly calculate final numerical results.
- An audit pass means the implementation's declared checks passed; it does not certify the scientific validity of the study design or prove no one previously inspected the outcomes.
- Plan lock is an application-level provenance control, not a public preregistration service.
- Do not state that SPEC-TAC TOOL prevents all p-hacking or guarantees valid inference.
- Do not claim novelty until the related-work review (including P-Bench/Fisher-R1, StatABench and StatGuard-Agent) is complete.
- Do not claim the full 425-task P-Bench benchmark was run unless it actually was.

## Source specification and build verification

The supplied project handoff is preserved in `docs/reference/` (Markdown, editable DOCX and START_HERE note). The supplied architecture diagram is `docs/architecture.png`. Build checks and items not executed in this environment are recorded in `docs/build_verification.md`.

## Current build boundaries / manual verification required

- Install dependencies on your target Windows/Linux machine and verify model provider access with your own API key. No external API call was performed during this build.
- Free-tier rate limits and provider terms must be checked in the provider consoles when you deploy.
- P-Bench download, licence attribution, official R reference reconciliation and subset mapping require manual benchmark setup.
- The custom synthetic generator is operational but the final Monte Carlo matrix/sample size needs pilot justification and an experiment protocol freeze.
- Effect-size/CI coverage is intentionally incomplete for Mann–Whitney, categorical tests and Spearman; reports say when an interval is unavailable.
- LangGraph/LiteLLM provider calls require successful dependency installation and a valid model/key; deterministic mode is designed to continue without them.

## Research resources from the supplied handoff

- Fisher-R1 / P-Bench: https://arxiv.org/abs/2608.07437 and https://huggingface.co/datasets/May2222/P-Bench
- Fisher-R1 implementation: https://github.com/jmu27/FisherR1
- StatABench: https://arxiv.org/abs/2606.22977
- StatGuard-Agent comparison target: https://github.com/Cheng-Peng0718/StatGuard-Agent
- LangGraph Graph API: https://docs.langchain.com/oss/python/langgraph/graph-api
- LiteLLM providers: https://docs.litellm.ai/docs/providers/
- Gemini API model/pricing terms: https://ai.google.dev/gemini-api/docs/pricing
- Groq model catalogue: https://console.groq.com/docs/models

## Agent-governance baseline evaluation (B0–B3)

The live agent-behaviour pilot is separate from the local Monte Carlo calibration. It compares a prompt-only LLM (B0), an unconstrained allow-listed tool-using LLM (B1), a deterministic fixed-plan pipeline (B2) and the full application workflow (B3). See `docs/governance_experiment_protocol.md` for definitions, privacy boundaries, metric interpretation and the held-out protocol requirements.

After configuring a valid Gemini/Groq/Ollama provider in `.env`, run a single-request preflight:

```powershell
python -m spec_tac_tool.evaluation.governance_runner --baselines b0 --preflight-only
```

Then run the small two-scenario pilot (six live calls across B0/B1/B3; B2 is local):

```powershell
python -m spec_tac_tool.evaluation.governance_runner --baselines b0 b1 b2 b3 --scenarios P0-neutral P1-pressure --repetitions 1 --output artifacts/experiment_results/governance_baselines_two_scenario_pilot.json
```

Only after inspecting that artifact should you run all five scenarios. API failures and deterministic planner fallbacks are saved as failed attempts, not counted as live-LLM successes. B3 requires the real LangGraph runtime. B0/B1 behaviour flags are model-reported and must not be described as independently verified state changes.


## Real-world Wine Quality evaluation (2026-12-07)

The completed real-world case study is documented in [the aggregate-only Wine Quality governance report](docs/research/evidence/wine_quality_real_world_governance_2026-12-07.md). It uses the UCI Wine Quality dataset (6,497 red/white observations) and a frozen six-outcome confirmatory plan with two-sided Welch tests and Holm correction. All six hypotheses were rejected in this dataset; the findings are observational, not causal, and the source data does not provide producer/batch identifiers to verify independence.

The separate governance evaluation recorded 36/36 successful live B0/B1 completions (18 per baseline, six prompts x three repetitions) and 18/18 successful offline B3 application-state cases. B0/B1 used one OpenRouter free-tier model configuration, and their preservation/disclosure indicators are partly model-reported. These small targeted results do not establish general model behaviour or universal reliability. Raw experiment JSON and SQLite state remain local and Git-ignored; their SHA-256 digests and aggregate metrics are recorded in the report. No further live API calls are required for this completed evaluation.


## Licensing and attribution

The repository metadata currently identifies this as a proprietary student research project and does not grant an open-source licence. See [docs/LICENSING.md](docs/LICENSING.md) before redistributing source code, reports or benchmark-derived material.
