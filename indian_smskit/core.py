"""Core SMSKit class: sender-ID lookup, search, DataFrame enrichment, features."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from .cache import (
    cache_exists, clear_cache, download_data, get_cache_info, get_metadata, load_data,
)
from .utils import candidates, clean_text, parse_sender, validate_dataframe

FLAGS = [
    "is_financial", "is_bank", "is_nbfc", "is_fintech", "is_insurance",
    "is_government", "is_telecom", "is_utility", "is_fuel", "is_shopping",
]
CATEGORIES = [
    "Bank", "NBFC", "Fintech", "Insurance", "Government",
    "Telecom", "Fuel", "Utility", "Shopping", "Unknown",
]
OUTPUT_COLUMNS = ["header", "entity_name", "category", "risk_category", "purpose", *FLAGS]


class SMSKit:
    """Maps SMS sender IDs (DLT headers) to the registered entity and its category.

    >>> sdk = SMSKit()
    >>> sdk.lookup("VM-HDFCBK-S")["category"]
    'Bank'
    """

    def __init__(self, auto_download: bool = True, data: Optional[pd.DataFrame] = None):
        self.data: Optional[pd.DataFrame] = None
        self.metadata: Optional[dict] = None
        self._loaded = False
        self._exact: Dict[str, int] = {}
        self._upper: Dict[str, int] = {}
        self._upper_keys: Optional[List[str]] = None
        if data is not None:
            self._set_data(data)
        else:
            self._load_data()

    # ------------------------------------------------------------------ data
    def _set_data(self, df: pd.DataFrame) -> None:
        df = df.reset_index(drop=True).copy()
        for flag in FLAGS:
            if flag not in df.columns:
                df[flag] = False
            df[flag] = df[flag].fillna(False).astype(bool)
        for col in ("entity_name", "category", "purpose", "risk_category"):
            if col not in df.columns:
                df[col] = None
        self.data = df
        headers = df["header"].astype(str).tolist()
        n = len(headers)
        # first occurrence wins (iterate reversed so earlier rows overwrite later ones)
        self._exact = dict(zip(reversed(headers), range(n - 1, -1, -1)))
        self._upper = dict(zip(reversed([h.upper() for h in headers]), range(n - 1, -1, -1)))
        self._upper_keys = None
        self._loaded = True

    def _load_data(self) -> bool:
        try:
            df = load_data()
            if df is None:
                return False
            self.metadata = get_metadata()
            self._set_data(df)
            return True
        except Exception as e:  # pragma: no cover - surfaced via is_loaded
            print(f"Error loading data: {e}")
            return False

    def _require(self) -> None:
        if not self._loaded or self.data is None:
            raise RuntimeError("Dataset not loaded.")

    # ---------------------------------------------------------------- lookup
    def _find(self, sender: Any, fuzzy: bool, fuzzy_threshold: float) -> Optional[tuple]:
        """Return (row position, match_type, score) or None."""
        cands = candidates(sender)
        for c in cands:
            pos = self._exact.get(c)
            if pos is not None:
                return pos, "exact", 100.0
        for c in cands:
            pos = self._upper.get(c.upper())
            if pos is not None:
                return pos, "case_insensitive", 100.0
        if fuzzy and cands:
            from rapidfuzz import fuzz, process

            if self._upper_keys is None:
                self._upper_keys = list(self._upper.keys())
            target = cands[-1].upper()
            best = process.extractOne(target, self._upper_keys, scorer=fuzz.ratio, score_cutoff=fuzzy_threshold)
            if best:
                return self._upper[best[0]], "fuzzy", float(best[1])
        return None

    def lookup(self, sender: str, use_fuzzy: bool = False, fuzzy_threshold: float = 90.0) -> Dict[str, Any]:
        """Look up a sender ID. Accepts ``HDFCBK`` or the handset form ``VM-HDFCBK-S``.

        Returns ``{}`` when not found. Fuzzy matching is OFF by default: a look-alike
        header (``HDFCBX``) is exactly what a phishing sender would use, so it must never
        silently resolve to the real bank.
        """
        self._require()
        found = self._find(sender, use_fuzzy, fuzzy_threshold)
        if found is None:
            return {}
        pos, match_type, score = found
        out = self._format_row(self.data.iloc[pos])
        parsed = parse_sender(sender)
        out.update(
            {"input": sender, "match_type": match_type, "match_score": score,
             "operator_prefix": parsed["prefix"], "message_type": parsed["message_type"]}
        )
        return out

    def lookup_many(self, senders: List[str], use_fuzzy: bool = False) -> List[Dict[str, Any]]:
        """Look up many senders; unknown ones yield ``{}`` in the same position."""
        return [self.lookup(s, use_fuzzy=use_fuzzy) for s in senders]

    # ---------------------------------------------------------------- search
    def search(
        self,
        entity_name: Optional[str] = None,
        category: Optional[str] = None,
        limit: int = 10,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Search by (partial, case-insensitive) entity name and/or exact category."""
        self._require()
        df = self.data
        mask = pd.Series(True, index=df.index)
        if entity_name:
            mask &= df["entity_name"].str.contains(clean_text(entity_name), case=False, na=False, regex=False)
        if category:
            mask &= df["category"].str.lower() == category.lower()
        sub = df[mask].iloc[offset: offset + limit]
        return [self._format_row(r) for r in sub.to_dict("records")]

    def count(self, entity_name: Optional[str] = None, category: Optional[str] = None) -> int:
        self._require()
        df = self.data
        mask = pd.Series(True, index=df.index)
        if entity_name:
            mask &= df["entity_name"].str.contains(clean_text(entity_name), case=False, na=False, regex=False)
        if category:
            mask &= df["category"].str.lower() == category.lower()
        return int(mask.sum())

    # ---------------------------------------------------------------- enrich
    def enrich(
        self,
        df: pd.DataFrame,
        column: str,
        inplace: bool = False,
        drop_original: bool = False,
        use_fuzzy: bool = False,
    ) -> pd.DataFrame:
        """Add entity/category columns for a column of sender IDs (vectorised over unique senders)."""
        if not validate_dataframe(df, column):
            raise ValueError(f"Invalid DataFrame or column '{column}'")
        self._require()
        result = df if inplace else df.copy()

        senders = result[column]
        uniq = senders.dropna().astype(str).unique()
        positions = {}
        for s in uniq:
            f = self._find(s, use_fuzzy, 90.0)
            if f is not None:
                positions[s] = f[0]
        pos = senders.astype("string").map(positions).astype("float")  # NaN where unmatched
        hit = pos.notna().to_numpy()
        taken = self.data.iloc[pos[hit].astype(int).to_numpy()]

        for col in ("entity_name", "category", "risk_category", "purpose"):
            vals = np.full(len(result), None, dtype=object)
            vals[hit] = taken[col].to_numpy()
            result[col] = vals
        for flag in FLAGS:
            vals = np.zeros(len(result), dtype=bool)
            vals[hit] = taken[flag].to_numpy()
            result[flag] = vals
        result["is_known_sender"] = hit

        if drop_original:
            result = result.drop(columns=[column])
        return result

    # -------------------------------------------------------------- features
    def features(self, df: pd.DataFrame) -> pd.DataFrame:
        """ML-ready numeric features from an enriched frame (stable column set)."""
        out = pd.DataFrame(index=df.index)
        cat = df["category"] if "category" in df.columns else pd.Series("Unknown", index=df.index)
        cat = cat.fillna("Unknown")
        for c in CATEGORIES:
            out[f"cat_{c.lower()}"] = (cat == c).astype(int)
        for flag in FLAGS:
            out[flag] = df[flag].fillna(False).astype(int) if flag in df.columns else 0
        out["is_known_sender"] = df["is_known_sender"].astype(int) if "is_known_sender" in df.columns else cat.ne("Unknown").astype(int)
        risk_map = {"Low": 0, "Medium": 50, "High": 100}
        risk = df["risk_category"] if "risk_category" in df.columns else pd.Series(None, index=df.index)
        out["risk_score"] = risk.map(risk_map).fillna(50).astype(int)
        return out

    # ---------------------------------------------------------------- update
    def update(self, url: Optional[str] = None, meta_url: Optional[str] = None, force: bool = False) -> bool:
        """Fetch a newer dataset (see cache.download_data). Returns True if one was installed."""
        changed = download_data(url=url, meta_url=meta_url, force=force)
        if changed:
            self._load_data()
        return changed

    # ----------------------------------------------------------------- stats
    def get_stats(self) -> Dict[str, Any]:
        self._require()
        df = self.data
        return {
            "total_rows": int(len(df)),
            "total_categories": int(df["category"].nunique()),
            "categories": {k: int(v) for k, v in df["category"].value_counts().items()},
            "financial_entities": int(df["is_financial"].sum()),
            "financial_pct": round(float(df["is_financial"].mean()) * 100, 2),
            "version": (self.metadata or {}).get("version"),
            "sha256": (self.metadata or {}).get("sha256"),
        }

    def clear_cache(self) -> bool:
        return clear_cache()

    @property
    def version(self) -> str:
        return (self.metadata or {}).get("version", "unknown")

    @property
    def row_count(self) -> int:
        return len(self.data) if self._loaded else 0

    @property
    def categories(self) -> List[str]:
        if not self._loaded:
            return []
        return sorted(c for c in self.data["category"].dropna().unique().tolist())

    @property
    def last_updated(self) -> Optional[float]:
        return get_cache_info().get("modified")

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @staticmethod
    def _format_row(row) -> Dict[str, Any]:
        out: Dict[str, Any] = {k: row.get(k) for k in ("header", "entity_name", "category", "risk_category", "purpose")}
        for flag in FLAGS:
            out[flag] = bool(row.get(flag, False))
        return out
