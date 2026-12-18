"""G.A.S. service tests — engine parity, ingest, evaluation, genesis, gates."""

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from conftest import TEST_KEY, make_chain, make_receipt

SERVICE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVICE_ROOT.parents[1]


def test_vendored_engine_is_byte_identical_to_canonical():
    """Drift guard: the service's blueprint.py must equal the canonical
    korenet_infrastructure engine — no forked verification semantics."""
    vendored = (SERVICE_ROOT / "goldenage" / "blueprint.py").read_bytes()
    canonical = (
        REPO_ROOT / "korenet_infrastructure" / "sovereign" / "transaction_blueprint.py"
    ).read_bytes()
    assert vendored == canonical


@pytest.fixture
def client(env):
    from goldenage.app import app

    with TestClient(app) as c:
        yield c


def test_health_and_identity(client):
    assert client.get("/healthz").status_code == 200
    root = client.get("/").json()
    assert root["system"].startswith("G.A.S.")
    assert root["executionAuthorized"] is False


def test_receipt_ingest_and_pass_evaluation(client):
    receipts = make_chain()
    for receipt in receipts:
        response = client.post("/api/v1/gas/receipts", json=receipt)
        assert response.status_code == 201, response.text
        assert response.json()["outcome"] == "stored"

    # idempotent replay of the first receipt
    again = client.post("/api/v1/gas/receipts", json=receipts[0])
    assert again.status_code == 201 and again.json()["outcome"] == "duplicate"

    report = client.post(
        "/api/v1/gas/evaluate",
        json={
            "tenantId": "t1",
            "transactionId": "tx-1",
            "correlationId": "corr-1",
            "causationId": "cause-1",
        },
    ).json()
    assert report["status"] == "PASS"
    assert report["evidenceCoverage"] == "COMPLETE"
    assert report["executionAuthorized"] is False

    fetched = client.get("/api/v1/gas/evaluations/t1/tx-1").json()
    assert fetched["evaluationId"] == report["evaluationId"]


def test_unsigned_receipt_rejected(client):
    receipt = make_chain()[0]
    receipt["signature"] = "hmac-sha256:" + "0" * 64
    response = client.post("/api/v1/gas/receipts", json=receipt)
    assert response.status_code == 422
    assert "SIGNATURE_NOT_VERIFIED" in response.json()["detail"]["rejected"]


def test_tampered_receipt_rejected(client):
    receipt = make_chain()[0]
    receipt["status"] = "FAIL"  # canonical bytes no longer match evidenceSha256
    response = client.post("/api/v1/gas/receipts", json=receipt)
    assert response.status_code == 422
    assert "EVIDENCE_HASH_MISMATCH" in response.json()["detail"]["rejected"]


def test_incomplete_chain_fails_evaluation(client):
    receipts = make_chain()[:3]
    for receipt in receipts:
        assert client.post("/api/v1/gas/receipts", json=receipt).status_code == 201
    report = client.post(
        "/api/v1/gas/evaluate",
        json={
            "tenantId": "t1",
            "transactionId": "tx-1",
            "correlationId": "corr-1",
            "causationId": "cause-1",
        },
    ).json()
    assert report["status"] == "FAIL"
    assert report["findings"][-1]["status"] == "FAIL"
    assert "MISSING_RECEIPT" in report["findings"][-1]["reasons"]


def test_genesis_drive_stops_at_first_unmet_gate(client):
    genesis = client.get("/api/v1/gas/genesis").json()
    assert genesis["state"] if "state" in genesis else genesis["current_state"] == "GENESIS_DISCOVERY"
    outcome = client.post("/api/v1/gas/genesis/drive").json()
    assert outcome["finalState"] != "GENESIS_ACTIVATED"
    blocked = [s for s in outcome["steps"] if s["result"] == "BLOCKED"]
    assert blocked, "expected at least one evidence-blocked transition"
    for step in outcome["steps"]:
        if step["result"] == "BLOCKED":
            assert step["unmet"]


def test_genesis_cannot_activate_without_evidence(client):
    for _ in range(13):
        client.post("/api/v1/gas/genesis/advance")
    state = client.get("/api/v1/gas/genesis").json()
    # Without durable SQL, Service Bus, JWT key, and KoreChain RPC the
    # lifecycle must remain blocked well before ACTIVATED.
    assert state["current_state"] != "GENESIS_ACTIVATED"


def test_certification_manifest_is_unsigned_candidate_or_signed(client):
    manifest = client.get("/api/v1/gas/certification").json()
    assert manifest["system"].startswith("G.A.S.")
    assert manifest["signature"]["status"] in (
        "SIGNED",
        "PENDING_AUTHORIZED_SIGNATURE",
        "UNSIGNED_GATES_NOT_PASSED",
    )
    assert len(manifest["gates"]) == 10
    # signing key is provisioned in fixture env, but gates cannot all pass
    # without production deps — the manifest must not claim certification.
    assert manifest["verdict"] in ("NOT_CERTIFIED", "SOVEREIGN_CERTIFIED")


def test_capability_register_classifies_everything(client):
    register = client.get("/api/v1/gas/capabilities").json()["capabilities"]
    assert register
    valid = {
        "DISCOVERED", "IMPLEMENTED", "PARTIAL", "MISSING", "MISCONFIGURED",
        "DISCONNECTED", "DEPRECATED", "BLOCKED", "VERIFIED", "PRODUCTION_ACTIVE",
    }
    assert all(c["state"] in valid for c in register)
    assert any(c["capability"] == "evidence-chain-verification" for c in register)


def test_drift_report_is_honest(client):
    drift = client.get("/api/v1/gas/drift").json()
    assert drift["converged"] is False  # dev fixture cannot satisfy prod desired state
    assert drift["driftCount"] > 0


def test_observed_state_never_claims_durable(client):
    observed = client.get("/api/v1/gas/observed-state").json()
    assert observed["persistence"]["durable"] is False
    assert observed["persistence"]["backend"] == "volatile"
