import requests
from gamefeel.collect import collect  # match the import style in your smoke test


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self.body = body
        self.url = "http://fake"

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(f"{self.status_code}")


def test_retry_after_429(tmp_path, monkeypatch):
    calls = []
    responses = [
        FakeResponse(429, {}),
        FakeResponse(200, {"123": {"success": True, "data": {}}}),
    ]

    def fake_get(url, timeout=None):
        calls.append(url)
        return responses.pop(0)

    monkeypatch.setattr(collect.requests, "get", fake_get)
    monkeypatch.setattr(collect.time, "sleep", lambda s: None)

    label, record = collect.fetch_one(123, tmp_path, "http://fake", lambda body, gid: True)

    assert label == "fetched"
    assert len(calls) == 2
    assert (tmp_path / "123.json").exists()