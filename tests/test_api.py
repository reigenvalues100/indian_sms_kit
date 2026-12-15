import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.ratelimit import RateLimiter


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["dataset_loaded"] is True


def test_entity_found(client):
    r = client.get("/entity/VM-HDFCBK-S")
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["header"] == "HDFCBK" and d["category"] == "Bank" and d["is_bank"] is True


def test_entity_not_found_is_404_json(client):
    r = client.get("/entity/NOPE-NOPE-NOPE")
    assert r.status_code == 404 and r.json()["status"] == "error"


def test_entity_too_long(client):
    assert client.get("/entity/" + "A" * 200).status_code == 422


def test_lookalike_not_matched_without_fuzzy(client):
    assert client.get("/entity/HDFCBX").status_code == 404


def test_batch(client):
    r = client.post("/batch", json={"senders": ["HDFCBK", "ZZZ-NOTREAL-ZZ", "AD-SBIINB"]})
    body = r.json()
    assert r.status_code == 200 and body["count"] == 3
    assert [x["found"] for x in body["data"]][0] is True
    assert body["data"][1]["found"] is False and body["found"] >= 2


def test_batch_limits(client):
    assert client.post("/batch", json={"senders": []}).status_code == 422
    assert client.post("/batch", json={"senders": ["A"] * 101}).status_code == 422
    assert client.post("/batch", json={}).status_code == 422


def test_search(client):
    r = client.get("/search", params={"category": "Bank", "limit": 3})
    b = r.json()
    assert r.status_code == 200 and b["count"] == 3 and b["total"] > 1000
    r = client.get("/search", params={"entity": "hdfc bank"})
    assert r.json()["count"] >= 1


def test_search_validation(client):
    assert client.get("/search").status_code == 422
    assert client.get("/search", params={"category": "Nope"}).status_code == 422
    assert client.get("/search", params={"category": "Bank", "limit": 1000}).status_code == 422


def test_meta(client):
    assert "Bank" in client.get("/categories").json()["data"]
    assert client.get("/stats").json()["data"]["total_rows"] > 700_000
    assert client.get("/version").json()["data"]["dataset_version"]


def test_rate_limit_headers_and_429(client):
    app.state.limiter = RateLimiter(3)
    try:
        codes = [client.get("/version").status_code for _ in range(5)]
        assert codes == [200, 200, 200, 429, 429]
        r = client.get("/version")
        assert r.headers["retry-after"] and r.json()["error"]["code"] == 429
        assert client.get("/health").status_code == 200  # exempt
    finally:
        app.state.limiter = None


def test_sliding_window_expiry():
    rl = RateLimiter(2, window_seconds=10)
    assert rl.check("a", now=0)[0] and rl.check("a", now=1)[0]
    assert not rl.check("a", now=2)[0]
    assert rl.check("a", now=11)[0]
    assert rl.check("b", now=2)[0]
