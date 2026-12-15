"""Helpers: sender-ID parsing and small utilities."""
from __future__ import annotations

import re
from typing import Any, Optional

# TRAI/DLT sender format as shown on handsets: <2-char operator/circle>-<HEADER>[-<S|T|P|G>]
_SENDER_RE = re.compile(r"^(?:(?P<prefix>[A-Za-z]{2})-)?(?P<header>[A-Za-z0-9&_]{3,12})(?:-(?P<suffix>[STPGstpg]))?$")
SUFFIX_MEANING = {"S": "service", "T": "transactional", "P": "promotional", "G": "government"}


def parse_sender(sender: Any) -> dict:
    """Split a handset sender ID like ``VM-HDFCBK-S`` into its parts.

    >>> parse_sender("VM-HDFCBK-S")
    {'input': 'VM-HDFCBK-S', 'prefix': 'VM', 'header': 'HDFCBK', 'suffix': 'S', 'message_type': 'service'}
    """
    if not isinstance(sender, str):
        return {"input": sender, "prefix": None, "header": "", "suffix": None, "message_type": None}
    s = sender.strip()
    m = _SENDER_RE.match(s)
    if not m:
        return {"input": sender, "prefix": None, "header": s, "suffix": None, "message_type": None}
    prefix, header, suffix = m.group("prefix"), m.group("header"), m.group("suffix")
    # "AB-CDE" with no suffix is ambiguous with a plain header containing a hyphen; handled by caller
    suffix = suffix.upper() if suffix else None
    return {
        "input": sender,
        "prefix": prefix.upper() if prefix else None,
        "header": header,
        "suffix": suffix,
        "message_type": SUFFIX_MEANING.get(suffix) if suffix else None,
    }


def normalize_header(header: Any) -> str:
    return header.strip().upper() if isinstance(header, str) else ""


def validate_dataframe(df: Any, column: str) -> bool:
    try:
        return df is not None and len(df) > 0 and column in df.columns
    except Exception:
        return False


def clean_text(text: Any) -> str:
    if not isinstance(text, str):
        return ""
    return re.sub(r"\s+", " ", text).strip()


def candidates(sender: Any) -> list[str]:
    """Header candidates to try, most specific first (full string, then parsed header)."""
    if not isinstance(sender, str):
        return []
    s = sender.strip()
    out = [s] if s else []
    p = parse_sender(s)["header"]
    if p and p not in out:
        out.append(p)
    return out
