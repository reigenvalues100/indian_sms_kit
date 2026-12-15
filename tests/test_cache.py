import hashlib
import json

import pytest

from indian_smskit import cache


@pytest.fixture(autouse=True)
def tmp_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("SMSKIT_CACHE_DIR", str(tmp_path))
    return tmp_path


def test_falls_back_to_bundled():
    assert cache.get_cache_info()["bundled"] is True


class FakeResp:
    def __init__(self, content=b"", js=None):
        self.content, self._js = content, js

    def json(self):
        return self._js

    def raise_for_status(self):
        pass

    def iter_content(self, n):
        yield self.content

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def _patch(monkeypatch, blob, meta):
    import requests

    monkeypatch.setattr(requests, "get", lambda url, **kw: FakeResp(blob) if url.endswith("data") else FakeResp(js=meta))


def test_download_verifies_checksum(monkeypatch, tmp_cache):
    blob = b"not really parquet"
    _patch(monkeypatch, blob, {"sha256": hashlib.sha256(blob).hexdigest(), "version": "x"})
    assert cache.download_data("http://h/data", "http://h/meta") is True
    assert (tmp_cache / "headers.parquet").read_bytes() == blob
    assert json.loads((tmp_cache / "metadata.json").read_text())["version"] == "x"
    # same checksum again -> already current
    assert cache.download_data("http://h/data", "http://h/meta") is False


def test_download_rejects_bad_checksum(monkeypatch, tmp_cache):
    _patch(monkeypatch, b"tampered", {"sha256": "0" * 64})
    with pytest.raises(ValueError):
        cache.download_data("http://h/data", "http://h/meta")
    assert not (tmp_cache / "headers.parquet").exists()


def test_clear_cache(tmp_cache):
    (tmp_cache / "headers.parquet").write_bytes(b"x")
    cache.clear_cache()
    assert cache.get_cache_info()["bundled"] is True
