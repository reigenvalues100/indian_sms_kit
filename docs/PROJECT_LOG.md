# indian-smskit development log

Rewritten 2026-12-15 after an audit. The previous log (superseded) described an API, website, CI, PyPI release and domains that did not exist, and quoted numbers that did not match the data. This log only records what is verifiable in the repository.

## 2026-08-01 → 2026-08-06 — Backend pipeline (real)
- BSNL DLT PDF parsed in 1000-page batches (`backend/parse_pdf.py`, `batch_parse_pdf.py`), normalised (`normalize.py`), classified, validated.
- Output: `headers_2026-08-06.parquet`, 732,877 rows (739,003 raw).
- Draft SDK written; tests were not run at the time.

## 2026-12-15 — Audit and rebuild (phases 1–5)
**Audit findings**
- API, website, CI workflows, docs, PyPI package, GitHub repo: not present. PyPI `smskit` is an unrelated project (abstack). `smskit.dev` / `api.smskit.dev` respond but appear unrelated to this project.
- Classifier (v1) labelled 617,109 / 732,877 rows `Unknown`, including HDFC Bank, SBI and ICICI; substring keywords (`VI`, `HP`) produced false Telecom hits; "Bajaj Foundation" was labelled Insurance; 6,081 rows had no category; a few `purpose` values contained leaked entity-name fragments.

**Done**
1. *Records*: redundant status files, an unused scaffold and ad-hoc scripts removed from the repository.
2. *Classifier v2* (`backend/classify.py`, `config/classification_rules.json`): vectorised, word-boundary regexes, priority order, false-positive guards, new Fintech category, co-operative credit societies → NBFC. 36 gold-set tests.
3. *Dataset rebuild* (`backend/rebuild_dataset.py`): cleaned + reclassified → `headers_2026-12-15.parquet` (SHA-256 of the file in metadata). Unknown is now 94.5% (honest: most registrants have no sector signal).
4. *SDK* renamed `indian-smskit` / `indian_smskit` (name collision). Rewritten: O(1) dict index, handset-format parsing (`VM-HDFCBK-S`), fuzzy off by default, vectorised `enrich`, stable `features`, bundled data, checksum-verified `update`. Windows cache path fixed. 83% coverage on SDK + classifier (measured).
5. *Automation*: `tests.yml` and `monthly_release.yml` written (untested; pipeline not run end-to-end since August).
6. *REST API* (`api/`): 7 endpoints, rate limiting, consistent errors, 12 tests; smoke-tested locally with uvicorn. Not deployed.

**Tests**: 80 passing (`pytest`).

## Open items
- Create the GitHub repo, commit, set real URLs in `pyproject.toml`; run the monthly workflow once manually.
- Hand-label ~500 random rows to measure real classifier precision/recall.
- Publish to TestPyPI → PyPI as `indian-smskit`.
- Verify BSNL data redistribution terms.
- Deploy API under a domain you own; build the website (phase 6).
- Python 3.9–3.12 compatibility only tested on 3.12.
