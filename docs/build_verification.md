# Build verification and known limitations

## Local verification performed

- Python syntax compilation: `python -m compileall -q src app.py`.
- Unit and integration tests: `PYTHONPATH=src pytest -q` — **22 tests passed** after the multi-outcome planner fix.
- Controlled fixture workflow smoke test: uploaded `controlled_multi_hypothesis_v1.csv`, drafted six hypotheses (H1–H6), assigned all six to correction family F1 with Holm correction, locked the plan, executed six Welch tests, and received a passing inference audit. This is a software integration check, not a reported research result.
- FastAPI health check was previously verified to return HTTP 200.

## Important local setup notes

- The deterministic planner now recognizes explicit all-outcome instructions, including “all six numerical outcomes” and `outcome_1 to outcome_6`. It creates one registered test per requested outcome and checks that an LLM-generated plan does not silently omit outcomes.
- In the Streamlit form, set **Unit of analysis** to `observation` for the bundled controlled synthetic fixture. Confirm independent observations only when the dataset's generation/design information supports that declaration.
- An invalid Gemini/Groq key does not prevent deterministic planning/statistical execution. It prevents LLM-assisted drafting until corrected.

## Runtime integrations not verified in this build environment

The build runtime did not have LangGraph, LiteLLM or Streamlit installed and could not reach package indexes. Therefore, the actual LangGraph package runtime, hosted Gemini/Groq requests and Streamlit browser UI still need verification on the user's networked Windows environment. The repository contains those integrations and the deterministic workflow fallback.

## Research execution not claimed

- No P-Bench tasks were downloaded or evaluated. The repository includes a manifest-driven runner, but each task needs manual mapping to a method that faithfully matches the benchmark's reference implementation.
- The synthetic generator and calibration runner are implemented. A final research experiment matrix, replication count, seeds, hypotheses, and analysis protocol must be fixed before reporting results. Do not treat development smoke checks as publication evidence.
- Gemini/Groq API access, quotas, terms and model availability must be checked by the project owner.
- The MVP does not implement the full statistical-method coverage described in the handoff. Its supported registry and confidence-interval coverage are listed in the README.

## Re-run checks locally

```bash
python -m compileall -q src app.py
pytest -q
```
