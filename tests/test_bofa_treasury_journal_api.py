"""Tests for BoFA treasury journal real implementation (fail-closed, no stubs)."""

from __future__ import annotations

import os
import secrets
from typing import Any, Dict, Optional
from unittest.mock import Mock

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

os.environ.setdefault("LICK_HMAC_KEY", secrets.token_hex(32))

PAYLOAD: Dict[str, Any] = {
    "journalId": "JNL-TEST-001",
    "journalType": "INTERNAL_BANK_JOURNAL_ENTRY",
    "sourceAccount": "4881349780280985",
    "destinationAccount": "138135116634",
    "amount": 100000.0,
    "currency": "USD",
    "purpose": "Legal Fees",
    "reference": "Kore Collective",
    "koreId": "KORE-TXN-TEST",
    "uetr": "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
    "settlement": "T+0",
    "ioltaDesignation": True,
}


class _FakeDispatcher:
    is_initialized = True

    def __init__(self) -> None:
        from korenet_infrastructure.banking_rails.bofa_connector import BofaConnector

        self._connectors = {"BOFAUS3NXXX": BofaConnector()}
        self._connectors["BOFAUS3NXXX"].connect({"client_id": "test"})


def _client(dispatcher: Optional[_FakeDispatcher] = None) -> TestClient:
    from korenet_infrastructure.api.bofa_treasury_journal_router import (
        router as bofa_router,
    )

    app = FastAPI()
    app.state.rail_dispatcher = dispatcher or _FakeDispatcher()
    app.include_router(bofa_router)
    return TestClient(app)


def test_journal_entry_rejects_missing_uetr():
    client = _client()
    bad = dict(PAYLOAD)
    bad["uetr"] = "not-a-uuid"
    resp = client.post("/api/v1/treasury/journal-entry", json=bad)
    assert resp.status_code == 400
    assert resp.json()["detail"]["mode"] == "api_failclosed"


def test_journal_entry_failclosed_without_live_bank_api():
    """W17 truth posture: with no BOFA_API_BASE configured the connector
    returns an honestly-labelled synthetic DISPATCHED/UNVERIFIED posting,
    and the service fails closed with 422 api_failclosed rather than
    reporting a bank-posted journal."""
    client = _client()
    resp = client.post("/api/v1/treasury/journal-entry", json=PAYLOAD)
    assert resp.status_code == 422, resp.text
    detail = resp.json()["detail"]
    assert detail["status"] == "DISPATCHED"
    assert detail["mode"] == "api_failclosed"
    assert detail["railStatus"] == "UNVERIFIED"
    assert "simulated" in detail["error"]
    assert detail["journalId"] == "JNL-TEST-001"
    assert detail["uetr"] == PAYLOAD["uetr"]


def test_bofa_connector_journal_entry_failclosed():
    client = _client()
    resp = client.post("/api/v1/bofa/journal-entry", json=PAYLOAD)
    assert resp.status_code == 422, resp.text
    detail = resp.json()["detail"]
    assert detail["status"] == "DISPATCHED"
    assert detail["mode"] == "api_failclosed"
    assert detail["railStatus"] == "UNVERIFIED"


def test_orchestrator_transfers_execute_failclosed():
    client = _client()
    resp = client.post("/api/v1/transfers/execute", json=PAYLOAD)
    assert resp.status_code == 422, resp.text
    detail = resp.json()["detail"]
    assert detail["status"] == "DISPATCHED"
    assert detail["mode"] == "api_failclosed"
    assert detail["railStatus"] == "UNVERIFIED"


def test_journal_log_records_entry():
    client = _client()
    resp = client.post("/api/treasury/journal/log", json=PAYLOAD)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["logStatus"] == "LOGGED"
    assert body["mode"] == "api_2xx"


@pytest.fixture
def journal_alias_client():
    from korenet_infrastructure.api.bofa_treasury_journal_router import _service, router

    service = Mock(spec=["execute_journal_entry"])
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[_service] = lambda: service
    return TestClient(app), service


@pytest.mark.parametrize(
    "path", ["/api/treasury/journal/entry", "/api/v1/treasury/journal-entry"]
)
def test_treasury_journal_entry_alias_posts(journal_alias_client, path):
    client, service = journal_alias_client
    expected = {"status": "PENDING", "postingReference": None}
    service.execute_journal_entry.return_value = expected
    response = client.post(path, json=PAYLOAD)
    assert response.status_code == 200, response.text
    assert response.json() == expected
    service.execute_journal_entry.assert_called_once_with(PAYLOAD)


@pytest.mark.parametrize(
    "path", ["/api/treasury/journal/entry", "/api/v1/treasury/journal-entry"]
)
def test_treasury_journal_entry_alias_preserves_rejection(journal_alias_client, path):
    client, service = journal_alias_client
    detail = {"mode": "api_failclosed", "reason": "missing bank evidence"}
    service.execute_journal_entry.side_effect = HTTPException(503, detail=detail)
    response = client.post(path, json=PAYLOAD)
    assert response.status_code == 503
    assert response.json() == {"detail": detail}
    service.execute_journal_entry.assert_called_once_with(PAYLOAD)
