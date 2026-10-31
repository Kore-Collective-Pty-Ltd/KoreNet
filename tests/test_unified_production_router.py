"""Route tests for the KORENET-UNIFIED-PRODUCTION-001 observe-only router.

Covers korenet_infrastructure/api/unified_production_router.py: registration in
the main app, posture reporting (never implies authorization), event-contract
validation + KCM1 route resolution, money-movement advisory verdicts, error
routing + sanitization, and the conditional release gate.

The router is mounted on a minimal FastAPI app — the full create_app() import
chain is heavy and environment-dependent, and none of these endpoints need it.
No endpoint executes anything; verdicts are advisory only.
"""

import os
import re
import sys

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from korenet_infrastructure.api.unified_production_router import (  # noqa: E402
    unified_production_router,
)

BASE = "/api/korenet/unified-production"


@pytest.fixture(scope="module")
def client():
    app = FastAPI()
    app.include_router(unified_production_router)
    with TestClient(app) as c:
        yield c


def _valid_event():
    return {
        "schemaVersion": "1.1",
        "site": "KCM1",
        "source": "M2",
        "eventId": "evt-1",
        "correlationId": "corr-1",
        "entityId": "ent-1",
        "eventType": "PAYMENT_STATUS",
        "status": "SETTLED",
        "timestamp": "2026-10-30T00:00:00Z",
        "idempotencyKey": "idem-1",
        "payload": {},
    }


def test_router_is_registered_in_main_app():
    """app.py imports and includes the router alongside kcm1_go_live_router."""
    src = open(
        os.path.join(
            os.path.dirname(__file__),
            "..",
            "korenet_infrastructure",
            "api",
            "app.py",
        ),
        encoding="utf-8",
    ).read()
    assert "from korenet_infrastructure.api.unified_production_router import" in src
    assert re.search(r"app\.include_router\(\s*unified_production_router\s*\)", src)


def test_health_route_registered(client):
    r = client.get(f"{BASE}/health")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "unified-production"
    assert body["mode"] == "OBSERVE_ONLY"
    assert body["configurationId"] == "KORENET-UNIFIED-PRODUCTION-001"


def test_posture_never_implies_authorization(client):
    r = client.get(f"{BASE}/posture")
    assert r.status_code == 200
    body = r.json()
    assert body["production"]["authorized"] is False
    assert body["production"]["verified"] is False
    assert body["omega"]["activationReady"] is False
    assert body["omega"]["mapped"] == 20
    assert body["releaseGate"]["requirementCount"] == 29
    assert "not authorization" in body["note"]


def test_omega_sequence(client):
    r = client.get(f"{BASE}/omega")
    assert r.status_code == 200
    body = r.json()
    assert len(body["orchestrationSequence"]) == 17
    assert ["OMEGA-07", "OMEGA-08"] in body["orchestrationSequence"]
    assert body["danglingReferences"] == []


def test_runbooks_index(client):
    r = client.get(f"{BASE}/runbooks")
    assert r.status_code == 200
    idx = r.json()["index"]
    assert len(idx) == 17
    assert idx["RB-MONEY-001"] == "Straight Through Money Movement"
    assert "MQSTA_ORCHESTRATION_FAILURE" in r.json()["rollbackTriggers"]


def test_event_validation_resolves_kcm1_route(client):
    r = client.post(f"{BASE}/events/validate", json={"event": _valid_event()})
    assert r.status_code == 200
    body = r.json()
    assert body["validation"]["valid"] is True
    assert body["kcm1Route"] == "/kcm1/m2/settled"


def test_event_validation_rejects_bad_event(client):
    event = _valid_event()
    event["source"] = "M9"
    del event["correlationId"]
    r = client.post(f"{BASE}/events/validate", json={"event": event})
    assert r.status_code == 200
    body = r.json()
    assert body["validation"]["valid"] is False
    assert "UNKNOWN_SOURCE" in body["validation"]["violations"]
    assert "MISSING_CORRELATION_ID" in body["validation"]["violations"]
    assert "kcm1Route" not in body


def test_error_route(client):
    r = client.get(f"{BASE}/error-routes/vault")
    assert r.status_code == 200
    route = r.json()["route"]
    assert route["topic"] == "korenet-vault-errors"
    assert route["teamsChannel"] == "Vault Errors"


def test_unknown_error_category_failclosed(client):
    r = client.get(f"{BASE}/error-routes/nonsense")
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "UNIFIED_PRODUCTION_UNKNOWN_ERROR_CATEGORY"


def test_error_validation_and_sanitization(client):
    err = {
        "schemaVersion": "1.1",
        "errorId": "e1",
        "eventId": "ev1",
        "correlationId": "c1",
        "source": "M1",
        "category": "PAYMENT",
        "severity": "HIGH",
        "timestamp": "2026-10-30T00:00:00Z",
        "errorCode": "X",
        "safeMessage": "declined",
        "retryable": False,
        "cvv": "999",
        "context": {"fullPAN": "4000123456781234"},
    }
    r = client.post(f"{BASE}/errors/validate", json={"error": err})
    assert r.status_code == 200
    body = r.json()
    assert body["validation"]["valid"] is False
    assert "cvv" not in body["sanitized"]
    assert "fullPAN" not in body["sanitized"]["context"]


def test_money_movement_release_and_hold(client):
    requirements = {
        "AUTHENTICATION_PASS": True,
        "RBAC_PASS": True,
        "CLIENT_CARD_MAPPING_PASS": True,
        "INSTITUTIONAL_BIN_PASS": True,
        "ATTESTATION_PASS": True,
        "COMPLIANCE_PASS": True,
        "FRAUD_SCREENING_PASS": True,
        "NETWORK_ELIGIBILITY_PASS": True,
        "IDEMPOTENCY_PASS": True,
        "FUNDING_PASS": True,
        "SETTLEMENT_ROUTE_PASS": True,
    }
    r = client.post(
        f"{BASE}/money-movement/evaluate",
        json={"requirementResults": requirements, "correlationId": "c-1"},
    )
    assert r.status_code == 200
    assert r.json()["verdict"]["decision"] == "RELEASE"

    r = client.post(
        f"{BASE}/money-movement/evaluate",
        json={
            "requirementResults": requirements,
            "exceptions": ["SANCTIONS_MATCH"],
        },
    )
    assert r.json()["verdict"]["decision"] == "HOLD"

    r = client.post(
        f"{BASE}/money-movement/evaluate",
        json={"requirementResults": requirements, "statusKnown": False},
    )
    assert r.json()["verdict"]["decision"] == "QUERY_AND_RECONCILE"


def test_release_gate_evaluation(client):
    all_reqs = [
        "CARDS_PRODUCTION_VERIFIED", "CRM_PRODUCTION_VERIFIED",
        "KCM1_PRODUCTION_VERIFIED", "MQSTA_PRODUCTION_VERIFIED",
        "CLIENT_CARD_MAPPING_PASS", "INSTITUTIONAL_BIN_VERIFIED",
        "ATTESTATION_VERIFIED", "VISA_DIRECT_PROGRAM_APPROVED",
        "VISA_DIRECT_PRODUCTION_PASS", "MASTERCARD_SEND_PROGRAM_APPROVED",
        "MASTERCARD_SEND_PRODUCTION_PASS", "ALL_20_OMEGA_CAPABILITIES_VERIFIED",
        "MQSTA_ORCHESTRATION_PASS", "VAULT_CONTROL_PASS",
        "TREASURY_CONTROL_PASS", "SETTLEMENT_PASS", "RECONCILIATION_PASS",
        "PAN_MASKING_PASS", "CVV_PROTECTION_PASS", "RBAC_PASS",
        "STEP_UP_AUTHENTICATION_PASS", "IDEMPOTENCY_PASS",
        "EVENTBUS_ERROR_ROUTING_PASS", "TEAMS_ERROR_ROUTING_PASS",
        "AUDIT_PASS", "RUNBOOK_VERSION_MATCH_PASS", "ROLLBACK_TEST_PASS",
        "FOUR_EYES_APPROVAL", "PRODUCTION_CHANGE_APPROVAL",
    ]
    r = client.post(
        f"{BASE}/release-gate/evaluate", json={"satisfied": all_reqs}
    )
    assert r.status_code == 200
    assert r.json()["verdict"]["status"] == "PASS"

    r = client.post(f"{BASE}/release-gate/evaluate", json={"satisfied": []})
    assert r.json()["verdict"]["status"] == "NOT_MET"
    assert len(r.json()["verdict"]["missing"]) == 29
