"""
Data validation pipeline for BSNL DLT data.

Validates data quality and integrity before publishing.
"""

import logging
import json
import hashlib
from pathlib import Path
import pandas as pd
import re

logger = logging.getLogger(__name__)

# Load validation rules
RULES_PATH = Path(__file__).parent / "config" / "validation_rules.json"


def load_rules():
    """Load validation rules from config."""
    try:
        with open(RULES_PATH) as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load rules: {e}")
        return {}


def compute_hash(df: pd.DataFrame) -> str:
    """
    Compute SHA256 hash of dataset for integrity verification.
    """

    # Sort by header for consistency
    df_sorted = df.sort_values("header").reset_index(drop=True)

    # Convert to bytes
    data_bytes = pd.util.hash_pandas_object(df_sorted, index=True).values

    # Compute SHA256
    hasher = hashlib.sha256()
    hasher.update(data_bytes.tobytes())

    return hasher.hexdigest()[:16]  # Use first 16 chars


def validate(df: pd.DataFrame) -> tuple[bool, dict]:
    """
    Validate DataFrame before publishing.

    Args:
        df: Classified DataFrame to validate

    Returns:
        Tuple of (is_valid: bool, report: dict)
    """

    rules = load_rules()
    report = {
        "checks": {},
        "errors": [],
        "warnings": [],
        "stats": {
            "rows": len(df),
            "hash": compute_hash(df),
        }
    }

    # Check 1: Row count
    row_min = rules.get("row_count", {}).get("min", 500000)
    row_max = rules.get("row_count", {}).get("max", 800000)

    if not (row_min <= len(df) <= row_max):
        report["errors"].append(
            f"Row count {len(df)} outside range [{row_min}, {row_max}]"
        )
    else:
        report["checks"]["row_count"] = "✅ PASS"

    # Check 2: Required columns
    required_cols = rules.get("required_columns", [])
    missing_cols = [col for col in required_cols if col not in df.columns]

    if missing_cols:
        report["errors"].append(f"Missing columns: {missing_cols}")
    else:
        report["checks"]["columns"] = "✅ PASS"

    # Check 3: No nulls in critical columns
    critical_cols = rules.get("critical_columns", [])
    for col in critical_cols:
        if col in df.columns:
            null_count = df[col].isna().sum()
            if null_count > 0:
                report["errors"].append(f"Nulls found in {col}: {null_count}")
                report["checks"][f"{col}_nulls"] = f"❌ FAIL ({null_count})"
            else:
                report["checks"][f"{col}_nulls"] = "✅ PASS"

    # Check 4: No duplicates
    duplicate_count = df.duplicated(subset=["header"]).sum()
    if duplicate_count > 10:
        report["errors"].append(f"Too many duplicates: {duplicate_count}")
    else:
        report["checks"]["duplicates"] = f"✅ PASS ({duplicate_count})"

    # Check 5: Valid categories
    valid_categories = rules.get("checks", {}).get("category_validity", {}).get("valid_categories", [])
    invalid_categories = df[~df["category"].isin(valid_categories)]["category"].unique()

    if len(invalid_categories) > 0:
        report["warnings"].append(f"Invalid categories: {list(invalid_categories)}")
    else:
        report["checks"]["categories"] = "✅ PASS"

    # Check 6: Header format
    header_pattern = rules.get("checks", {}).get("header_format", {}).get("pattern", "")
    if header_pattern:
        invalid_headers = df[~df["header"].str.match(header_pattern, na=False)]["header"].unique()
        if len(invalid_headers) > 0:
            report["warnings"].append(f"Invalid header formats: {list(invalid_headers)[:5]}")
        else:
            report["checks"]["header_format"] = "✅ PASS"

    # Final verdict
    is_valid = len(report["errors"]) == 0

    logger.info("Validation Report:")
    logger.info(f"  Rows: {len(df)}")
    logger.info(f"  Hash: {report['stats']['hash']}")
    logger.info(f"  Status: {'✅ PASS' if is_valid else '❌ FAIL'}")

    if report["errors"]:
        for error in report["errors"]:
            logger.error(f"  ❌ {error}")

    if report["warnings"]:
        for warning in report["warnings"]:
            logger.warning(f"  ⚠️  {warning}")

    return is_valid, report
