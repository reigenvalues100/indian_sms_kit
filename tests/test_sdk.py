import pandas as pd
import pytest

from indian_smskit import CATEGORIES, SMSKit, parse_sender


class TestParseSender:
    def test_full_handset_form(self):
        p = parse_sender("VM-HDFCBK-S")
        assert (p["prefix"], p["header"], p["suffix"], p["message_type"]) == ("VM", "HDFCBK", "S", "service")

    def test_prefix_only(self):
        assert parse_sender("AX-ICICIB")["header"] == "ICICIB"

    def test_plain(self):
        assert parse_sender("HDFCBK")["header"] == "HDFCBK"

    def test_non_string(self):
        assert parse_sender(None)["header"] == ""
        assert parse_sender(123)["header"] == ""


class TestLookup:
    def test_exact(self, kit):
        r = kit.lookup("HDFCBK")
        assert r["entity_name"] == "HDFC BANK LIMITED" and r["match_type"] == "exact" and r["is_bank"]

    def test_handset_format(self, kit):
        r = kit.lookup("VM-HDFCBK-S")
        assert r["header"] == "HDFCBK" and r["operator_prefix"] == "VM" and r["message_type"] == "service"

    def test_case_insensitive_fallback(self, kit):
        r = kit.lookup("hdfcbk")
        assert r["header"] == "HDFCBK" and r["match_type"] == "case_insensitive"

    def test_case_sensitive_headers_prefer_exact(self, kit):
        assert kit.lookup("MyShop")["entity_name"] == "Some Shop"
        assert kit.lookup("myshop")["entity_name"] == "Other Shop"

    def test_not_found(self, kit):
        assert kit.lookup("NOPE12") == {}
        assert kit.lookup(None) == {}
        assert kit.lookup("") == {}

    def test_lookalike_does_not_match_by_default(self, kit):
        assert kit.lookup("HDFCBX") == {}

    def test_fuzzy_opt_in(self, kit):
        r = kit.lookup("HDFCBX", use_fuzzy=True, fuzzy_threshold=80)
        assert r["header"] == "HDFCBK" and r["match_type"] == "fuzzy" and r["match_score"] < 100


class TestSearch:
    def test_by_entity(self, kit):
        assert [r["header"] for r in kit.search(entity_name="airtel")] == ["AIRTEL"]

    def test_by_category(self, kit):
        assert {r["header"] for r in kit.search(category="bank")} == {"HDFCBK", "SBIINB"}

    def test_literal_not_regex(self, kit):
        assert kit.search(entity_name=".*") == []

    def test_limit_offset(self, kit):
        assert len(kit.search(limit=2)) == 2
        assert kit.search(limit=1, offset=1)[0]["header"] == "SBIINB"
        assert kit.count(category="Bank") == 2


class TestEnrich:
    def test_enrich(self, kit):
        df = pd.DataFrame({"sender": ["VM-HDFCBK-S", "ZZZZZZ", None, "AIRTEL"], "n": range(4)})
        out = kit.enrich(df, "sender")
        assert out["category"].tolist()[0] == "Bank" and out["category"].tolist()[3] == "Telecom"
        assert out["category"].isna().tolist() == [False, True, True, False]
        assert list(out["is_known_sender"]) == [True, False, False, True]
        assert out["is_bank"].tolist() == [True, False, False, False]
        assert "category" not in df.columns  # input not mutated

    def test_enrich_bad_column(self, kit):
        with pytest.raises(ValueError):
            kit.enrich(pd.DataFrame({"a": [1]}), "missing")

    def test_drop_original(self, kit):
        out = kit.enrich(pd.DataFrame({"s": ["HDFCBK"]}), "s", drop_original=True)
        assert "s" not in out.columns


class TestFeatures:
    def test_schema_stable(self, kit):
        f1 = kit.features(kit.enrich(pd.DataFrame({"s": ["HDFCBK"]}), "s"))
        f2 = kit.features(kit.enrich(pd.DataFrame({"s": ["AIRTEL", "NOPE12"]}), "s"))
        assert list(f1.columns) == list(f2.columns)
        assert all(f"cat_{c.lower()}" in f1.columns for c in CATEGORIES)
        assert f1["risk_score"].iloc[0] == 0 and f2["risk_score"].iloc[1] == 50
        assert f2["is_known_sender"].tolist() == [1, 0]


class TestMisc:
    def test_stats(self, kit):
        s = kit.get_stats()
        assert s["total_rows"] == 6 and s["categories"]["Bank"] == 2

    def test_properties(self, kit):
        assert kit.is_loaded and kit.row_count == 6 and "Bank" in kit.categories

    def test_update_requires_url(self, kit, monkeypatch):
        monkeypatch.delenv("SMSKIT_DATA_URL", raising=False)
        with pytest.raises(RuntimeError):
            kit.update()


class TestBundledData:
    def test_loaded(self, real_kit):
        assert real_kit.row_count > 700_000
        assert real_kit.version != "unknown"

    @pytest.mark.parametrize("sender,category", [
        ("HDFCBK", "Bank"), ("VM-SBIINB-S", "Bank"), ("ICICIB", "Bank"), ("PAYTMA", "Fintech"),
    ])
    def test_known_senders(self, real_kit, sender, category):
        assert real_kit.lookup(sender)["category"] == category

    def test_no_null_categories(self, real_kit):
        assert real_kit.data["category"].notna().all()
        assert set(real_kit.data["category"]) <= set(CATEGORIES)
