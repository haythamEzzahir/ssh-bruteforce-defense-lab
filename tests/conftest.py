import importlib

import pytest
from fastapi.testclient import TestClient

KEY = "test-key"

EMAIL_VARS = ("ALERT_EMAIL_FROM", "ALERT_EMAIL_TO", "ALERT_EMAIL_PASSWORD")


@pytest.fixture
def make_app(tmp_path, monkeypatch):
    """Load backend.main with a throwaway DB and the given env vars."""

    def _make(**env):
        monkeypatch.setenv("API_KEY", KEY)
        monkeypatch.setenv("EVENTS_DB", str(tmp_path / "events.db"))
        for var in EMAIL_VARS:
            monkeypatch.delenv(var, raising=False)
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        import backend.main as main

        main = importlib.reload(main)
        return TestClient(main.app), main

    return _make


@pytest.fixture
def client(make_app):
    return make_app()[0]


@pytest.fixture
def post(client):
    """POST one event with the right key; fails the test if it isn't accepted."""

    def _post(**event):
        res = client.post("/events", json=event, headers={"X-API-Key": KEY})
        assert res.status_code == 200, res.text
        return res

    return _post
