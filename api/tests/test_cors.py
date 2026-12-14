import importlib

import pytest
from fastapi.testclient import TestClient

from tutor_api import main
from tutor_api.settings import cors_origins


@pytest.fixture
def make_client(monkeypatch):
    def make(value: str | None) -> TestClient:
        if value is None:
            monkeypatch.delenv("API_CORS_ORIGINS", raising=False)
        else:
            monkeypatch.setenv("API_CORS_ORIGINS", value)
        return TestClient(importlib.reload(main).app)

    yield make
    monkeypatch.delenv("API_CORS_ORIGINS", raising=False)
    importlib.reload(main)


def test_default_origin_allowed(make_client):
    r = make_client(None).get("/health", headers={"Origin": "http://localhost:3000"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_other_origin_not_allowed(make_client):
    r = make_client(None).get("/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in r.headers


def test_configured_origins(make_client):
    client = make_client("https://a.example, https://b.example")
    ok = client.get("/health", headers={"Origin": "https://b.example"})
    assert ok.headers["access-control-allow-origin"] == "https://b.example"
    default = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert "access-control-allow-origin" not in default.headers


def test_blank_uses_default_and_star_ignored(monkeypatch):
    monkeypatch.setenv("API_CORS_ORIGINS", "")
    assert cors_origins() == ["http://localhost:3000"]
    monkeypatch.setenv("API_CORS_ORIGINS", "*")
    assert cors_origins() == ["http://localhost:3000"]
