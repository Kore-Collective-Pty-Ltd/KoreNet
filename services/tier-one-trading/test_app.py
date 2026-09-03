from __future__ import annotations

from datetime import timedelta

from app import create_app


def test_root_renders_all_canonical_panels():
    client = create_app(register_security=False).test_client()
    response = client.get("/")

    assert response.status_code == 200
    for label in (
        b"Markets",
        b"Signals",
        b"Trunks",
        b"Lights",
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


def test_panel_contracts_include_operational_signal_surfaces():
    client = create_app(register_security=False).test_client()
    body = client.get("/api/panels").get_json()

    assert [panel["key"] for panel in body["panels"]] == [
        "markets",
        "signals",
        "trunks",
        "lights",
        "orders",
        "positions",
        "risk",
        "custody",
        "tokenization",
        "mint-proposals",
        "settlement",
        "audit",
    ]


def test_health_declares_no_financial_execution():
    client = create_app(register_security=False).test_client()
    body = client.get("/health").get_json()

    assert body["financialExecution"] is False
    assert body["autonomousMint"] is False


def test_m365_session_uses_bounded_sliding_lifetime(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_LIFETIME_HOURS", "8")
    app = create_app(register_security=False)

    assert app.config["PERMANENT_SESSION_LIFETIME"] == timedelta(hours=8)
    assert app.config["SESSION_REFRESH_EACH_REQUEST"] is True


def test_invalid_m365_session_lifetime_falls_back_to_eight_hours(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_LIFETIME_HOURS", "invalid")

    assert create_app(register_security=False).config[
        "PERMANENT_SESSION_LIFETIME"
    ] == timedelta(hours=8)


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


def test_unknown_panel_is_rejected():
    client = create_app(register_security=False).test_client()
    response = client.get("/api/panels/not-real")

    assert response.status_code == 404
    assert response.get_json()["error"] == "UNKNOWN_PANEL"


def test_empty_proposal_is_rejected_before_upstream_call():
    client = create_app(register_security=False).test_client()
    response = client.post("/api/proposals/asset-mint", json={})

    assert response.status_code == 400
    assert response.get_json()["error"] == "PAYLOAD_REQUIRED"


def test_negative_proposal_amount_is_rejected_before_upstream_call():
    client = create_app(register_security=False).test_client()
    response = client.post(
        "/api/proposals/asset-mint",
        json={"asset": "KUSD", "amount": "-1.00", "purpose": "test"},
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "PROPOSAL_AMOUNT_INVALID"


def test_overprecision_proposal_amount_is_rejected_before_upstream_call():
    client = create_app(register_security=False).test_client()
    response = client.post(
        "/api/proposals/asset-mint",
        json={"asset": "KUSD", "amount": "1.000000001", "purpose": "test"},
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "PROPOSAL_AMOUNT_INVALID"
