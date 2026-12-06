## Summary

Describe the change and why it is needed.

## Verification

- [ ] `python -m compileall -q src app.py`
- [ ] `python -m pytest -q`
- [ ] `git diff --check`
- [ ] CI passes (when applicable)

## Governance and research impact

- [ ] Confirmatory plan immutability is preserved.
- [ ] Post-result changes remain explicitly exploratory.
- [ ] Statistical methods and correction-family behaviour are covered by tests.
- [ ] Research claims match the evidence and stated limitations.
- [ ] Documentation updated where user-visible behaviour or supported scope changed.

## Data and security

- [ ] No API keys, local databases, uploaded private data or sensitive model responses.
- [ ] No evaluator-only truth files or benchmark answer keys in model prompts.
- [ ] No generated raw experiment outputs or temporary artifacts added unintentionally.
