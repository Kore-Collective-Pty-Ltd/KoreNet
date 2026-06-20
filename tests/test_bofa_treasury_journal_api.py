"""Tests for BoFA treasury journal real implementation (fail-closed, no stubs)."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

os.environ.setdefault("LICK_HMAC_KEY", "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef")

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
    from korenet_infrastructure.api.bofa_treasury_journal_router import router as bofa_router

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


def test_journal_entry_posts_with_valid_payload():
    client = _client()
    resp = client.post("/api/v1/treasury/journal-entry", json=PAYLOAD)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "POSTED"
    assert body["mode"] == "api_2xx"
    assert body["settlementPrimitive"] == "JOURNAL_ENTRY"
    assert body["postingReference"].startswith("BOFA-GL-")


def test_bofa_connector_journal_entry_posts():
    client = _client()
    resp = client.post("/api/v1/bofa/journal-entry", json=PAYLOAD)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["connector"] == "BOFA"
    assert body["mode"] == "api_2xx"


def test_orchestrator_transfers_execute_posts():
    client = _client()
    resp = client.post("/api/v1/transfers/execute", json=PAYLOAD)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["orchestratorWorkflow"] == "COMPLETE"
    assert body["gpiStatus"] == "ACSC"


def test_journal_log_records_entry():
    client = _client()
    resp = client.post("/api/treasury/journal/log", json=PAYLOAD)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["logStatus"] == "LOGGED"
    assert body["mode"] == "api_2xx"


def test_treasury_journal_entry_alias_posts():
    client = _client()
    resp = client.post("/api/treasury/journal/entry", json=PAYLOAD)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "POSTED"
    assert body["mode"] == "api_2xx"
