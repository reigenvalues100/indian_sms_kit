"""indian-smskit: map Indian SMS sender IDs (DLT headers) to entities and categories.

    import indian_smskit as smskit
    smskit.lookup("VM-HDFCBK-S")      # module-level helpers use a shared instance
    smskit.SMSKit().search(category="Bank")
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .__version__ import __author__, __license__, __version__
from .core import CATEGORIES, FLAGS, SMSKit
from .utils import parse_sender

_default: Optional[SMSKit] = None


def _kit() -> SMSKit:
    global _default
    if _default is None:
        _default = SMSKit()
    return _default


def lookup(sender: str, **kw) -> Dict[str, Any]:
    return _kit().lookup(sender, **kw)


def search(*a, **kw) -> List[Dict[str, Any]]:
    return _kit().search(*a, **kw)


def enrich(df, column: str, **kw):
    return _kit().enrich(df, column, **kw)


def features(df):
    return _kit().features(df)


def update(**kw) -> bool:
    return _kit().update(**kw)


__all__ = [
    "SMSKit", "lookup", "search", "enrich", "features", "update", "parse_sender",
    "CATEGORIES", "FLAGS", "__version__", "__author__", "__license__",
]
