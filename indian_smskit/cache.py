"""Data location, bundled-data bootstrap and updates for indian-smskit."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Optional

PACKAGE_DATA = Path(__file__).parent / "data"
DATA_FILE = "headers.parquet"
META_FILE = "metadata.json"

# Where `update()` looks for newer datasets. Set SMSKIT_DATA_URL / SMSKIT_META_URL
# (or pass urls explicitly) -- there is intentionally no hard-coded default until
# the project has a public release location.
ENV_DATA_URL = "SMSKIT_DATA_URL"
ENV_META_URL = "SMSKIT_META_URL"
ENV_CACHE_DIR = "SMSKIT_CACHE_DIR"


def get_cache_dir() -> Path:
    """Platform-specific cache directory (created if missing)."""
    override = os.environ.get(ENV_CACHE_DIR)
    if override:
        d = Path(override)
    elif sys.platform == "win32":
        d = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "indian-smskit"
    elif sys.platform == "darwin":
        d = Path.home() / "Library" / "Caches" / "indian-smskit"
    else:
        d = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "indian-smskit"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_data_path() -> Path:
    """Path of the dataset in use: cached copy if present, else the bundled one."""
    cached = get_cache_dir() / DATA_FILE
    if cached.exists() and cached.stat().st_size > 0:
        return cached
    return PACKAGE_DATA / DATA_FILE


def get_meta_path() -> Path:
    cached = get_cache_dir() / META_FILE
    if cached.exists() and get_data_path().parent == cached.parent:
        return cached
    return PACKAGE_DATA / META_FILE


def cache_exists() -> bool:
    p = get_data_path()
    return p.exists() and p.stat().st_size > 0


def get_cache_info() -> dict:
    p = get_data_path()
    if not p.exists():
        return {"exists": False, "path": str(p), "size": 0, "modified": None}
    st = p.stat()
    return {
        "exists": True,
        "path": str(p),
        "bundled": p.parent == PACKAGE_DATA,
        "size": st.st_size,
        "size_mb": round(st.st_size / 1048576, 1),
        "modified": st.st_mtime,
    }


def get_metadata() -> Optional[dict]:
    try:
        return json.loads(get_meta_path().read_text(encoding="utf-8"))
    except Exception:
        return None


def load_data():
    """Load the dataset into a DataFrame (None if unavailable)."""
    import pandas as pd

    p = get_data_path()
    return pd.read_parquet(p) if p.exists() else None


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_data(url: Optional[str] = None, meta_url: Optional[str] = None, force: bool = False) -> bool:
    """Download a dataset into the cache, verifying its SHA-256 when metadata is available.

    Returns True if a new dataset was installed, False if already current.
    Raises RuntimeError if no URL is configured and ValueError on checksum mismatch.
    """
    import requests

    url = url or os.environ.get(ENV_DATA_URL)
    meta_url = meta_url or os.environ.get(ENV_META_URL)
    if not url:
        raise RuntimeError(f"No dataset URL configured. Pass url= or set {ENV_DATA_URL}.")

    remote_meta = None
    if meta_url:
        r = requests.get(meta_url, timeout=30)
        r.raise_for_status()
        remote_meta = r.json()
        local = get_metadata() or {}
        if not force and local.get("sha256") and local.get("sha256") == remote_meta.get("sha256"):
            return False

    cache = get_cache_dir()
    tmp = cache / (DATA_FILE + ".part")
    with requests.get(url, timeout=120, stream=True) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)

    if remote_meta and remote_meta.get("sha256") and _sha256(tmp) != remote_meta["sha256"]:
        tmp.unlink(missing_ok=True)
        raise ValueError("Downloaded dataset failed SHA-256 verification")

    os.replace(tmp, cache / DATA_FILE)
    if remote_meta:
        (cache / META_FILE).write_text(json.dumps(remote_meta, indent=2), encoding="utf-8")
    return True


def clear_cache() -> bool:
    """Remove downloaded datasets (the bundled copy is untouched)."""
    d = get_cache_dir()
    for name in (DATA_FILE, META_FILE, DATA_FILE + ".part"):
        (d / name).unlink(missing_ok=True)
    return True


def reset_to_bundled() -> None:
    clear_cache()
