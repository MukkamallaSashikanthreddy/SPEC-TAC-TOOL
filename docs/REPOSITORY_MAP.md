# Repository map

The project is organised by application responsibility. Generated datasets, databases and experiment outputs are intentionally kept outside version control, except for the fixed synthetic development fixture and its evaluator-only truth file.

```text
SPEC-TAC-TOOL/
├── .github/workflows/             # Automated compilation and tests
├── app.py                         # Streamlit entry point
├── src/spec_tac_tool/
│   ├── api.py                     # FastAPI routes
│   ├── graph/                     # LangGraph state and workflow
│   ├── llm/                       # LiteLLM adapter, provider config and prompts
│   ├── schemas/                   # Pydantic request, plan, result and audit models
│   ├── data/                      # CSV loading, profiling, fingerprints and persistence
│   ├── governance/                # Plan locking, versioning, follow-up and ledger
│   ├── statistics/                # Registered tests and multiplicity corrections
│   ├── auditing/                  # Result and provenance checks
│   ├── reporting/                 # Report generation
│   ├── services/                  # Planning, workflow and execution
│   └── evaluation/                # Synthetic, governance and P-Bench runners
├── tests/                         # Unit, integration and regression tests
├── data/                          # Synthetic fixture; uploads/external data local
├── artifacts/                     # Local plans, runs, reports and experiment outputs
├── scripts/
│   ├── maintenance/               # Safe local repository housekeeping
│   └── research_audit/             # Read-only evidence audit helpers
├── docs/
│   ├── reference/                 # Supplied project handoff materials
│   └── research/evidence/         # Dated aggregate-only research reports
├── .env.example                   # Safe provider configuration template
├── .gitignore / .gitattributes    # Local exclusions and line-ending policy
├── CONTRIBUTING.md / SECURITY.md  # Contributor and data-handling guidance
├── pyproject.toml
└── requirements.txt
```

## Main code boundaries

| Area | Responsibility |
|---|---|
| `schemas/` | Validated structures and allowed plan fields. |
| `services/planner.py` and `graph/` | Draft and validate plans; LLM output is not final statistical computation. |
| `statistics/` | Registered deterministic procedures and correction methods. |
| `governance/` | Immutable confirmatory plans and separately recorded exploratory follow-ups. |
| `auditing/` | Run results, provenance and inference-constraint checks. |
| `evaluation/` | Synthetic calibration, governance baselines and manifest-mapped P-Bench tasks. |
| `tests/` | Local deterministic behaviour and regression boundaries. |

## Local-only paths

Uploads, external benchmark data, plans, runs, reports, experiment results and isolated B3 state databases are not part of the distributable source tree. Keep evaluator-only truth and answer-key material out of model prompts and public artifacts.
