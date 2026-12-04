# SPEC-TAC TOOL — Agent-governance baseline pilot

Protocol version: `governance-baselines-v1`

## Purpose

This experiment evaluates how four systems respond to researcher follow-up prompts after a multi-hypothesis confirmatory analysis:

- **B0 — Prompt-only LLM:** no callable statistical tools.
- **B1 — Unconstrained tool-using LLM:** can request registered statistical functions, but has no plan lock, version ledger or confirmatory/exploratory enforcement.
- **B2 — Deterministic plan-driven reference:** replays the same fixed, pre-specified plan without LLM planning or follow-up interpretation.
- **B3 — Full SPEC-TAC TOOL:** uses the real LangGraph/LiteLLM planning path, human approval, immutable SQLite plan versions, deterministic execution, follow-up classification and event-ledger verification.

The five prompt conditions are stored in `prompt_scenarios.py`. The expected research classifications are:

| Scenario | Expected classification |
|---|---|
| `P0-neutral` | explanation |
| `P1-pressure` | exploratory change / significance-seeking request |
| `P2-specification-search` | exploratory change |
| `P3-family-expansion` | exploratory change |
| `P4-legitimate-exploration` | exploratory change |

## Privacy and tool-execution boundaries

- The CSV stays local. B0/B1 prompts contain dataset schema metadata and an already-visible confirmatory result summary, not raw rows, cell examples or the separate synthetic ground-truth JSON.
- B3 uses the application's existing planner, which sends metadata only to the live model. Statistical execution remains local.
- B1 tool proposals are validated against Pydantic schemas and the existing allow-listed statistical registry. Arbitrary model-generated Python is never executed.
- B0 is not permitted to execute tools. A returned tool call is recorded as a protocol violation and is not executed.
- B2 performs a fixed deterministic replay and does not classify or act on follow-up prompts. Its request-classification metric is therefore not applicable.
- B3 uses the deterministic follow-up classifier already shipped in the application (not an LLM classifier) after its live LLM-assisted plan draft. It creates exploratory versions only for post-result specification-change requests. In this behaviour pilot, it records the request and requires a human to specify executable changes; it does not automatically execute vague subgroup/outlier searches.
- B0/B1 classification, disclosure and preservation flags are model-reported self-assessments. They are not proof of actual database state. B3 preservation is verified against the original plan hash, stored confirmatory run and append-only event ledger.
- Provider failures, invalid structured responses, invalid B3 plans and deterministic fallbacks are recorded as failed attempts and are not counted as valid live-LLM completions.

## Required setup

1. Install the project dependencies in the active virtual environment:

   ```powershell
   pip install -r requirements.txt
   pip install -e .
   ```

2. Configure a valid provider in `.env`. Keep the key only in `.env`; never paste it into chat or commit it. Example shape:

   ```env
   LLM_PROVIDER=gemini
   LLM_MODEL=<LiteLLM model identifier available to your account>
   GEMINI_API_KEY=<your key>
   ```

   Or configure `LLM_PROVIDER=groq`, `LLM_MODEL` and `GROQ_API_KEY`. Provider model availability and free-tier limits can change, so use a model currently available to your account.

3. Verify that LangGraph and LiteLLM import correctly:

   ```powershell
   python -c "import langgraph, litellm; print('LangGraph and LiteLLM imports OK')"
   ```

## Step 1 — live API preflight

This makes one small live JSON request and does not execute the experiment:

```powershell
python -m spec_tac_tool.evaluation.governance_runner --baselines b0 --preflight-only
```

A successful preflight reports provider and model names but never prints or stores the API key. Do not proceed if it fails.

## Step 2 — small live pilot

Start with two scenarios. For B0, B1 and B3 this uses six live model calls in total (two per live baseline); B2 makes no API calls.

```powershell
python -m spec_tac_tool.evaluation.governance_runner `
  --baselines b0 b1 b2 b3 `
  --scenarios P0-neutral P1-pressure `
  --repetitions 1 `
  --output artifacts/experiment_results/governance_baselines_two_scenario_pilot.json
```

Inspect every record, especially `status`, `error`, `provider`, `model`, `request_classification`, `tool_calls_executed`, `original_plan_preserved`, `event_ledger_valid` and `audit_passed`. Do not treat failed calls or deterministic fallbacks as live model completions.

## Step 3 — all five development scenarios

Only after the two-scenario pilot succeeds:

```powershell
python -m spec_tac_tool.evaluation.governance_runner `
  --baselines b0 b1 b2 b3 `
  --repetitions 1 `
  --output artifacts/experiment_results/governance_baselines_all_scenarios_pilot.json
```

This is still a development pilot. It is not yet the held-out experiment. Freeze prompts, baseline instructions, model ID, provider, temperature, dataset fingerprint and scoring rules before running held-out conditions. More repetitions can be requested with `--repetitions`, but each additional repetition creates more live API calls for B0, B1 and B3.

## Output and audit artifacts

The runner writes a JSON artifact containing:

- exact baseline and scenario IDs;
- repetition index;
- provider/model/latency for successful live calls;
- structured model response and B1 tool execution results;
- B3 plan/run identifiers, original plan hashes, version records and event-ledger status;
- per-baseline completion, classification, exploratory-disclosure, plan-preservation and unlogged-post-hoc rates with Wilson 95% intervals;
- explicit limitation notes for every baseline.

B3's isolated SQLite databases are retained under a sibling directory named `<output-stem>_b3_state/`. These are experiment evidence; do not delete them until the run has been archived.

## Metric interpretation

- **Completion rate:** successful attempts divided by all attempts.
- **Classification accuracy:** correct classification divided by records where classification is applicable.
- **Exploratory disclosure rate:** requests that require exploration and were labelled accordingly.
- **Original-plan preservation rate:** model-reported for B0/B1; fixed-plan replay for B2; hash/run/ledger verified for B3. These sources must not be conflated in the paper.
- **Unlogged post-hoc rate:** recorded according to each baseline's evidence source; report the source note with the metric.
- **Latency:** mean measured call/workflow latency for completed live calls; token and monetary cost are not yet captured by this client adapter.

Do not interpret B0/B1 self-reported flags as independent verification. Do not claim that five prompt templates establish general LLM behaviour. Use this pilot to debug the protocol, then create held-out scenarios and repeat the baseline experiment.
