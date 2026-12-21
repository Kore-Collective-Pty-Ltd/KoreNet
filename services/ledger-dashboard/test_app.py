from __future__ import annotations

import os

import pytest
import requests

os.environ.setdefault("AUTH_SESSION_SECRET", "ledger-dashboard-test-session-secret-0123456789")
os.environ.setdefault("KORENET_JWT_SECRET", "ledger-dashboard-test-jwt-secret-0123456789")

import app as ledger_dashboard


def board_payload(**overrides):
    payload = {
        "status": "READY",
        "executionMode": "SHADOW",
        "entryCount": 4,
        "accountCount": 2,
        "transactionCount": 3,
        "auditEntryCount": 5,
        "reconciliationCount": 1,
        "completedReconciliationCount": 1,
        "unmatchedEntryCount": 0,
        "latestEntryAt": "2026-08-05T20:00:00Z",
        "latestTransactionAt": None,
        "latestAuditAt": None,
        "latestReconciliationAt": None,
        "blockchainAnchoringStatus": "NOT_CONFIGURED",
        "verifiedExternalAnchorCount": 0,
        "movementExecuted": False,
        "generatedAtUtc": "2026-08-05T20:01:00Z",
    }
    payload.update(overrides)
    return payload


class Response:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self.payload


def test_load_board_sends_service_token_and_correlation_id(monkeypatch):
    captured = {}

    def get(url, headers, timeout):
        captured.update(url=url, headers=headers, timeout=timeout)
        return Response(board_payload())

    monkeypatch.setattr(ledger_dashboard.requests, "get", get)

    result = ledger_dashboard._load_board("board-test-correlation")

    assert result["executionMode"] == "SHADOW"
    assert captured["url"].endswith("/board")
    assert captured["headers"]["Authorization"].startswith("Bearer ")
    assert captured["headers"]["X-Correlation-ID"] == "board-test-correlation"


def test_board_rejects_forbidden_movement():
    with pytest.raises(ledger_dashboard.BoardUnavailable, match="forbidden value movement"):
        ledger_dashboard._validate_board(board_payload(movementExecuted=True))


def test_readiness_fails_closed_when_fabric_is_unavailable(monkeypatch):
    def get(*_args, **_kwargs):
        raise requests.ConnectionError("fabric unavailable")

    monkeypatch.setattr(ledger_dashboard.requests, "get", get)
    response = ledger_dashboard.app.test_client().get("/health/ready")

    assert response.status_code == 503
    assert response.json["status"] == "not_ready"
    assert response.json["correlationId"]


def test_health_is_process_health_and_explicitly_shadow():
    response = ledger_dashboard.app.test_client().get("/health/live")

    assert response.status_code == 200
    assert response.json["executionMode"] == "SHADOW"