"""Regression tests for the entity classifier (gold set of well-known entities)."""
import pandas as pd
import pytest

from backend.classify import classify, classify_entities

GOLD = [
    ("HDFC BANK LIMITED", "Bank"),
    ("State Bank of India", "Bank"),
    ("ICICI Bank Limited", "Bank"),
    ("AXIS BANK LTD", "Bank"),
    ("Kotak Mahindra Bank Limited", "Bank"),
    ("EDATHIRINJI SERVICE CO-OPERATIVE BANK LTD", "Bank"),
    ("Bajaj Finance Limited", "NBFC"),
    ("Muthoot Finance Limited", "NBFC"),
    ("NAVJIVIKA NIDHI LIMITED", "NBFC"),
    ("GOVIND NAGARI SAHAKARI PATSANSTHA MARYADIT", "NBFC"),
    ("One97 Communications Limited", "Fintech"),
    ("PHONEPE LIMITED", "Fintech"),
    ("Razorpay Software Private Limited", "Fintech"),
    ("SBI Life Insurance Company Ltd", "Insurance"),
    ("ICICI Lombard General Insurance Company Limited", "Insurance"),
    ("Life Insurance Corporation of India", "Insurance"),
    ("Bharti Airtel Limited", "Telecom"),
    ("Reliance Jio Infocomm Limited", "Telecom"),
    ("BSNL MAHARASHTRA", "Telecom"),
    ("Vodafone Idea Limited", "Telecom"),
    ("Indian Oil Corporation Limited", "Fuel"),
    ("BHARAT PETROLEUM CORPORATION LIMITED", "Fuel"),
    ("NTPC LIMITED", "Utility"),
    ("Tata Power Delhi Distribution Limited", "Utility"),
    ("National Informatics Centre Services Inc", "Government"),
    ("HYDERABAD CITY POLICE COMMISSIONERATE", "Government"),
    ("Flipkart Internet Private Limited", "Shopping"),
    ("Amazon Seller Services Pvt Ltd", "Shopping"),
    # No sector signal -> must stay Unknown rather than guess
    ("SHYAM AUTOCORPS", "Unknown"),
    ("RAJEEV GOEL", "Unknown"),
    ("Kamalnayan Jamnalal Bajaj Foundation", "Unknown"),  # 'Bajaj' alone is not Insurance
    ("SOFTTECHINDIA", "Unknown"),
    ("Digitech IT Solutions", "Unknown"),  # 'VI' substring bug of rules v1
    ("OPENPIXEL WEB SOLUTIONS PRIVATE LIMITED", "Unknown"),
    ("", "Unknown"),
]


@pytest.mark.parametrize("name,expected", GOLD)
def test_gold(name, expected):
    got = classify_entities(pd.Series([name]))["category"].iloc[0]
    assert got == expected, f"{name!r}: expected {expected}, got {got}"


def test_flags_consistent():
    df = classify(pd.DataFrame({"entity_name": ["HDFC BANK LIMITED", "Bharti Airtel Limited", "RAJEEV GOEL"]}))
    assert df.loc[0, "is_bank"] and df.loc[0, "is_financial"]
    assert df.loc[1, "is_telecom"] and not df.loc[1, "is_financial"]
    assert not df.loc[2, ["is_bank", "is_telecom", "is_financial"]].any()
    assert df["category"].notna().all()
