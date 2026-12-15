"""
Data normalization for BSNL DLT data.

Cleans entity names, handles special characters, resolves duplicates.
"""

import logging
import re
import json
from pathlib import Path
import pandas as pd
import unicodedata

logger = logging.getLogger(__name__)

# Load alias mappings
ALIAS_PATH = Path(__file__).parent / "config" / "classification_rules.json"


def load_aliases():
    """Load entity alias mappings from config."""
    try:
        with open(ALIAS_PATH) as f:
            config = json.load(f)
            return config.get("entity_aliases", {})
    except Exception as e:
        logger.warning(f"Failed to load aliases: {e}")
        return {}


def clean_text(text):
    """
    Clean and normalize text.

    - Remove special Unicode characters (™, ®, etc.)
    - Normalize Unicode
    - Strip whitespace
    - Consistent casing
    """

    if not text or not isinstance(text, str):
        return text

    # Remove special Unicode chars
    text = text.replace("™", "").replace("®", "")

    # Normalize Unicode (NFD decomposition then NFKD)
    text = unicodedata.normalize("NFKD", text)

    # Strip whitespace
    text = " ".join(text.split())

    # Title case for entity names
    # text = text.title()

    return text


def resolve_aliases(entity_name):
    """
    Resolve entity name to canonical form using alias map.
    """

    if not entity_name or (isinstance(entity_name, float) and pd.isna(entity_name)):
        return entity_name

    if not isinstance(entity_name, str):
        return str(entity_name) if entity_name else None

    aliases = load_aliases()

    # Check exact match first
    key = entity_name.upper().strip()
    if key in aliases:
        return aliases[key]

    # Fuzzy matching with RapidFuzz
    try:
        from rapidfuzz import fuzz

        best_match = None
        best_score = 0

        for alias_key, canonical in aliases.items():
            score = fuzz.ratio(key, alias_key)
            if score > best_score and score >= 90:
                best_score = score
                best_match = canonical

        if best_match:
            logger.debug(f"Fuzzy matched '{entity_name}' → '{best_match}' ({best_score}%)")
            return best_match

    except ImportError:
        pass

    return entity_name


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize data quality.

    - Clean text
    - Resolve aliases
    - Handle duplicates
    - Remove nulls in critical columns

    Args:
        df: Raw DataFrame from parser

    Returns:
        Normalized DataFrame
    """

    df = df.copy()

    # Standardize column names
    df.columns = df.columns.str.lower().str.strip()

    # Clean text columns
    text_cols = ["header", "entity_name", "purpose"]
    for col in text_cols:
        if col in df.columns:
            df[col] = df[col].apply(clean_text)

    # Resolve entity name aliases
    logger.info("Resolving entity name aliases...")
    df["entity_name"] = df["entity_name"].apply(resolve_aliases)

    # Remove duplicates (keep first occurrence)
    initial_count = len(df)
    df = df.drop_duplicates(subset=["header"], keep="first")
    removed = initial_count - len(df)

    if removed > 0:
        logger.info(f"Removed {removed} duplicate headers")

    # Remove rows with missing critical data
    before = len(df)
    df = df.dropna(subset=["header", "entity_name"])
    after = len(df)

    if before > after:
        logger.info(f"Removed {before - after} rows with missing critical data")

    logger.info(f"✅ Normalized data: {len(df)} rows")

    return df
