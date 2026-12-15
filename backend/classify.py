"""
Classification engine for BSNL DLT data.

Rule-based and fully vectorised: one compiled regex per category, matched
with word boundaries, first match in `priority` order wins. Anything that
matches no rule stays "Unknown" -- we deliberately prefer missing a category
over assigning a wrong one (a wrong "Bank" label is worse than "Unknown" for
fraud and fintech use cases).
"""

import json
import logging
import re
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

RULES_PATH = Path(__file__).parent / "config" / "classification_rules.json"

FLAG_COLUMNS = [
    "is_bank", "is_nbfc", "is_fintech", "is_insurance", "is_government",
    "is_telecom", "is_utility", "is_fuel", "is_shopping",
]
CATEGORY_COLUMNS = ["category", "is_financial", *FLAG_COLUMNS]


def load_rules(path: Path = RULES_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _compile(patterns: list[str]) -> re.Pattern:
    body = "|".join(f"(?:{p})" for p in patterns)
    return re.compile(rf"(?<![A-Z0-9])(?:{body})(?![A-Z0-9])")


def classify_entities(entity_names: pd.Series, rules: dict | None = None) -> pd.DataFrame:
    """Classify a Series of entity names. Returns a DataFrame aligned to its index."""
    rules = rules or load_rules()
    names = entity_names.fillna("").astype(str).str.upper()
    names = names.str.replace(r"[^A-Z0-9&\-/ ]", " ", regex=True).str.replace(r"\s+", " ", regex=True).str.strip()

    category = pd.Series("Unknown", index=names.index, dtype="object")
    undecided = pd.Series(True, index=names.index)

    for cat in rules["priority"]:
        spec = rules["categories"][cat]
        hit = undecided & names.str.contains(_compile(spec["patterns"]), regex=True)
        guards = rules.get("false_positive_guards", {}).get(cat)
        if guards:
            hit &= ~names.str.contains(_compile(guards), regex=True)
        category[hit] = cat
        undecided &= ~hit

    out = pd.DataFrame({"category": category})
    out["is_financial"] = category.map(
        lambda c: bool(rules["categories"][c]["is_financial"]) if c in rules["categories"] else False
    )
    for flag in FLAG_COLUMNS:
        out[flag] = False
    for cat, spec in rules["categories"].items():
        for flag in spec["flags"]:
            out.loc[category == cat, flag] = True
    out["risk_category"] = "Medium"
    out.loc[out["category"].isin(["Bank", "Government", "Insurance", "Telecom", "Utility", "Fuel"]), "risk_category"] = "Low"
    return out


def classify(df: pd.DataFrame) -> pd.DataFrame:
    """Add category, flag and risk columns to a DataFrame with an `entity_name` column."""
    rules = load_rules()
    df = df.drop(columns=[c for c in [*CATEGORY_COLUMNS, "risk_category"] if c in df.columns]).copy()
    result = df.join(classify_entities(df["entity_name"], rules))
    logger.info("Classification complete: %s", result["category"].value_counts().to_dict())
    return result
