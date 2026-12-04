# Architecture and governance notes

![Supplied project architecture](architecture.png)

## Runtime sequence

```mermaid
flowchart TD
  A[CSV + research question + study design] --> B[LangGraph request/profile nodes]
  B --> C[Metadata-only profile]
  C --> D[LiteLLM plan draft or local rules]
  D --> E[Pydantic validation]
  E --> F[Human review]
  F -->|Explicit approval| G[Immutable plan version + SHA-256]
  G --> H[Pre-declared diagnostics]
  H --> I[Allow-listed statistical registry]
  I --> J[Family-level Holm / Bonferroni / BH]
  J --> K[Effect sizes / supported intervals]
  K --> L[Deterministic inference auditor]
  L --> M[Confirmatory report]
  M --> N{New specification?}
  N -->|No| O[Dashboard / export]
  N -->|Yes| P[New EXPLORATORY version]
  P --> H
```

## Trust boundaries

- The dataset remains on the local machine. The optional LLM receives the research question, user-entered study context and column-level metadata (names, dtypes, missingness and cardinality). It is not given raw rows or the benchmark answer key.
- The LLM produces a structured proposal only. Pydantic validates the plan; no model-produced Python is run.
- The statistical registry is a closed mapping of method IDs to Python functions.
- The plan lock is a human approval boundary. The application stores canonical plan JSON, its SHA-256 digest and the dataset digest.
- SQLite triggers reject updates/deletes to locked plan versions, stored analysis runs and audit events. Events form a SHA-256 linked chain.
- A post-result specification modification creates a new `EXPLORATORY` plan version with a parent-version pointer. The original `LOCKED` version and run are preserved.

## Why this is not a guarantee of preregistration

The lock proves that the application stored a specific plan before the application ran that version. It does not prove that the researcher had not inspected outcomes elsewhere, that study-design assumptions are true, or that every scientific choice was appropriate. It is an application-level provenance and disclosure mechanism, not a public third-party preregistration service.

## Implemented statistical methods

See the README support matrix. Unsupported methods fail closed. Diagnostics are recorded but do not silently replace the method selected in the locked plan. Variance diagnostics for Welch comparisons are informative only; independence requires user confirmation.
