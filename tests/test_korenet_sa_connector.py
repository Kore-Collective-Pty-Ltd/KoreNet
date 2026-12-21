"""Focused tests for the KoreNetSAConnector (sender BIC KORENETZAXXX).

KORENETZAXXX is KoreNet's own synthetic sender BIC. The connector must
resolve SA domestic rails to the KoreNet API surfaces, carry beneficiary
account detail on RTC, reject non-SA rails, and fail closed when no service
JWT/bearer credential is available.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.banking_rails.base import (
    BankingRailType,
    PaymentRequest,
)
from korenet_infrastructure.banking_rails.korenet_sa_connector import (
    KORENET_SA_BIC,
    KoreNetSAConnector,
)
from korenet_infrastructure.banking_rails.rail_dispatcher import SA_BANK_REGISTRY


def _request(rail: BankingRailType, amount: float = 1000.0) -> PaymentRequest:
    req = PaymentRequest(
        kore_id="KORE-TXN-TEST",
        uetr="b2a693fc-b82e-4c1a-9f10-000000000001",
        amount=amount,
        currency="ZAR",
        sender_bic=KORENET_SA_BIC,
        sender_account="KORE-NOSTRO-ZA",
        sender_name="KoreNet Settlement Hub",
        beneficiary_bic="SBZAZAJJ",
        beneficiary_account="12345678",
        beneficiary_branch="051001",
        beneficiary_name="Standard Bank Beneficiary",
        payment_reference="TEST-REF",
    )
    req.rail_type = rail
    return req


def test_registry_contains_korenetza_xxx():
    entry = SA_BANK_REGISTRY[KORENET_SA_BIC]
    assert entry["connector"] == "KoreNetSAConnector"
    # No agent_node_slug: KoreNet has no bank agent node; agent-node
    # transport for this BIC must fail closed rather than invent one.
    assert "agent_node_slug" not in entry


def test_connect_fails_closed_without_bearer(monkeypatch):
    for env in (
        "KORENET_API_BEARER_TOKEN",
        "KORENET_BEARER_TOKEN",
        "SUPERADMIN_JWT_TOKEN",
        "JWT_BEARER",
        "PNR_BEARER_TOKEN",
        "KORENET_JWT_SECRET",
        "JWT__SecretKey",
        "JwtValidation__SecretKey",
        "JWT_SECRET",
    ):
        monkeypatch.delenv(env, raising=False)
    conn = KoreNetSAConnector()
    with pytest.raises(ConnectionError):
        conn.connect({})
    assert not conn.connected
    assert conn.connectivity_status == "DISCONNECTED"


def test_connect_with_explicit_bearer():
    conn = KoreNetSAConnector()
    assert conn.connect({"bearer_token": "test-token"}) is True
    assert conn.connected
    assert conn.connectivity_status == "CONNECTED"
    assert conn._api_base_url.endswith("/api/v1")


def test_connect_mints_service_jwt(monkeypatch):
    monkeypatch.setenv("KORENET_JWT_SECRET", "test-jwt-secret")
    conn = KoreNetSAConnector()
    assert conn.connect({}) is True
    token = conn._oauth_token
    assert token.count(".") == 2  # JWT structure


def test_rtc_submit_target_carries_beneficiary_account():
    conn = KoreNetSAConnector()
    conn.connect({"bearer_token": "t"})
    req = _request(BankingRailType.RTC)
    url, payload = conn._submit_target(
        BankingRailType.RTC,
        req,
        {"FIToFICstmrCdtTrf": {"GrpHdr": {"MsgId": "PACS008-MSG-1"}}},
    )
    assert url.endswith("/rtc/submit")
    assert payload["rail"] == "RTC"
    assert payload["senderBic"] == KORENET_SA_BIC
    assert payload["beneficiary"]["accountNumber"] == "12345678"
    assert payload["beneficiary"]["swiftBic"] == "SBZAZAJJ"
    assert payload["pacs008Id"] == "PACS008-MSG-1"


def test_samos_submit_target_uses_payments_initiate():
    conn = KoreNetSAConnector()
    conn.connect({"bearer_token": "t"})
    req = _request(BankingRailType.SAMOS_RTGS, amount=6_000_000)
    url, payload = conn._submit_target(BankingRailType.SAMOS_RTGS, req, {"p": 1})
    assert url.endswith("/payments/initiate")
    assert payload["rail"] == "SAMOS_RTGS"
    assert payload["pacs008"] == {"p": 1}
    assert payload["sender_bic"] == KORENET_SA_BIC


def test_non_sa_rail_rejected():
    conn = KoreNetSAConnector()
    conn.connect({"bearer_token": "t"})
    req = _request(BankingRailType.SWIFT_PACS008)
    with pytest.raises(ValueError):
        conn._submit_target(BankingRailType.SWIFT_PACS008, req, {})


def test_rtc_over_5m_rejected():
    conn = KoreNetSAConnector()
    conn.connect({"bearer_token": "t"})
    req = _request(BankingRailType.RTC, amount=5_000_000)
    with pytest.raises(ValueError):
        conn._submit_target(BankingRailType.RTC, req, {})


def test_extract_submission_ids_reads_nested_data():
    conn = KoreNetSAConnector()
    conn.connect({"bearer_token": "t"})
    ids = conn._extract_submission_ids(
        {
            "success": True,
            "payment_id": "RTC-202612130000000000",
            "data": {
                "railReference": "RTC-REF-1",
                "submissionId": "PASA-ND-1",
                "acknowledgmentId": "ACK-1",
            },
        },
        "LOCAL-ID",
        "",
        "",
        "",
    )
    assert ids == ("RTC-202612130000000000", "RTC-REF-1", "", "ACK-1")
