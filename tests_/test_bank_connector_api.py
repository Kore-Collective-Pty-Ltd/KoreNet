"""Tests for bank connector and legacy compat routes."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("KORENET_JWT_SECRET", "test-jwt-secret-for-bank-docs")
os.environ.setdefault("KORENET_SIGNING_KEY", "dev-signing-key-0123456789abcdef")
os.environ.setdefault("KORE_LICK_HMAC_KEY", "test-lick-key-for-bank-docs")
os.environ.setdefault("KORENET_ADMIN_PASSWORD", "admin")
os.environ.setdefault("KORENET_SOVEREIGN_OVERRIDE_ALLOWED", "1")

INSTRUCTION_ID = "INSTR-FNB-FNB-20260601-299M"


@pytest.fixture(scope="module")
def client():
    from korenet_infrastructure.api.app import app

    return TestClient(app)


@pytest.fixture(scope="module")
def auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": os.environ["KORENET_ADMIN_PASSWORD"]},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_bank_connector_health(client: TestClient):
    resp = client.get("/api/bankconnector/health")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert body["service"] == "bankconnector"


def test_bank_connector_get_mt103_by_instruction(client: TestClient):
    resp = client.get(f"/api/bankconnector/swift/v1/messages/{INSTRUCTION_ID}/mt103-confirmation")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert body["documentType"] == "MT103_CONFIRMATION"
    assert body["amount"] == 29_900_000.0


def test_swift_compat_get_pop_path(client: TestClient):
    resp = client.get(f"/api/swift/v1/messages/{INSTRUCTION_ID}/mt103-confirmation")
    assert resp.status_code == 200, resp.text
    assert "FIRST NATIONAL BANK" in resp.json()["content"]


def test_payments_v1_get_deposit(client: TestClient):
    resp = client.get(f"/api/bankconnector/payments/v1/{INSTRUCTION_ID}/deposit-slip")
    assert resp.status_code == 200, resp.text
    assert resp.json()["documentType"] == "DEPOSIT_SLIP"


def test_bank_connector_get_wire_by_instruction(client: TestClient):
    resp = client.get(f"/api/bankconnector/payments/v1/{INSTRUCTION_ID}/wire-confirmation")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert body["documentType"] == "WIRE_CONFIRMATION"
    assert body["amount"] == 29_900_000.0


def test_bank_documentation_readiness(client: TestClient):
    resp = client.get("/api/bank-documentation/readiness")
    assert resp.status_code == 200, resp.text
    assert resp.json().get("ready") is True


def test_legacy_bank_doc_aliases(client: TestClient, auth_headers: dict[str, str]):
    resp = client.post("/api/bank-documentation/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "OPERATIONAL"

    resp = client.get("/api/bank-documentation/sovereign-stack-health")
    assert resp.status_code == 200

    resp = client.post(
        "/api/bank-documentation/validate-pop",
        json={
            "paymentId": "LBT-20260601-29900000",
            "uetr": "4a7e91c3-8b2d-4f16-9a05-3c8e91b4d67f",
            "documentType": "PROOF_OF_PAYMENT",
        },
        headers=auth_headers,
    )
    assert resp.status_code == 200


def test_connector_post_raw_document(client: TestClient, auth_headers: dict[str, str]):
    resp = client.post(
        "/api/bankconnector/FNB/documents/ProofOfPayment/raw",
        json={
            "transactionId": "LBT-20260601-29900000",
            "amount": 29_900_000.0,
            "currency": "ZAR",
            "beneficiaryName": "ENLOPROX (PTY) LTD",
            "beneficiaryAccount": "62791811998",
            "uetr": "4a7e91c3-8b2d-4f16-9a05-3c8e91b4d67f",
        },
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["documentType"] == "PROOF_OF_PAYMENT"
