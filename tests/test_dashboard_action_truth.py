"""Truthfulness contracts for dashboard POST actions."""

from __future__ import annotations

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from api.fastapi.settlements_dashboard_endpoints import router as settlements_router
from korenet_infrastructure.api import dashboard_live


class _AuditSink:
    def __init__(self) -> None:
        self.events = []

    def log(self, **kwargs):
        self.events.append(kwargs)


@pytest.fixture
def audit_sink(monkeypatch):
    sink = _AuditSink()
    monkeypatch.setattr(dashboard_live, "_audit_logger", lambda: sink)
    return sink


def test_settlement_retry_is_not_implemented_and_names_runbook(audit_sink):
    with pytest.raises(dashboard_live.LiveActionNotImplementedError) as raised:
        dashboard_live.live_action(
            "settlements-dashboard",
            "settlement/retry/{ref}",
            ref="SETT-TEST-001",
        )

    detail = raised.value.detail
    assert detail["success"] is False
    assert detail["status"] == "NOT_IMPLEMENTED"
    assert detail["action"] == "retry"
    assert detail["executed"] is False
    assert detail["fabricatedSuccess"] is False
    assert detail["runbook"] == "RB-SETTLEMENT-RETRY-001"
    assert "fabric.TreasuryTransfers" in detail["message"]
    assert "RB-SETTLEMENT-RETRY-001" in detail["message"]
    assert audit_sink.events[0]["outcome"] == "NOT_IMPLEMENTED"


def test_live_action_ok_translates_unimplemented_action_to_http_501(audit_sink):
    with pytest.raises(HTTPException) as raised:
        dashboard_live.live_action_ok(
            "SettlementsDashboard",
            "settlements-dashboard",
            "settlement/retry/{ref}",
            ref="SETT-TEST-001",
        )

    assert raised.value.status_code == 501
    detail = raised.value.detail
    assert detail["success"] is False
    assert detail["status"] == "NOT_IMPLEMENTED"
    assert detail["runbook"] == "RB-SETTLEMENT-RETRY-001"
    assert detail["service"] == "SettlementsDashboard"


def test_settlement_retry_endpoint_returns_501_without_success_flags():
    app = FastAPI()
    app.include_router(settlements_router)

    response = TestClient(app).post(
        "/api/settlements-dashboard/settlement/retry/SETT-TEST-001",
        json={},
    )

    assert response.status_code == 501
    detail = response.json()["detail"]
    assert detail["success"] is False
    assert detail["status"] == "NOT_IMPLEMENTED"
    assert detail["executed"] is False
    assert detail["runbook"] == "RB-SETTLEMENT-RETRY-001"
    assert "retried" not in detail
    assert "retryAccepted" not in detail


@pytest.mark.parametrize(
    ("domain", "route", "action"),
    [
        ("settlements-dashboard", "exception/{ref}/resolve", "resolve"),
        ("settlements-dashboard", "exception/{ref}/escalate", "escalate"),
        ("swift-dashboard", "message/retry/{msg_ref}", "retry"),
        ("swift-dashboard", "message/cancel/{msg_ref}", "cancel"),
        ("exchange-dashboard", "order/{order_id}/cancel", "cancel"),
    ],
)
def test_sibling_unbacked_actions_are_also_honest(audit_sink, domain, route, action):
    with pytest.raises(dashboard_live.LiveActionNotImplementedError) as raised:
        dashboard_live.live_action(domain, route)

    detail = raised.value.detail
    assert detail["success"] is False
    assert detail["status"] == "NOT_IMPLEMENTED"
    assert detail["action"] == action
    assert detail["executed"] is False
    assert detail["fabricatedSuccess"] is False
