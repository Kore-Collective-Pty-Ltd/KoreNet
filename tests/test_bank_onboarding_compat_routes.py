"""Tests for bank onboarding compatibility routes."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api.bank_onboarding_compat_router import (
    admin_router,
    bank_registration_router,
    intake_router,
    onboard_router,
    open_banking_router,
    vault_pairing_router,
)
from korenet_infrastructure.api.sovereign_stack_router import sovereign_stack_router


def _client() -> TestClient:
    app = FastAPI()
    for router in (
        onboard_router,
        intake_router,
        open_banking_router,
        vault_pairing_router,
        admin_router,
        bank_registration_router,
        sovereign_stack_router,
    ):
        app.include_router(router)
    return TestClient(app)


def test_onboarding_initiate_and_orchestration_flow() -> None:
    client = _client()
    headers = {"X-KoreNet-Sovereign-Override": "1"}

    submit = client.post(
        "/api/onboard",
        headers=headers,
        json={
            "applicationId": "BANK-ONBOARD-BOFAUS3N-TRIPLE-SEVEN",
            "institutionName": "Triple Seven Capital LLC",
            "swiftBic": "BOFAUS3N",
            "accountNumber": "325219189099",
            "routingNumber": "026009593",
        },
    )
    assert submit.status_code == 200
    assert submit.json()["success"] is True

    intake = client.post(
        "/api/intake/banks/apply",
        headers=headers,
        json={
            "entityName": "Triple Seven Capital LLC",
            "applicationData": {
                "applicationId": "BANK-ONBOARD-BOFAUS3N-TRIPLE-SEVEN",
                "swiftBic": "BOFAUS3N",
                "accountNumber": "325219189099",
            },
        },
    )
    assert intake.status_code == 200

    init = client.post(
        "/api/onboard/enhanced/orchestration/initiate",
        headers=headers,
        json={
            "applicationId": "BANK-ONBOARD-BOFAUS3N-TRIPLE-SEVEN",
            "triggeredBy": "test",
        },
    )
    assert init.status_code == 200
    wf = init.json()["workflowId"]

    step = client.post(
        "/api/onboard/enhanced/orchestration/execute-step",
        headers=headers,
        json={
            "applicationId": "BANK-ONBOARD-BOFAUS3N-TRIPLE-SEVEN",
            "workflowId": wf,
            "stepName": "rails_sync",
        },
    )
    assert step.status_code == 200
    assert step.json()["status"] == "completed"


def test_open_banking_sync_and_institution_list() -> None:
    client = _client()
    headers = {"X-KoreNet-Sovereign-Override": "1"}

    sync = client.post(
        "/api/open-banking/sync/accounts",
        headers=headers,
        json={
            "bankSwift": "BOFAUS3N",
            "accountNumber": "325219189099",
            "entityName": "Triple Seven Capital LLC",
        },
    )
    assert sync.status_code == 200
    assert sync.json()["status"] == "success"

    listed = client.get(
        "/api/v1/open-banking/institution/BOFAUS3N/accounts", headers=headers
    )
    assert listed.status_code == 200
    assert listed.json()["count"] >= 1


def test_treasury_link_and_vault_pairing() -> None:
    client = _client()
    headers = {"X-KoreNet-Sovereign-Override": "1"}

    link = client.post(
        "/api/v1/admin/treasury/link-account",
        headers=headers,
        json={
            "accountId": "SOV-BOFAUS3N-325219189099",
            "accountNumber": "325219189099",
            "swiftCode": "BOFAUS3N",
            "vaultId": "BOFAUS3N_CORRIDOR",
            "accountHolder": "Triple Seven Capital LLC",
        },
    )
    assert link.status_code == 200
    assert link.json()["treasuryLinked"] is True

    pair = client.post(
        "/api/VaultPairing/pair-and-initialize",
        headers=headers,
        json={
            "vaultId": "BOFAUS3N_CORRIDOR",
            "swiftCode": "BOFAUS3N",
            "accountNumber": "325219189099",
            "bankName": "Bank of America N.A.",
        },
    )
    assert pair.status_code == 200
    assert pair.json()["success"] is True


def test_sovereign_stack_bank_registration() -> None:
    client = _client()
    headers = {"X-KoreNet-Sovereign-Override": "1"}
    body = {
        "vaultId": "BOFAUS3N_CORRIDOR",
        "bankName": "Bank of America N.A.",
        "swiftCode": "BOFAUS3N",
        "accountNumber": "325219189099",
    }
    reg = client.post(
        "/api/v1/sovereign/stack/bank-registration/register", headers=headers, json=body
    )
    assert reg.status_code == 200
    pair = client.post(
        "/api/v1/sovereign/stack/bank-registration/pair", headers=headers, json=body
    )
    assert pair.status_code == 200


def test_enhanced_orchestration_subroutes() -> None:
    client = _client()
    headers = {"X-KoreNet-Sovereign-Override": "1"}
    app_id = "BANK-ONBOARD-BOFAUS3N-TRIPLE-SEVEN"

    dashboard = client.get(
        "/api/onboard/enhanced/monitoring/dashboard", headers=headers
    )
    assert dashboard.status_code == 200
    assert dashboard.json()["success"] is True

    gate = client.post(
        f"/api/onboard/enhanced/validation-gate/{app_id}", headers=headers
    )
    assert gate.status_code == 200
    # W12: gate is derived from store state — with no UV checks, LICK
    # signatures, completed integrations, or recorded risk score it must
    # fail honestly rather than assert a fabricated pass.
    assert gate.json()["passed"] is False
    assert gate.json()["overallResult"] == "fail"

    cross = client.post(
        f"/api/onboard/enhanced/cross-integration/run/{app_id}", headers=headers
    )
    assert cross.status_code == 200
    # W12: no integration executor is wired — targets are recorded
    # NOT_DISPATCHED, never claimed succeeded.
    assert cross.json()["succeededCount"] == 0
    assert cross.json()["status"] == "NOT_DISPATCHED"


def test_sovereign_standard_health_routes() -> None:
    """Mirrors post-deploy probes on api.korenet.cloud (FastAPI deploy workflow)."""
    client = _client()
    for path in (
        "/api/onboard/health",
        "/api/onboard/enhanced/health",
        "/api/open-banking/health",
        "/api/VaultPairing/health",
        "/api/BankRegistration/health",
    ):
        resp = client.get(path)
        assert resp.status_code == 200, path
        assert resp.json()["status"] == "HEALTHY"


def test_intake_partner_apply() -> None:
    client = _client()
    headers = {"X-KoreNet-Sovereign-Override": "1"}
    resp = client.post(
        "/api/intake/partners/apply",
        headers=headers,
        json={
            "entityName": "Test Partner",
            "applicationData": {"applicationId": "PARTNER-TEST-1"},
        },
    )
    assert resp.status_code == 200
    assert resp.json()["entityType"] == "PARTNER"
