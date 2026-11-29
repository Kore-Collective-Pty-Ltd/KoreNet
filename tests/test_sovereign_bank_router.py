import json
import subprocess
import sys

from fastapi.testclient import TestClient

from korenet_infrastructure.api.app import create_app
from korenet_infrastructure.api import sovereign_bank_router


def test_sovereign_bank_card_contract_is_valid():
    card = json.loads(sovereign_bank_router.CARD_PATH.read_text(encoding="utf-8"))
    assert card["type"] == "AdaptiveCard"
    assert card["version"] == "1.5"
    assert card["metadata"]["noSyntheticPass"] is True


def test_go_live_holds_when_external_evidence_is_missing():
    gates = {gate: True for gate in sovereign_bank_router.PRODUCTION_GATES}
    result = sovereign_bank_router._evaluate(
        {
            "verb": "korenet.sovereign.bank.go_live",
            "bankProfile": "FNB",
            "bankEnvironment": "production",
            "gates": gates,
            "evidenceReferences": [],
        }
    )
    assert result["decision"] == "HOLD"
    assert result["executionPerformed"] is False
    assert result["runbookId"] is None


def test_go_live_requires_confirmation_for_complete_evidence():
    gates = {gate: True for gate in sovereign_bank_router.PRODUCTION_GATES}
    evidence = [
        {
            "evidenceId": f"evidence-{gate}",
            "sha256": "a" * 64,
            "issuer": "bank-issued",
            "status": "verified",
            "gate": gate,
        }
        for gate in sovereign_bank_router.PRODUCTION_GATES
    ]
    result = sovereign_bank_router._evaluate(
        {
            "verb": "korenet.sovereign.bank.go_live",
            "bankProfile": "FNB",
            "bankEnvironment": "production",
            "gates": gates,
            "evidenceReferences": evidence,
        }
    )
    assert result["decision"] == "READY_FOR_HUMAN_CONFIRMATION"
    assert result["runbookId"] == "RB-SOVEREIGN-BANK-GO-LIVE-777"
    assert result["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION:")
    assert result["executionPerformed"] is False


def test_go_live_runbook_script_holds_when_evidence_is_missing(tmp_path):
    parameter_file = tmp_path / "parameters.json"
    parameter_file.write_text(
        json.dumps(
            {
                "correlationId": "5eac987f-6f8d-4f2e-a0ab-9fb240ac95df",
                "bankProfile": "FNB",
                "bankEnvironment": "production",
                "gates": {},
                "evidenceReferences": [],
                "confirmationPhrase": "CONFIRM RUNBOOK EXECUTION: RB-SOVEREIGN-BANK-GO-LIVE-777",
            }
        ),
        encoding="utf-8",
    )
    completed = subprocess.run(
        [sys.executable, "Scripts/rb_sovereign_bank_go_live_777.py", str(parameter_file)],
        check=True,
        capture_output=True,
        text=True,
    )
    result = json.loads(completed.stdout)
    assert result["runbookId"] == "RB-SOVEREIGN-BANK-GO-LIVE-777"
    assert result["decision"] == "HOLD"
    assert result["executionPerformed"] is False


def test_sovereign_bank_health_route_is_registered(monkeypatch):
    monkeypatch.setenv("KORENET_ADMIN_PASSWORD", "test-admin-password")
    monkeypatch.setenv("KORENET_JWT_SECRET", "test-jwt-secret")
    app = create_app(
        paypack_output_dir="/tmp/korenet-test-paypacks",
        docs_output_dir="/tmp/korenet-test-docs",
        enable_rail_dispatcher=False,
    )
    with TestClient(app) as client:
        response = client.get("/api/korenet/orchestrator/sovereign-bank/health")
    assert response.status_code == 200
    assert response.json()["omegaCapabilityCount"] == 77
