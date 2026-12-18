import inspect

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api import omegafinal_read_router as mod

BODY = {"query": "no_such_query", "parameters": {}, "correlationId": "C1"}


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(mod.router)
    return TestClient(app)


def test_handler_is_sync_so_pyodbc_runs_in_threadpool():
    assert not inspect.iscoroutinefunction(mod.omegafinal_read)


def test_refuses_when_token_unconfigured(client, monkeypatch):
    monkeypatch.delenv("OMEGAFINAL_READ_TOKEN", raising=False)
    resp = client.post(
        "/internal/omegafinal/read",
        json=BODY,
        headers={"Authorization": "Bearer anything"},
    )
    assert resp.status_code == 503


@pytest.mark.parametrize("header", [None, "Bearer wrong", "Basic s3cret-token"])
def test_rejects_missing_or_wrong_token(client, monkeypatch, header):
    monkeypatch.setenv("OMEGAFINAL_READ_TOKEN", "s3cret-token")
    headers = {"Authorization": header} if header else {}
    resp = client.post("/internal/omegafinal/read", json=BODY, headers=headers)
    assert resp.status_code == 401


def test_accepts_valid_token(client, monkeypatch):
    monkeypatch.setenv("OMEGAFINAL_READ_TOKEN", "s3cret-token")
    resp = client.post(
        "/internal/omegafinal/read",
        json=BODY,
        headers={"Authorization": "Bearer s3cret-token"},
    )
    assert resp.status_code == 200
    assert resp.json()["error"] == "unknown_query:no_such_query"
