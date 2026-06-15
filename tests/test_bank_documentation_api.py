"""Tests for bank documentation API routes and Omega777 generators."""

from __future__ import annotations

import base64
import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("KORENET_JWT_SECRET", "test-jwt-secret-for-bank-docs")
os.environ.setdefault("KORENET_SIGNING_KEY", "dev-signing-key-0123456789abcdef")
os.environ.setdefault("KORE_LICK_HMAC_KEY", "test-lick-key-for-bank-docs")
os.environ.setdefault("KORENET_ADMIN_PASSWORD", "admin")
os.environ.setdefault("KORENET_SOVEREIGN_OVERRIDE_ALLOWED", "1")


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


FNB_29_9M = {
    "bankBrand": "FNB",
    "transactionId": "LBT-20260601-29900000",
    "amount": 29900000.0,
    "currency": "ZAR",
    "beneficiaryName": "ENLOPROX (PTY) LTD",
    "beneficiaryAccount": "62791811998",
    "uetr": "0787cb5b-bd68-5964-a0cd-22959beeb41c",
    "koreId": "KORE-TXN-C017DBE2-E64C",
    "transactionReference": "OD5Z3XWTW4P",
    "sourceName": "KORE COLLECTIVE PTY LTD",
    "sourceAccount": "62792142095",
    "sourceSwift": "FIRNZAJJ",
    "purpose": "Fuel Investment",
}


def test_bank_documentation_health(client: TestClient):
    resp = client.get("/api/bank-documentation/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["status"] == "OPERATIONAL"
    assert body["sovereignMode"] == "ETERNAL_GODMODE"
    assert body["gfoCode"] == "777"


def test_payments_v1_health_no_auth(client: TestClient):
    """Health must be public for CI/CD and ingress probes (no router-level auth)."""
    resp = client.get("/api/payments/v1/health")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body.get("status") in ("OPERATIONAL", "healthy", "Healthy")


def test_bank_documentation_protected_routes_require_auth(client: TestClient):
    resp = client.post("/api/bank-documentation/pop", json=FNB_29_9M)
    assert resp.status_code == 401


def test_generate_pop_with_real_content(client: TestClient, auth_headers: dict[str, str]):
    resp = client.post("/api/bank-documentation/pop", json=FNB_29_9M, headers=auth_headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert body["documentType"] == "PROOF_OF_PAYMENT"
    assert "FIRST NATIONAL BANK" in body["content"]
    assert body["omega777"]["sovereignMode"] == "ETERNAL_GODMODE"
    assert body["omega777"]["seals"]["eternal"]
    pdf_artifacts = [a for a in body["artifacts"] if a["format"] == "PDF"]
    assert pdf_artifacts
    assert base64.b64decode(pdf_artifacts[0]["contentBase64"]).startswith(b"%PDF")


def test_omega777_eternal_package(client: TestClient, auth_headers: dict[str, str]):
    resp = client.post(
        "/api/bank-documentation/omega777/eternal-package",
        json=FNB_29_9M,
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["documentType"] == "OMEGA777_ETERNAL_PACKAGE"
    assert body["zipBase64"]
    assert len(body["documents"]) >= 5
    assert body["omega777"]["gfoCode"] == "777"


def test_gfo_execute(client: TestClient, auth_headers: dict[str, str]):
    resp = client.post("/api/bank-documentation/gfo/execute", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["executed"] is True
    assert body["gfoCode"] == "777"
    assert body["operations"] == 16


def test_bank_docs_internal_execute(client: TestClient):
    payload = {
        "operation": "deposit-slip",
        "parameters": {
            "bankBrand": "FNB",
            "transactionId": "LBT-TEST-001",
            "accountNumber": "62791811998",
            "amount": 1000.0,
            "currency": "ZAR",
            "uetr": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        },
    }
    resp = client.post("/api/bank-docs/execute", json=payload)
    assert resp.status_code == 200, resp.text
    assert resp.json()["documentType"] == "DEPOSIT_SLIP"


def test_sovereign_stack_health(client: TestClient):
    resp = client.get("/api/bank-documentation/sovereign-stack/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["crossIntegration"] == "COMPLETE"
    assert "omega777" in body["layers"]
    assert "supremeSatoshi" in body["layers"]


def test_orchestrate_and_validate(client: TestClient, auth_headers: dict[str, str]):
    resp = client.post(
        "/api/bank-documentation/orchestrate",
        json={
            **FNB_29_9M,
            "operations": ["pop", "deposit-slip"],
        },
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["operationsExecuted"] == 2
    assert body["sovereignStack"]

    pop_result = body["results"][0]["result"]
    validate_resp = client.post(
        "/api/bank-documentation/validate",
        json={
            "paymentId": pop_result["transactionId"],
            "uetr": pop_result["uetr"],
            "documentType": pop_result["documentType"],
            "lickSeal": pop_result["lickSeal"],
        },
        headers=auth_headers,
    )
    assert validate_resp.status_code == 200
    assert validate_resp.json()["valid"] is True


def test_monitor_stack(client: TestClient, auth_headers: dict[str, str]):
    resp = client.get(
        "/api/bank-documentation/monitor",
        params={"paymentId": "LBT-20260601-29900000"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["metrics"]["documentationPipeline"] == "OPERATIONAL"
    assert "OMEGA777" in body["layers"]
