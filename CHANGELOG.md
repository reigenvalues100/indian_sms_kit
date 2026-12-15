# Changelog

## [Unreleased] - 0.1.0
- SDK: `lookup` (handset format `VM-HDFCBK-S`), `search`, `enrich`, `features`, `update` (SHA-256 verified), CLI.
- Dataset: 732,877 DLT headers, rule-based classifier v2 (see `backend/config/classification_rules.json`).
- REST API (FastAPI): `/entity`, `/batch`, `/search`, `/categories`, `/stats`, `/version`, `/health`.
- CI: test workflow and monthly dataset-refresh workflow.
