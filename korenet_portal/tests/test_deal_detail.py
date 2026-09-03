"""Tests for tenant portal deal drill-down, documents, audit trail, and M1 redeem."""

from __future__ import annotations

import json

import pytest

from app import bank_ops
from app import deal_detail
from app import portal_bank
from app.deals import deals_feed_payload, load_deals
from app.settlement_reconciliation import normalize_reconciliation
def _operator_signin(client, monkeypatch) -> None:
    monkeypatch.setenv("KORENET_PORTAL_KORENET_CLOUD_PASSWORD", "shared-pass")
    response = client.post(
        "/signin",
        data={
            "operator_email": "bryan@korenet.cloud",
            "operator_password": "shared-pass",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303




@pytest.fixture
def audit_dir(tmp_path, monkeypatch):
    path = tmp_path / "audit"
    monkeypatch.setenv("KORENET_PORTAL_AUDIT_DIR", str(path))
    deal_detail.AUDIT_DIR = path
    return path


def _sample_settlement() -> dict:
    return {
        "koreId": "TEST-DEAL-001",
        "reference": "TEST-DEAL-001",
        "uetr": "UETR-TEST-001",
        "amount": 1000.0,
        "currency": "USD",
        "beneficiary": "Test Beneficiary LLC",
        "bank": "Bank of America N.A.",
        "status": "SPENDABLE",
        "portalVisibility": "FULLY_VISIBLE",
        "confirmation_code": "CONF-001",
        "settlement_time": "2026-06-17T12:00:00Z",
    }


def test_lookup_settlement_by_kore_id():
    rows = load_deals("tenants.korenet.cloud", limit=1)
    if not rows:
        pytest.skip("visibility_settlements registry unavailable in test env")
    found = deal_detail.lookup_settlement(rows[0].deal_id, "tenants.korenet.cloud")
    assert found is not None
    assert found.get("koreId") == rows[0].deal_id or found.get("reference") == rows[0].deal_id


def test_normalize_reconciliation_defaults_to_settled_amount():
    settlement = _sample_settlement()
    recon = normalize_reconciliation(settlement)
    assert recon["available_m1"] == 1000.0
    assert recon["status"] == "FULL_BANK_CREDIT"


def test_audit_trail_persists_redemption_event(audit_dir):
    settlement = _sample_settlement()
    deal_detail.append_audit_event(
        settlement,
        event="M1_REDEMPTION_QUEUED",
        actor="test",
        detail="queued 100 M1",
        reference="RDM-TEST",
    )
    trail = deal_detail.build_audit_trail(settlement)
    events = [row["event"] for row in trail]
    assert "M1_REDEMPTION_QUEUED" in events


def test_submit_m1_redemption_rejects_over_available(monkeypatch):
    settlement = _sample_settlement()
    monkeypatch.setattr(deal_detail, "_api_roots", lambda: [])
    result = deal_detail.submit_m1_redemption(settlement, 5000.0, "acct-123")
    assert result["success"] is False
    assert "available M1" in result["error"]


def test_deals_feed_payload_shape():
    payload = deals_feed_payload("tenants.korenet.cloud", limit=2)
    assert payload["success"] is True
    assert "deals" in payload
    assert payload["feed"].endswith("/api/v1/tenants/deals/feed")


def test_deals_feed_route(app_client, monkeypatch):
    _operator_signin(app_client, monkeypatch)
    resp = app_client.get("/api/v1/tenants/deals/feed?limit=1")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["count"] >= 0


def test_deal_detail_page_includes_documents_and_audit(app_client, monkeypatch):
    _operator_signin(app_client, monkeypatch)
    rows = load_deals("tenants.korenet.cloud", limit=1)
    if not rows:
        pytest.skip("visibility_settlements registry unavailable in test env")
    deal_id = rows[0].deal_id
    resp = app_client.get(f"/deals/{deal_id}")
    assert resp.status_code == 200
    assert "Documents" in resp.text
    assert "Audit Trail" in resp.text
    assert "Redeem M1 for Asset" in resp.text


def test_redeem_m1_validation(app_client):
    resp = app_client.post(
        "/api/v1/deals/redeem-m1",
        json={"dealId": "missing-deal", "amount": 10, "toAccount": "acct"},
    )
    assert resp.status_code == 404


def test_por_pdf_endpoint(app_client, monkeypatch):
    _operator_signin(app_client, monkeypatch)
    resp = app_client.get("/api/v1/tenants/portal/proof-of-reserves/pdf")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/pdf")
    assert resp.content.startswith(b"%PDF")


def test_settlements_stream_ndjson(app_client, monkeypatch):
    _operator_signin(app_client, monkeypatch)
    resp = app_client.get("/api/v1/tenants/portal/settlements/stream?limit=2")
    assert resp.status_code == 200
    assert "application/x-ndjson" in resp.headers.get("content-type", "")
    lines = [line for line in resp.text.splitlines() if line.strip()]
    assert lines
    meta = json.loads(lines[0])
    assert meta["type"] == "stream-meta"


def test_bank_settlements_stream_alias(app_client, monkeypatch):
    _operator_signin(app_client, monkeypatch)
    resp = app_client.get("/api/v1/bank/settlements/stream?limit=1")
    assert resp.status_code == 200
    assert resp.text.strip()


def test_build_por_pdf_from_sample():
    pdf = portal_bank.build_por_pdf({"totalReservesUSD": 1000, "assets": []})
    assert pdf.startswith(b"%PDF")


def test_bank_ops_resend_credit_line_queued(audit_dir, monkeypatch):
    settlement = _sample_settlement()
    monkeypatch.setattr(bank_ops.deal_detail, "_api_roots", lambda: [])
    result = bank_ops.resend_credit_line(settlement)
    assert result["success"] is True
    assert result["action"] == "resend-credit-line"
    assert result["status"] == "QUEUED"
    trail = deal_detail.build_audit_trail(settlement)
    assert "CREDIT_LINE_RESEND_QUEUED" in [row["event"] for row in trail]


def test_bank_ops_recover_uetr_requires_uetr(monkeypatch):
    settlement = _sample_settlement()
    settlement["uetr"] = ""
    monkeypatch.setattr(bank_ops.deal_detail, "_api_roots", lambda: [])
    result = bank_ops.recover_uetr(settlement)
    assert result["success"] is False
    assert "UETR" in result["error"]


def test_bank_ops_recover_uetr_queued(audit_dir, monkeypatch):
    settlement = _sample_settlement()
    monkeypatch.setattr(bank_ops.deal_detail, "_api_roots", lambda: [])
    result = bank_ops.recover_uetr(settlement)
    assert result["success"] is True
    assert result["action"] == "recover-uetr"
    assert result["uetr"] == "UETR-TEST-001"


def test_deal_bank_op_route(app_client, monkeypatch):
    rows = load_deals("tenants.korenet.cloud", limit=1)
    if not rows:
        pytest.skip("visibility_settlements registry unavailable in test env")
    deal_id = rows[0].deal_id
    monkeypatch.setattr(bank_ops.deal_detail, "_api_roots", lambda: [])
    resp = app_client.post(
        f"/api/v1/tenants/portal/deals/{deal_id}/ops/resend-tokens"
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["action"] == "resend-tokens"


def test_integration_pack_includes_bank_ops_and_streams():
    pack = portal_bank.build_integration_pack("tenants.korenet.cloud")
    assert "settlementsStream" in pack["feeds"]
    assert "proofOfReservesPdf" in pack["feeds"]
    assert "bankSettlementsStream" in pack["feeds"]
    assert pack["bankOps"]["actions"]
