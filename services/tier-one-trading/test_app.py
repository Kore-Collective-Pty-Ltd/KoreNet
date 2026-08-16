from __future__ import annotations

import os

os.environ.setdefault("SERVICE_BUS_NAMESPACE_FQDN", "example.servicebus.windows.net")
os.environ.setdefault("TEAMS_WEBHOOK_URL", "https://example.invalid/teams")

from app import create_app
from operational_fanout import FanoutError


def _record_fanout(monkeypatch):
    incidents = []
    decisions = []
    monkeypatch.setattr("app.route_incident", lambda **kwargs: incidents.append(kwargs))
    monkeypatch.setattr(
        "app.publish_decision", lambda **kwargs: decisions.append(kwargs)
    )
    return incidents, decisions


def test_root_renders_all_canonical_panels():
    client = create_app(register_security=False).test_client()
    response = client.get("/")

    assert response.status_code == 200
    for label in (
        b"Markets",
        b"Orders",
        b"Positions",
        b"Risk",
        b"Custody",
        b"Tokenization",
        b"Mint proposals",
        b"Settlement",
        b"Audit",
    ):
        assert label in response.data


def test_health_declares_no_financial_execution():
    client = create_app(register_security=False).test_client()
    body = client.get("/health").get_json()

    assert body["financialExecution"] is False
    assert body["autonomousMint"] is False


def test_identity_separates_tier_one_from_koretradex():
    client = create_app(register_security=False).test_client()
    body = client.get("/identityz").get_json()

    assert body == {
        "product": "tier-one-trading",
        "label": "Tier One Trading Platform",
        "host": "trading.korenet.cloud",
        "koreTradeXHost": "koretradex.korenet.cloud",
        "financialExecution": False,
    }


def test_unknown_panel_is_rejected(monkeypatch):
    incidents, _ = _record_fanout(monkeypatch)
    client = create_app(register_security=False).test_client()
    response = client.get("/api/panels/not-real")

    assert response.status_code == 404
    assert response.get_json()["error"] == "UNKNOWN_PANEL"
    assert incidents[0]["category"] == "compliance"


def test_empty_proposal_is_rejected_before_upstream_call(monkeypatch):
    incidents, _ = _record_fanout(monkeypatch)
    client = create_app(register_security=False).test_client()
    response = client.post("/api/proposals/asset-mint", json={})

    assert response.status_code == 400
    assert response.get_json()["error"] == "PAYLOAD_REQUIRED"
    assert incidents[0]["event_type"] == "tier_one.proposal.rejected"


def test_negative_proposal_amount_is_rejected_before_upstream_call(monkeypatch):
    _record_fanout(monkeypatch)
    client = create_app(register_security=False).test_client()
    response = client.post(
        "/api/proposals/asset-mint",
        json={"asset": "KUSD", "amount": "-1.00", "purpose": "test"},
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "PROPOSAL_AMOUNT_INVALID"


def test_overprecision_proposal_amount_is_rejected_before_upstream_call(monkeypatch):
    _record_fanout(monkeypatch)
    client = create_app(register_security=False).test_client()
    response = client.post(
        "/api/proposals/asset-mint",
        json={"asset": "KUSD", "amount": "1.000000001", "purpose": "test"},
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "PROPOSAL_AMOUNT_INVALID"


def test_incident_delivery_failure_fails_closed(monkeypatch):
    monkeypatch.setattr(
        "app.route_incident",
        lambda **_kwargs: (_ for _ in ()).throw(FanoutError("fanout down")),
    )
    client = create_app(register_security=False).test_client()

    response = client.post("/api/proposals/asset-mint", json={})

    assert response.status_code == 503
    assert response.get_json()["error"] == "INCIDENT_ROUTING_FAILED"
