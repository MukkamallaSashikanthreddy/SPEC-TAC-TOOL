# Security and data handling

SPEC-TAC TOOL is a local-first research application. Treat uploaded datasets, provider credentials, experiment artifacts and persisted application state as potentially sensitive.

## API credentials

- Store provider keys only in a local `.env` file.
- Never paste keys into source files, saved shell commands, issues, pull requests, logs or experiment reports.
- Verify provider account tier, model availability, data-use terms and pricing before hosted calls.
- Keep `LLM_PROVIDER=none` when live model assistance is not needed.
- Rotate a credential immediately if exposed.

## Data

- Do not commit identifiable/confidential research data, SQLite files, uploads or sensitive raw model responses.
- Do not send raw dataset rows or evaluator-only labels/answer keys to hosted models.
- Keep benchmark answer keys and synthetic ground truth separate from model-facing prompts.
- Inspect reports before sharing to ensure they contain no identifiers, raw rows, hidden answer keys or private local paths.

## Reporting an issue

Do not publish credentials, private data or exploit details in a public issue. Use the repository's private vulnerability reporting option if enabled; otherwise contact the maintainer privately through an established channel.
