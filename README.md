# indian-smskit

Map Indian SMS **sender IDs** (TRAI DLT headers such as `VM-HDFCBK-S`) to the registered entity, a category, and fintech-oriented flags. Works offline: the dataset (~733k headers, from the BSNL DLT header list) ships inside the package.

> **Status: alpha (v0.1.0), not yet published.** The `smskit` name on PyPI belongs to an unrelated project, so this package is `indian-smskit` (import `indian_smskit`).

## Install (from source for now)

```bash
pip install -e ".[dev]"
```

## Use

```python
import indian_smskit as smskit

smskit.lookup("VM-HDFCBK-S")
# {'header': 'HDFCBK', 'entity_name': 'HDFC BANK LIMITED', 'category': 'Bank', 'is_bank': True,
#  'is_financial': True, 'match_type': 'exact', 'operator_prefix': 'VM', 'message_type': 'service', ...}

kit = smskit.SMSKit()
kit.search(entity_name="airtel", category="Telecom", limit=5)

import pandas as pd
df = pd.DataFrame({"sender": ["VM-HDFCBK-S", "AX-ICICIB", "ZZZZZZ"]})
df = kit.enrich(df, "sender")     # adds entity_name, category, risk_category, is_* flags, is_known_sender
X = kit.features(df)              # stable numeric feature matrix for ML
```

CLI: `smskit lookup VM-HDFCBK-S`, `smskit search --category Bank`, `smskit stats`.

### Things worth knowing
- **Headers are case-sensitive in the DLT registry.** Lookup tries an exact match first and falls back to case-insensitive (`match_type` tells you which).
- **Fuzzy matching is off by default.** A look-alike header (`HDFCBX`) is what a phishing sender would use; it must not silently resolve to the real bank. Opt in with `use_fuzzy=True`.
- **~94% of entities are `Unknown`.** Most DLT registrants are small businesses and individuals with no sector signal in their name. The classifier is rule-based and conservative: it prefers `Unknown` to a wrong label. A registry entry is evidence of *registration*, not of trustworthiness.

## Dataset (version in `metadata.json`)

| Category | Entities |
|---|---|
| Unknown | 692,752 |
| NBFC (incl. co-op credit societies, nidhis) | 19,971 |
| Bank | 6,341 |
| Telecom | 4,195 |
| Government | 3,214 |
| Fintech | 2,102 |
| Insurance | 1,833 |
| Shopping | 1,406 |
| Fuel | 742 |
| Utility | 321 |

Classification quality is checked by a hand-written gold set (`tests/test_classify.py`). **No accuracy percentage is claimed** until a larger labelled sample exists.

## REST API

```bash
pip install -e ".[api]"
uvicorn api.main:app --port 8000        # docs at http://localhost:8000/docs
```

| Endpoint | |
|---|---|
| `GET /entity/{sender}` | one lookup (`VM-HDFCBK-S` or `HDFCBK`) |
| `POST /batch` | up to 100 senders `{"senders": [...]}` |
| `GET /search?entity=&category=&limit=&offset=` | search with pagination |
| `GET /categories`, `/stats`, `/version`, `/health` | metadata |

Per-IP rate limit (default 100/hour, `SMSKIT_RATE_LIMIT`; `SMSKIT_TRUST_PROXY=1` behind a trusted proxy). A `Dockerfile` is included; the service has not been deployed anywhere yet.

## Updating the dataset

`backend/` downloads the BSNL list, parses, normalises, classifies and validates it (`python -m backend.main_pipeline`, needs `pdfplumber`). `.github/workflows/monthly_release.yml` runs this monthly and publishes `headers.parquet` + `metadata.json` (with SHA-256) as a release. The SDK's `update(url=..., meta_url=...)` (or `SMSKIT_DATA_URL` / `SMSKIT_META_URL`) downloads and verifies it. **The workflow has not been run end-to-end yet.**

## Development

```bash
pytest --cov=indian_smskit --cov=backend.classify --cov=api
python -m backend.rebuild_dataset      # re-classify the existing parquet without re-parsing PDFs
```

## Data source and licence

Code: MIT (see `LICENSE`). The dataset is derived from the public DLT header list published on the BSNL UCC portal; the `category` and flag columns are produced by this project's own rules. The registry contains business and individual registrant names exactly as registered. It is evidence that a sender ID is *registered*, not that the sender is trustworthy or that a category is correct. If you are listed and want an entry reviewed, open an issue.

Contributing: see `CONTRIBUTING.md`. Security reports: see `SECURITY.md`.
