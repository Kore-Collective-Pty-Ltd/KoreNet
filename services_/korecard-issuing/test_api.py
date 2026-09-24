"""KoreCard Issuing — HTTP integration tests (FastAPI TestClient).

Proves the full production HTTP surface end-to-end: card lifecycle, PAN-once
issuance (never persisted), real-time authorization decisioning, propose-only
capture gating, and the dispute lifecycle.

Run:
    cd services/korecard-issuing
    PYTHONPATH="$PWD" pytest test_api.py -v
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402

client = TestClient(app)


def test_health_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/readyz").json()["executionMode"] == "propose-only"


def _issue_active_card() -> tuple[str, str]:
    r = client.post("/api/v1/cards", json={
        "cardholder": "Ada Lovelace", "currency": "USD", "bin": "453212", "kore_id": "KID-1"})
    assert r.status_code == 200, r.text
    card_id = r.json()["card"]["aggregateId"]

    iss = client.post(f"/api/v1/cards/{card_id}/issue", json={"issue_date": "2026-07-17"})
    assert iss.status_code == 200, iss.text
    body = iss.json()
    # PAN returned exactly once, is not echoed into the card snapshot, and is Luhn-valid.
    pan = body["pan"]
    assert pan and "pan" not in body["card"]
    assert body["card"]["panMasked"].endswith(pan[-4:])
    from pan import is_luhn_valid
    assert is_luhn_valid(pan)

    assert client.post(f"/api/v1/cards/{card_id}/activate").status_code == 200
    return card_id, pan


def test_card_pan_never_appears_in_get_or_audit():
    card_id, pan = _issue_active_card()
    snap = client.get(f"/api/v1/cards/{card_id}").json()
    assert pan not in str(snap)
    audit = client.get(f"/api/v1/cards/{card_id}/audit").json()
    assert pan not in str(audit)   # PCI: clear PAN is never persisted in the event stream


def test_authorize_approve_and_propose_capture_over_http():
    card_id, _ = _issue_active_card()
    client.post(f"/api/v1/cards/{card_id}/controls", json={
        "per_transaction_limit": {"amount": "1000.00", "currency": "USD"},
        "blocked_mccs": ["7995"]})

    auth = client.post(f"/api/v1/cards/{card_id}/authorize", json={
        "amount": {"amount": "100.00", "currency": "USD"}, "mcc": "5411", "country": "US",
        "channel": "pos", "available_balance": {"amount": "5000.00", "currency": "USD"}})
    assert auth.status_code == 200, auth.text
    ab = auth.json()
    assert ab["decision"]["approved"] is True
    assert ab["authorization"]["state"] == "approved"
    auth_id = ab["authorization"]["aggregateId"]

    cap = client.post(f"/api/v1/authorizations/{auth_id}/propose-capture")
    assert cap.status_code == 200, cap.text
    assert cap.json()["authorization"]["state"] == "capture_proposed"
    assert cap.json()["gatedExecution"]["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION:")


def test_monthly_and_daily_count_velocity_over_http():
    card_id, _ = _issue_active_card()
    client.post(f"/api/v1/cards/{card_id}/controls", json={
        "monthly_limit": {"amount": "10000.00", "currency": "USD"},
        "max_daily_count": 3})

    # crossing the monthly cap declines
    over_month = client.post(f"/api/v1/cards/{card_id}/authorize", json={
        "amount": {"amount": "1500.00", "currency": "USD"}, "mcc": "5411", "country": "US",
        "channel": "pos", "available_balance": {"amount": "50000.00", "currency": "USD"},
        "monthly_spent": {"amount": "9000.00", "currency": "USD"}})
    assert over_month.status_code == 200, over_month.text
    assert over_month.json()["decision"]["approved"] is False
    assert any(d["code"] == "OVER_MONTHLY_LIMIT"
               for d in over_month.json()["decision"]["declines"])

    # reaching the daily transaction-count cap declines
    over_count = client.post(f"/api/v1/cards/{card_id}/authorize", json={
        "amount": {"amount": "10.00", "currency": "USD"}, "mcc": "5411", "country": "US",
        "channel": "pos", "available_balance": {"amount": "50000.00", "currency": "USD"},
        "daily_count": 3})
    assert over_count.json()["decision"]["approved"] is False
    assert any(d["code"] == "OVER_DAILY_COUNT"
               for d in over_count.json()["decision"]["declines"])


def test_blocked_mcc_declines_and_cannot_capture_over_http():
    card_id, _ = _issue_active_card()
    client.post(f"/api/v1/cards/{card_id}/controls", json={"blocked_mccs": ["7995"]})
    auth = client.post(f"/api/v1/cards/{card_id}/authorize", json={
        "amount": {"amount": "100.00", "currency": "USD"}, "mcc": "7995", "country": "US",
        "channel": "pos", "available_balance": {"amount": "5000.00", "currency": "USD"}})
    body = auth.json()
    assert body["decision"]["approved"] is False
    assert any(d["code"] == "MCC_BLOCKED" for d in body["decision"]["declines"])
    auth_id = body["authorization"]["aggregateId"]
    # a declined authorization can never be captured
    assert client.post(f"/api/v1/authorizations/{auth_id}/propose-capture").status_code == 409


def test_frozen_card_declines_authorization():
    card_id, _ = _issue_active_card()
    client.post(f"/api/v1/cards/{card_id}/freeze", json={"reason": "lost"})
    auth = client.post(f"/api/v1/cards/{card_id}/authorize", json={
        "amount": {"amount": "10.00", "currency": "USD"}, "mcc": "5411", "country": "US",
        "channel": "pos", "available_balance": {"amount": "5000.00", "currency": "USD"}})
    body = auth.json()
    assert body["decision"]["approved"] is False
    assert any(d["code"] == "CARD_NOT_ACTIVE" for d in body["decision"]["declines"])


def test_dispute_lifecycle_over_http_is_propose_only():
    card_id, _ = _issue_active_card()
    auth = client.post(f"/api/v1/cards/{card_id}/authorize", json={
        "amount": {"amount": "250.00", "currency": "USD"}, "mcc": "5411", "country": "US",
        "channel": "pos", "available_balance": {"amount": "5000.00", "currency": "USD"}})
    auth_id = auth.json()["authorization"]["aggregateId"]

    d = client.post("/api/v1/disputes", json={
        "authorization_id": auth_id, "amount": {"amount": "250.00", "currency": "USD"},
        "reason_code": "10.4"})
    assert d.status_code == 200, d.text
    dispute_id = d.json()["dispute"]["aggregateId"]

    assert client.post(f"/api/v1/disputes/{dispute_id}/evidence",
                       json={"evidence": "cardholder affidavit + txn log"}).status_code == 200

    res = client.post(f"/api/v1/disputes/{dispute_id}/resolve", json={"outcome": "cardholder"})
    assert res.status_code == 200, res.text
    rb = res.json()
    assert rb["dispute"]["state"] == "resolved_cardholder"
    assert rb["gatedExecution"]["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION:")


def test_unknown_ids_return_404():
    assert client.get("/api/v1/cards/does-not-exist").status_code == 404
    assert client.get("/api/v1/authorizations/does-not-exist").status_code == 404
    assert client.get("/api/v1/disputes/does-not-exist").status_code == 404
