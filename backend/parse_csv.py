"""
CSV parser for BSNL DLT data.

Fallback parser for CSV exports from BSNL portal.
"""

import logging
from pathlib import Path
import pandas as pd

logger = logging.getLogger(__name__)


def parse_csv(csv_path: str) -> pd.DataFrame:
    """
    Parse BSNL DLT CSV file.

    Args:
        csv_path: Path to CSV file

    Returns:
        DataFrame with columns: s_no, header, entity_name, purpose
    """

    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    try:
        # Try UTF-8 first
        df = pd.read_csv(csv_path, encoding="utf-8")
    except UnicodeDecodeError:
        # Fallback to Latin-1
        logger.warning(f"UTF-8 encoding failed, trying Latin-1")
        df = pd.read_csv(csv_path, encoding="latin-1")

    # Normalize column names
    df.columns = df.columns.str.lower().str.strip()

    # Map common column variations
    column_mapping = {
        "s.no": "s_no",
        "s. no": "s_no",
        "s no": "s_no",
        "sno": "s_no",
        "sender id": "header",
        "senderid": "header",
        "entity": "entity_name",
        "entity name": "entity_name",
        "entity_name": "entity_name",
        "sms purpose": "purpose",
        "purpose": "purpose",
    }

    df = df.rename(columns=column_mapping)

    # Ensure required columns exist
    required_cols = ["s_no", "header", "entity_name", "purpose"]
    for col in required_cols:
        if col not in df.columns:
            logger.warning(f"Column '{col}' not found in CSV")
            df[col] = None

    logger.info(f"✅ Parsed CSV: {csv_path} ({len(df)} rows)")

    return df[required_cols]
