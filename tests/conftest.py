import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from indian_smskit import SMSKit  # noqa: E402

ROWS = [
    ("HDFCBK", "HDFC BANK LIMITED", "Bank", True, "is_bank"),
    ("SBIINB", "STATE BANK OF INDIA", "Bank", True, "is_bank"),
    ("AIRTEL", "Bharti Airtel Limited", "Telecom", False, "is_telecom"),
    ("PAYTMB", "ONE97 COMMUNICATIONS LIMITED", "Fintech", True, "is_fintech"),
    ("MyShop", "Some Shop", "Unknown", False, None),
    ("myshop", "Other Shop", "Unknown", False, None),
]


@pytest.fixture(scope="session")
def small_df():
    recs = []
    for h, e, c, fin, flag in ROWS:
        r = {"header": h, "entity_name": e, "category": c, "is_financial": fin,
             "purpose": "Transactional/Service", "risk_category": "Low" if c != "Unknown" else "Medium"}
        if flag:
            r[flag] = True
        recs.append(r)
    return pd.DataFrame(recs)


@pytest.fixture()
def kit(small_df):
    return SMSKit(data=small_df)


@pytest.fixture(scope="session")
def real_kit():
    return SMSKit()  # bundled dataset
