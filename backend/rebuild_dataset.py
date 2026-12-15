"""
Re-classify and clean an existing parsed dataset (no PDF re-parsing needed).

    python -m backend.rebuild_dataset [input.parquet] [--out datasets/processed]

Writes headers_<YYYY-MM-DD>.parquet and metadata_<YYYY-MM-DD>.json. Refuses to
write if validation fails.
"""
import argparse
import hashlib
import json
import logging
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from .classify import classify
from .validate import validate

logger = logging.getLogger(__name__)
PURPOSE_CANON = "Transactional/Service"


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["header"] = df["header"].astype(str).str.strip()
    df["entity_name"] = df["entity_name"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    # PDF line-wrap leaked entity-name fragments into `purpose` for a handful of rows.
    df["purpose"] = df["purpose"].fillna(PURPOSE_CANON).astype(str).str.strip()
    df.loc[df["purpose"].str.startswith(PURPOSE_CANON), "purpose"] = PURPOSE_CANON
    df = df[(df["header"] != "") & (df["entity_name"] != "")]
    df = df.drop_duplicates(subset=["header"], keep="first")
    return df.reset_index(drop=True)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rebuild(src: Path, out_dir: Path, version: str | None = None) -> dict:
    version = version or date.today().isoformat()
    df = clean(pd.read_parquet(src))
    df = classify(df)
    ok, report = validate(df)
    if not ok:
        raise SystemExit(f"Validation failed, not writing output: {report['errors']}")
    out_dir.mkdir(parents=True, exist_ok=True)
    pq = out_dir / f"headers_{version}.parquet"
    df.to_parquet(pq, index=False)
    meta = {
        "version": version,
        "rows": int(len(df)),
        "sha256": file_sha256(pq),
        "source": "BSNL DLT header list",
        "source_file": Path(src).name,
        "categories": {k: int(v) for k, v in df["category"].value_counts().items()},
        "classification_rules": json.load(open(Path(__file__).parent / "config" / "classification_rules.json"))["version"],
    }
    (out_dir / f"metadata_{version}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser()
    ap.add_argument("src", nargs="?", default="datasets/processed/headers_2026-08-06.parquet")
    ap.add_argument("--out", default="datasets/processed")
    ap.add_argument("--version")
    a = ap.parse_args()
    print(json.dumps(rebuild(Path(a.src), Path(a.out), a.version), indent=2))
