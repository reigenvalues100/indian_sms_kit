# Contributing

1. `pip install -e ".[dev]"`
2. `pytest` must pass; add tests for behaviour changes.
3. Classification changes: edit `backend/config/classification_rules.json`, add cases to `tests/test_classify.py`, then `python -m backend.rebuild_dataset`.
4. Prefer `Unknown` over a wrong category; a wrong label is worse than a missing one.
5. Report security issues privately via the repository's security advisory page, not a public issue.
